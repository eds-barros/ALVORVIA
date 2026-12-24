"""Movimentações da matrícula efetivada (HU-MAT-005; RF-MAT-009, RF-MAT-010; RN-MAT-005; ADR-0035).

Cada movimentação é um registro próprio, nunca editado. Data até hoje: aplica na hora. Data futura
(só saídas): fica ``scheduled`` e a tarefa diária aplica. O evento de domínio sai na aplicação, com a
data de efetivação; o recálculo de parcelas é do Financeiro (C6).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, ClassVar

import structlog
from django.db import transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.data_classification import DataClass
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.interfaces import (
    ClassGroupInfo,
    class_group_info,
    class_group_section_ids,
    class_groups_for,
    lock_class_group,
)
from apps.documents.interfaces import Download, UploadedFile, create_document, download_url
from apps.enrollment import contracts, services
from apps.enrollment.contract_text import render_pdf
from apps.enrollment.models import HOLDS_SEAT, Enrollment, EnrollmentMovement, SectionEnrollment
from apps.institution.interfaces import PeriodInfo, active_units, period_info, period_names, unit_names, unit_periods
from apps.people.interfaces import (
    STUDENT_ACTIVE,
    STUDENT_INACTIVE,
    STUDENT_TRANSFERRED,
    contract_party,
    move_student_unit,
    set_student_status,
    student_info,
)
from apps.platform.interfaces import tenant_legal

logger = structlog.get_logger(__name__)

K = EnrollmentMovement.Kind
S = EnrollmentMovement.Status
E = Enrollment.Status
ALLOWED_FROM: dict[str, tuple[str, ...]] = {
    K.INTERNAL_TRANSFER: (E.ACTIVE,),
    K.LOCK: (E.ACTIVE,),
    K.RETURN: (E.LOCKED,),
    K.CANCEL: (E.ACTIVE, E.LOCKED),
    K.EXTERNAL_TRANSFER: (E.ACTIVE, E.LOCKED),
}
RESULT = {
    K.INTERNAL_TRANSFER: E.ACTIVE,
    K.LOCK: E.LOCKED,
    K.RETURN: E.ACTIVE,
    K.CANCEL: E.CANCELLED,
    K.EXTERNAL_TRANSFER: E.TRANSFERRED,
}
# Entrar em turma depende das vagas do dia; por isso só as saídas podem ser agendadas.
SCHEDULABLE = (K.LOCK, K.CANCEL, K.EXTERNAL_TRANSFER)


@dataclass(frozen=True, kw_only=True)
class _MovementEvent(DomainEvent):
    aggregate_type: ClassVar[str] = "enrollment.Enrollment"
    movement_id: uuid.UUID
    student_id: uuid.UUID
    unit_id: uuid.UUID
    effective_date: date


@dataclass(frozen=True, kw_only=True)
class EnrollmentTransferred(_MovementEvent):
    """Troca de turma ou unidade (``internal``) ou saída para outra escola (``external``)."""

    event_type: ClassVar[str] = "EnrollmentTransferred"
    scope: str
    from_class_group_id: uuid.UUID | None
    to_class_group_id: uuid.UUID | None
    to_unit_id: uuid.UUID | None


@dataclass(frozen=True, kw_only=True)
class EnrollmentCancelled(_MovementEvent):
    event_type: ClassVar[str] = "EnrollmentCancelled"


@dataclass(frozen=True, kw_only=True)
class EnrollmentLocked(_MovementEvent):
    event_type: ClassVar[str] = "EnrollmentLocked"


@dataclass(frozen=True, kw_only=True)
class EnrollmentResumed(_MovementEvent):
    event_type: ClassVar[str] = "EnrollmentResumed"


@dataclass(frozen=True)
class MovementInput:
    kind: str
    effective_date: date
    reason: str
    class_group_id: uuid.UUID | None = None
    destination_school: str = ""
    over_capacity_reason: str = ""


@dataclass(frozen=True)
class TransferOption:
    group: ClassGroupInfo
    unit_name: str
    period_name: str
    taken: int


def _invalid(field: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field: [message]})


def _audit(movement: EnrollmentMovement, before: str | None) -> None:
    record(
        AuditAction.UPDATE if before else AuditAction.CREATE,
        entity_type=EnrollmentMovement._meta.label,
        entity_id=movement.id,
        unit_id=movement.unit_id,
        changes={
            "status": [before, movement.status],
            "kind": [None, movement.kind],
            "effective_date": [None, movement.effective_date.isoformat()],
        },
        reason=movement.reason,
    )


def _locked_enrollment(enrollment_id: uuid.UUID) -> Enrollment:
    enrollment: Enrollment | None = Enrollment.objects.select_for_update().filter(id=enrollment_id).first()
    if enrollment is None:
        raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
    return enrollment


def _period(period_id: uuid.UUID) -> PeriodInfo:
    period = period_info(period_id)
    if period is None or period.status == services.CLOSED_PERIOD:
        raise _invalid("kind", "O período letivo está encerrado.", code="period_closed")
    return period


def _same_step(group: ClassGroupInfo, current: ClassGroupInfo) -> bool:
    """Mesma série do mesmo curso, ainda que em outra versão da matriz."""
    return (group.program_id, group.level_sequence) == (current.program_id, current.level_sequence)


def _overlaps(a: PeriodInfo, b: PeriodInfo) -> bool:
    return a.start_date <= b.end_date and b.start_date <= a.end_date


def transfer_options(enrollment: Enrollment, can_access: Callable[[uuid.UUID], bool]) -> list[TransferOption]:
    """Turmas da mesma série, em períodos simultâneos, nas unidades do ator."""
    current = class_group_info(enrollment.class_group_id) if enrollment.class_group_id else None
    period = period_info(enrollment.academic_period_id)
    if current is None or period is None:
        return []
    found = [
        (group, unit_name, p.name)
        for unit_id, unit_name in active_units()
        if can_access(unit_id)
        for p in unit_periods(unit_id)
        if _overlaps(p, period)
        for group in class_groups_for(unit_id, p.id)
        if group.id != current.id and _same_step(group, current)
    ]
    taken = services.seats_taken([group.id for group, _, _ in found])
    return [TransferOption(group, unit, name, taken.get(group.id, 0)) for group, unit, name in found]


def other_enrollments(enrollment: Enrollment) -> list[str]:
    """Períodos em que o aluno tem outra matrícula ocupando vaga: a saída não mexe nelas."""
    others = Enrollment.objects.filter(student_id=enrollment.student_id, status__in=HOLDS_SEAT).exclude(
        id=enrollment.id
    )
    return sorted(period_names(others.values_list("academic_period_id", flat=True)).values())


def _check_date(data: MovementInput, enrollment: Enrollment, period: PeriodInfo) -> bool:
    """Valida a data de efetivação. ``True`` se for futura."""
    today = timezone.localdate()
    last = enrollment.movements.filter(status=S.APPLIED).order_by("-effective_date").first()
    since = timezone.localdate(enrollment.confirmed_at) if enrollment.confirmed_at else today
    if last is not None:
        since = last.effective_date
    if data.effective_date < since:
        raise _invalid("effective_date", f"Use uma data a partir de {since:%d/%m/%Y}.")
    if data.effective_date <= today:
        return False
    if data.kind not in SCHEDULABLE:
        raise _invalid("effective_date", "Esta movimentação não pode ter data futura.")
    if data.effective_date > period.end_date:
        raise _invalid("effective_date", f"Use uma data até {period.end_date:%d/%m/%Y}, fim do período letivo.")
    return True


def _target(data: MovementInput, enrollment: Enrollment) -> ClassGroupInfo:
    if data.class_group_id is None:
        raise _invalid("class_group_id", "Escolha a turma de destino.")
    if data.class_group_id == enrollment.class_group_id:
        raise _invalid("class_group_id", "O aluno já está nesta turma.")
    group = lock_class_group(data.class_group_id)
    current = class_group_info(enrollment.class_group_id) if enrollment.class_group_id else None
    if group is None or current is None:
        raise _invalid("class_group_id", "Turma não encontrada.")
    if group.status == services.CLOSED_GROUP:
        raise _invalid("class_group_id", "A turma está encerrada.", code="class_group_closed")
    if not _same_step(group, current):
        raise _invalid("class_group_id", "A turma precisa ser da mesma série e curso.", code="transfer_other_level")
    if not _overlaps(_period(group.academic_period_id), _period(enrollment.academic_period_id)):
        raise _invalid("class_group_id", "A turma é de outro período letivo.", code="transfer_other_period")
    return group


@transaction.atomic
def register(
    enrollment_id: uuid.UUID,
    data: MovementInput,
    *,
    actor: uuid.UUID | None,
    can_override: Callable[[uuid.UUID], bool],
) -> EnrollmentMovement:
    """Registra a movimentação e aplica na hora, ou agenda se a data for futura."""
    enrollment = _locked_enrollment(enrollment_id)
    reason = data.reason.strip()
    if not reason:
        raise _invalid("reason", "Informe o motivo.")
    if enrollment.status not in ALLOWED_FROM[data.kind]:
        raise ConflictError(
            f"A matrícula está {enrollment.get_status_display().lower()} e não aceita esta movimentação.",
            code="movement_not_allowed",
        )
    if enrollment.movements.filter(status=S.SCHEDULED).exists():
        raise ConflictError(
            "Há uma movimentação agendada. Desfaça o agendamento antes de registrar outra.", code="movement_scheduled"
        )
    is_future = _check_date(data, enrollment, _period(enrollment.academic_period_id))
    group = None
    if data.kind == K.INTERNAL_TRANSFER:
        group = _target(data, enrollment)
        over = services.check_capacity(
            group, data.over_capacity_reason.strip(), can_override_capacity=can_override(group.unit_id)
        )
        enrollment.over_capacity = over
        enrollment.over_capacity_reason = data.over_capacity_reason.strip() if over else ""
    movement = EnrollmentMovement.objects.create(
        enrollment=enrollment,
        kind=data.kind,
        status=S.SCHEDULED,
        effective_date=data.effective_date,
        reason=reason,
        unit_id=enrollment.unit_id,
        class_group_id=enrollment.class_group_id,
        to_unit_id=group.unit_id if group else None,
        to_class_group_id=group.id if group else None,
        destination_school=data.destination_school.strip() if data.kind == K.EXTERNAL_TRANSFER else "",
        created_by=actor,
    )
    if is_future:
        _audit(movement, None)
    else:
        _apply(movement, enrollment, group)
        _audit(movement, None)
    return movement


def _enter_sections(enrollment: Enrollment, on: date) -> None:
    period = period_info(enrollment.academic_period_id)
    start = max(on, period.start_date) if period else on
    section_ids = class_group_section_ids(enrollment.class_group_id) if enrollment.class_group_id else []
    SectionEnrollment.objects.bulk_create(
        SectionEnrollment(enrollment=enrollment, section_id=section_id, start_date=start) for section_id in section_ids
    )


def _leave_sections(enrollment: Enrollment, on: date) -> None:
    for item in enrollment.sections.filter(status=SectionEnrollment.Status.ACTIVE):
        item.status = SectionEnrollment.Status.ENDED
        item.end_date = max(on, item.start_date)  # saída antes do início das aulas
        item.save(update_fields=["status", "end_date", "updated_at"])


def _sync_student(enrollment: Enrollment) -> None:
    """Situação do aluno no cadastro; outra matrícula ativa o mantém ativo."""
    if Enrollment.objects.filter(student_id=enrollment.student_id, status=E.ACTIVE).exists():
        set_student_status(enrollment.student_id, STUDENT_ACTIVE)
    elif enrollment.status == E.TRANSFERRED:
        set_student_status(enrollment.student_id, STUDENT_TRANSFERRED)
    else:
        set_student_status(enrollment.student_id, STUDENT_INACTIVE)


def _apply(movement: EnrollmentMovement, enrollment: Enrollment, group: ClassGroupInfo | None = None) -> None:
    """Efeitos da movimentação. Chamar dentro da transação, com a matrícula travada."""
    before = enrollment.status
    enrollment.status = RESULT[K(movement.kind)]
    if movement.kind != K.RETURN:
        _leave_sections(enrollment, movement.effective_date)
    if group is not None:
        student = student_info(enrollment.student_id)
        if student is not None and student.unit_id == enrollment.unit_id != group.unit_id:
            move_student_unit(student.id, group.unit_id)
        enrollment.unit_id = group.unit_id
        enrollment.academic_period_id = group.academic_period_id
        enrollment.curriculum_id = group.curriculum_id
        enrollment.level_id = group.level_id
        enrollment.class_group_id = group.id
    if movement.kind == K.CANCEL:
        enrollment.cancelled_at = timezone.now()
        enrollment.cancel_reason = movement.reason
    enrollment.save()
    if enrollment.status == E.ACTIVE:
        _enter_sections(enrollment, movement.effective_date)
    if enrollment.status in (E.CANCELLED, E.TRANSFERRED):
        # O contrato assinado fica como histórico; só o que ainda está em andamento é encerrado.
        contracts.cancel_for_enrollment(enrollment, keep_signed=True)
    _sync_student(enrollment)
    movement.status = S.APPLIED
    movement.applied_at = timezone.now()
    movement.save(update_fields=["status", "applied_at", "updated_at"])
    record(
        AuditAction.UPDATE,
        entity_type=Enrollment._meta.label,
        entity_id=enrollment.id,
        unit_id=enrollment.unit_id,
        changes={
            "status": [before, enrollment.status],
            "class_group_id": [str(movement.class_group_id), str(enrollment.class_group_id)],
        },
        reason=movement.reason,
    )
    publish(_event(movement, enrollment))


def _event(movement: EnrollmentMovement, enrollment: Enrollment) -> DomainEvent:
    common: dict[str, Any] = {
        "aggregate_id": enrollment.id,
        "movement_id": movement.id,
        "student_id": enrollment.student_id,
        "unit_id": movement.unit_id,
        "effective_date": movement.effective_date,
    }
    if movement.kind == K.CANCEL:
        return EnrollmentCancelled(**common)
    if movement.kind == K.LOCK:
        return EnrollmentLocked(**common)
    if movement.kind == K.RETURN:
        return EnrollmentResumed(**common)
    return EnrollmentTransferred(
        **common,
        scope="internal" if movement.kind == K.INTERNAL_TRANSFER else "external",
        from_class_group_id=movement.class_group_id,
        to_class_group_id=movement.to_class_group_id,
        to_unit_id=movement.to_unit_id,
    )


def _locked_movement(movement_id: uuid.UUID) -> tuple[EnrollmentMovement, Enrollment]:
    """Trava a matrícula antes da movimentação, na mesma ordem de ``register``."""
    found = EnrollmentMovement.objects.filter(id=movement_id).values_list("enrollment_id", flat=True).first()
    if found is None:
        raise NotFoundError("Movimentação não encontrada.", code="movement_not_found")
    enrollment = _locked_enrollment(found)
    return EnrollmentMovement.objects.select_for_update().get(id=movement_id), enrollment


@transaction.atomic
def withdraw(movement_id: uuid.UUID) -> EnrollmentMovement:
    """Desfaz um agendamento. Movimentação aplicada não se desfaz: registra-se outra."""
    movement, _ = _locked_movement(movement_id)
    if movement.status != S.SCHEDULED:
        raise ConflictError("Só movimentações agendadas podem ser desfeitas.", code="movement_not_scheduled")
    movement.status = S.WITHDRAWN
    movement.save(update_fields=["status", "updated_at"])
    _audit(movement, S.SCHEDULED)
    return movement


def apply_due() -> int:
    """Aplica as movimentações agendadas cuja data chegou. Uma falha não impede as demais."""
    due = EnrollmentMovement.objects.filter(status=S.SCHEDULED, effective_date__lte=timezone.localdate())
    done = 0
    for movement_id in list(due.order_by("effective_date").values_list("id", flat=True)):
        try:
            with transaction.atomic():
                movement, enrollment = _locked_movement(movement_id)
                if movement.status != S.SCHEDULED:  # desfeita ou aplicada em paralelo
                    continue
                _apply(movement, enrollment)
                _audit(movement, S.SCHEDULED)
        except Exception:
            logger.exception("movement_apply_failed", movement_id=str(movement_id))
        else:
            done += 1
    return done


@transaction.atomic
def transfer_statement(movement_id: uuid.UUID) -> Download:
    """Declaração de transferência em PDF, gerada uma vez (RF-MAT-009).

    Nunca depende de situação financeira (RN-MAT-004).
    """
    movement, enrollment = _locked_movement(movement_id)
    if movement.kind != K.EXTERNAL_TRANSFER or movement.status != S.APPLIED:
        raise ConflictError(
            "A declaração só existe para transferência externa já efetivada.", code="statement_not_available"
        )
    if movement.document_id is None:
        movement.document_id = _create_statement(movement, enrollment)
        movement.save(update_fields=["document_id", "updated_at"])
    return download_url(movement.document_id)


def _create_statement(movement: EnrollmentMovement, enrollment: Enrollment) -> uuid.UUID:
    student = student_info(enrollment.student_id)
    pupil = contract_party(student.person_id) if student else None
    group = class_group_info(movement.class_group_id) if movement.class_group_id else None
    period = period_info(enrollment.academic_period_id)
    if student is None or pupil is None or group is None or period is None:
        raise DomainError("O cadastro do aluno não está disponível.", code="statement_data_missing")
    legal_name, _ = tenant_legal(contracts.current_tenant_id())
    unit = unit_names([movement.unit_id]).get(movement.unit_id, "")
    born = f", nascimento em {pupil.birth_date:%d/%m/%Y}" if pupil.birth_date else ""
    destination = f", com destino a {movement.destination_school}" if movement.destination_school else ""
    text = (
        f"{legal_name}, unidade {unit}, declara que {pupil.full_name}, RA {student.registration_number}{born}, "
        f"esteve com matrícula em {group.level_name}, {group.program_name}, turma {group.name}, "
        f"período {period.name}, e que a transferência foi efetivada em "
        f"{movement.effective_date:%d/%m/%Y}{destination}.\n\n"
        f"Emitida em {timezone.localdate():%d/%m/%Y}."
    )
    pdf = render_pdf(
        "Declaração de transferência", text, signer_name="Secretaria", footer=f"RA {student.registration_number}"
    )
    document = create_document(
        owner_type="people.Student",
        owner_id=enrollment.student_id,
        category="transfer_statement",
        title=f"Declaração de transferência · {period.name}",
        upload=UploadedFile(f"declaracao-transferencia-{student.registration_number}.pdf", pdf),
        data_class=DataClass.PERSONAL,
    )
    return uuid.UUID(str(document.id))
