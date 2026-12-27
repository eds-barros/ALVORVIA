"""Regras da matrícula (HU-MAT-002; RF-MAT-005, RF-MAT-012; RN-MAT-001, RN-MAT-006, RN-MAT-008)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any, ClassVar

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.interfaces import ClassGroupInfo, class_group_info, class_group_section_ids, lock_class_group
from apps.enrollment import contracts, requirements
from apps.enrollment.models import HOLDS_SEAT, Enrollment, SectionEnrollment
from apps.institution.interfaces import PeriodInfo, period_info
from apps.people.interfaces import (
    STUDENT_ACTIVE,
    financial_guardian_options,
    set_student_status,
    student_info,
)

REASON_MAX = 1000
CLOSED_PERIOD = "closed"
CLOSED_GROUP = "closed"
RENEWABLE = (Enrollment.Status.ACTIVE, Enrollment.Status.COMPLETED)


@dataclass(frozen=True, kw_only=True)
class EnrollmentConfirmed(DomainEvent):
    """Matrícula efetivada (RF-MAT-012): Financeiro gera parcelas; Acadêmico abre o diário."""

    event_type: ClassVar[str] = "EnrollmentConfirmed"
    aggregate_type: ClassVar[str] = "enrollment.Enrollment"
    student_id: uuid.UUID
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    program_id: uuid.UUID
    class_group_id: uuid.UUID | None
    financial_guardian_id: uuid.UUID
    kind: str


@dataclass(frozen=True)
class EnrollmentInput:
    student_id: uuid.UUID
    class_group_id: uuid.UUID
    financial_guardian_id: uuid.UUID
    over_capacity_reason: str = ""
    notes: str = ""
    payment_plan_id: uuid.UUID | None = None


def _invalid(field_name: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field_name: [message]})


def _audit(action: str, enrollment: Enrollment, changes: dict[str, Any] | None = None, reason: str = "") -> None:
    record(
        action,
        entity_type=Enrollment._meta.label,
        entity_id=enrollment.id,
        unit_id=enrollment.unit_id,
        changes=changes,
        reason=reason,
    )


def seats_taken(class_group_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """Vagas ocupadas por turma: matrículas pendentes, ativas ou trancadas (RN-MAT-001)."""
    rows = (
        Enrollment.objects.filter(class_group_id__in=class_group_ids, status__in=HOLDS_SEAT)
        .values("class_group_id")
        .annotate(total=Count("id"))
    )
    return {row["class_group_id"]: row["total"] for row in rows}


def students_enrolled(period_id: uuid.UUID) -> set[uuid.UUID]:
    """Alunos com matrícula em vigor ou pendente no período."""
    return set(
        Enrollment.objects.filter(academic_period_id=period_id, status__in=HOLDS_SEAT).values_list(
            "student_id", flat=True
        )
    )


def get_enrollment(enrollment_id: uuid.UUID) -> Enrollment:
    enrollment: Enrollment | None = Enrollment.objects.filter(id=enrollment_id).first()
    if enrollment is None:
        raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
    return enrollment


def target_class_group(class_group_id: uuid.UUID) -> ClassGroupInfo:
    group = class_group_info(class_group_id)
    if group is None:
        raise _invalid("class_group_id", "Turma não encontrada.")
    return group


def _validate(data: EnrollmentInput, group: ClassGroupInfo) -> None:
    if group.status == CLOSED_GROUP:
        raise _invalid("class_group_id", "A turma está encerrada.", code="class_group_closed")
    if group.education_level != "basic":
        raise _invalid(
            "class_group_id",
            "A matrícula no ensino superior (curso e disciplinas) ainda não está disponível.",
            code="higher_education_not_supported",
        )
    period = period_info(group.academic_period_id)
    if period is None or period.status == CLOSED_PERIOD:
        raise _invalid("class_group_id", "O período letivo da turma está encerrado.", code="period_closed")
    _validate_people(data.student_id, data.financial_guardian_id, period)
    if len(data.over_capacity_reason) > REASON_MAX or len(data.notes) > REASON_MAX:
        raise _invalid("notes", f"Use no máximo {REASON_MAX} caracteres.")


def _validate_people(student_id: uuid.UUID, guardian_id: uuid.UUID, period: PeriodInfo) -> None:
    """Aluno completo e responsável financeiro vigente (RN-CAD-003, RN-CAD-004)."""
    student = student_info(student_id)
    if student is None:
        raise _invalid("student_id", "Aluno não encontrado.")
    if not student.is_complete:
        raise _invalid(
            "student_id",
            "O cadastro do aluno está incompleto (menor sem responsável legal, por exemplo). Complete-o antes.",
            code="student_incomplete",
        )
    on = max(timezone.localdate(), period.start_date)
    allowed = {o.person_id for o in financial_guardian_options(student_id, on)}
    if guardian_id not in allowed:
        raise _invalid(
            "financial_guardian_id",
            "O responsável financeiro precisa ser um responsável vinculado ao aluno ou o próprio aluno maior.",
        )


def check_capacity(locked: ClassGroupInfo, reason: str, *, can_override_capacity: bool) -> bool:
    """``True`` se a entrada excede a capacidade. Chamar com a turma travada (RN-MAT-001)."""
    taken = seats_taken([locked.id]).get(locked.id, 0)
    if taken < locked.capacity:
        return False
    if not can_override_capacity:
        raise ConflictError(
            f"A turma {locked.name} está sem vagas ({taken} de {locked.capacity}).", code="class_group_full"
        )
    if not reason:
        raise _invalid(
            "over_capacity_reason",
            "Informe a justificativa para matricular acima da capacidade.",
            code="over_capacity_reason_required",
        )
    return True


def create_enrollment(data: EnrollmentInput, *, can_override_capacity: bool) -> Enrollment:
    """Registra a matrícula pendente, reservando a vaga na turma (RN-MAT-001, RN-MAT-008)."""
    group = target_class_group(data.class_group_id)
    _validate(data, group)
    reason = data.over_capacity_reason.strip()
    # Quem já estudou em outro período está renovando a matrícula, venha do portal ou da secretaria.
    returning = (
        Enrollment.objects.filter(student_id=data.student_id, status__in=RENEWABLE)
        .exclude(academic_period_id=group.academic_period_id)
        .exists()
    )
    with transaction.atomic():
        locked = lock_class_group(group.id)
        if locked is None:  # pragma: no cover - turma removida entre a validação e a trava
            raise _invalid("class_group_id", "Turma não encontrada.")
        duplicate = Enrollment.objects.filter(
            student_id=data.student_id,
            program_id=locked.program_id,
            level_id=locked.level_id,
            academic_period_id=locked.academic_period_id,
            unit_id=locked.unit_id,
            status__in=HOLDS_SEAT,
        ).exists()
        if duplicate:
            raise ConflictError(
                "O aluno já tem matrícula vigente neste nível e período (RN-MAT-008).",
                code="enrollment_duplicate",
            )
        over = check_capacity(locked, reason, can_override_capacity=can_override_capacity)
        try:
            enrollment = Enrollment.objects.create(
                student_id=data.student_id,
                unit_id=locked.unit_id,
                academic_period_id=locked.academic_period_id,
                program_id=locked.program_id,
                curriculum_id=locked.curriculum_id,
                level_id=locked.level_id,
                class_group_id=locked.id,
                financial_guardian_id=data.financial_guardian_id,
                payment_plan_id=data.payment_plan_id,
                kind=Enrollment.Kind.RE_ENROLLMENT if returning else Enrollment.Kind.NEW,
                over_capacity=over,
                over_capacity_reason=reason if over else "",
                notes=data.notes.strip(),
            )
        except IntegrityError as exc:  # pragma: no cover - corrida já coberta pela trava da turma
            raise ConflictError("O aluno já tem matrícula vigente.", code="enrollment_duplicate") from exc
        changes: dict[str, Any] = {"class_group_id": [None, str(locked.id)], "status": [None, enrollment.status]}
        if data.payment_plan_id:
            changes["payment_plan_id"] = [None, str(data.payment_plan_id)]
        _audit(
            AuditAction.CREATE,
            enrollment,
            changes,
            reason=reason if over else "",
        )
    return enrollment


def _enter_sections(enrollment: Enrollment, start: date) -> int:
    """Põe o aluno nas turmas-disciplina da turma dele. Devolve quantas."""
    section_ids = class_group_section_ids(enrollment.class_group_id) if enrollment.class_group_id else []
    SectionEnrollment.objects.bulk_create(
        SectionEnrollment(enrollment=enrollment, section_id=section_id, start_date=start) for section_id in section_ids
    )
    return len(section_ids)


@transaction.atomic
def import_current_enrollment(
    student_id: uuid.UUID, class_group_id: uuid.UUID, guardian_id: uuid.UUID, *, source_system: str,
    actor_id: uuid.UUID | None,
) -> uuid.UUID:  # fmt: skip
    """Registra uma matrícula que já vigora no sistema de origem (RF-IMP-006, ADR-0050).

    Não exige documentos nem contrato e **não** publica ``EnrollmentConfirmed``: o evento geraria parcelas de
    uma dívida que entra pelos saldos importados. O aluno passa a constar nos diários a partir de hoje.
    """
    group = target_class_group(class_group_id)
    # Trava antes de conferir a repetição: dois lotes ao mesmo tempo não duplicam a matrícula.
    lock_class_group(group.id)
    if student_id in students_enrolled(group.academic_period_id):
        raise ConflictError("O aluno já tem matrícula neste período.", code="enrollment_duplicate")
    data = EnrollmentInput(
        student_id, class_group_id, guardian_id, notes=f"Matrícula em vigor trazida de {source_system}."
    )
    enrollment = create_enrollment(data, can_override_capacity=False)
    period = period_info(enrollment.academic_period_id)
    today = timezone.localdate()
    enrollment.status = Enrollment.Status.ACTIVE
    enrollment.imported = True
    enrollment.confirmed_at = timezone.now()
    enrollment.confirmed_by = actor_id
    enrollment.save(update_fields=["status", "imported", "confirmed_at", "confirmed_by", "updated_at"])
    sections = _enter_sections(enrollment, max(today, period.start_date) if period else today)
    set_student_status(student_id, STUDENT_ACTIVE)
    _audit(
        AuditAction.UPDATE, enrollment, {"status": ["pending", "active"], "sections": [0, sections]},
        reason="Matrícula importada",
    )  # fmt: skip
    return uuid.UUID(str(enrollment.id))


def confirm_enrollment(enrollment_id: uuid.UUID, actor: uuid.UUID | None) -> Enrollment:
    """Efetiva a matrícula: aluno ativo, entra nas turmas-disciplina e publica o evento (RF-MAT-012).

    Exige documentos conferidos ou dispensados e contrato assinado, conforme os parâmetros da
    unidade (RN-MAT-006), e revalida o que pode ter mudado desde o registro.
    """
    with transaction.atomic():
        enrollment = Enrollment.objects.select_for_update().filter(id=enrollment_id).first()
        if enrollment is None:
            raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
        if enrollment.status != Enrollment.Status.PENDING:
            raise ConflictError("Só matrículas pendentes podem ser efetivadas.", code="enrollment_not_pending")
        period = period_info(enrollment.academic_period_id)
        if period is None or period.status == CLOSED_PERIOD:
            raise _invalid("academic_period_id", "O período letivo está encerrado.", code="period_closed")
        _validate_people(enrollment.student_id, enrollment.financial_guardian_id, period)
        requirements.ensure_met(enrollment, actor)
        start = max(timezone.localdate(), period.start_date)
        enrollment.status = Enrollment.Status.ACTIVE
        enrollment.confirmed_at = timezone.now()
        enrollment.confirmed_by = actor
        enrollment.save(update_fields=["status", "confirmed_at", "confirmed_by", "updated_at"])
        sections = _enter_sections(enrollment, start)
        set_student_status(enrollment.student_id, STUDENT_ACTIVE)
        publish(
            EnrollmentConfirmed(
                aggregate_id=enrollment.id,
                student_id=enrollment.student_id,
                unit_id=enrollment.unit_id,
                academic_period_id=enrollment.academic_period_id,
                program_id=enrollment.program_id,
                class_group_id=enrollment.class_group_id,
                financial_guardian_id=enrollment.financial_guardian_id,
                kind=enrollment.kind,
            )
        )
        _audit(AuditAction.UPDATE, enrollment, {"status": ["pending", "active"], "sections": [0, sections]})
    return enrollment


def cancel_enrollment(enrollment_id: uuid.UUID, reason: str) -> Enrollment:
    """Cancela a matrícula pendente e libera a vaga. Matrícula ativa sai por movimentação."""
    reason = reason.strip()
    if not reason:
        raise _invalid("reason", "Informe o motivo do cancelamento.")
    if len(reason) > REASON_MAX:
        raise _invalid("reason", f"Use no máximo {REASON_MAX} caracteres.")
    with transaction.atomic():
        enrollment = Enrollment.objects.select_for_update().filter(id=enrollment_id).first()
        if enrollment is None:
            raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
        if enrollment.status != Enrollment.Status.PENDING:
            raise ConflictError(
                "Só matrículas pendentes podem ser canceladas aqui; matrícula ativa sai por movimentação.",
                code="enrollment_not_pending",
            )
        enrollment.status = Enrollment.Status.CANCELLED
        enrollment.cancelled_at = timezone.now()
        enrollment.cancel_reason = reason
        enrollment.save(update_fields=["status", "cancelled_at", "cancel_reason", "updated_at"])
        contracts.cancel_for_enrollment(enrollment)
        _audit(AuditAction.UPDATE, enrollment, {"status": ["pending", "cancelled"]}, reason=reason)
    return enrollment
