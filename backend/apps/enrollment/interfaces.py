"""Contrato público do módulo enrollment para os demais módulos."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from django.db.models import QuerySet
from django.utils import timezone

from apps.enrollment.models import Enrollment, EnrollmentMovement, SectionEnrollment
from apps.enrollment.services import import_current_enrollment, seats_taken, students_enrolled


@dataclass(frozen=True, slots=True)
class SectionMember:
    """Aluno em uma turma-disciplina, no intervalo ``[start_date, end_date)``.

    A data de saída não conta: na troca de turma, o aluno já está na turma nova nesse dia.
    """

    id: uuid.UUID
    section_id: uuid.UUID
    enrollment_id: uuid.UUID
    student_id: uuid.UUID
    start_date: date
    end_date: date | None

    def is_member_on(self, on: date) -> bool:
        return self.start_date <= on and (self.end_date is None or on < self.end_date)


@dataclass(frozen=True, slots=True)
class EnrollmentInfo:
    id: uuid.UUID
    student_id: uuid.UUID
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    level_id: uuid.UUID
    class_group_id: uuid.UUID | None
    status: str
    financial_guardian_id: uuid.UUID
    confirmed_on: date | None
    #: Plano de pagamento escolhido; sem escolha, vale o principal da série (ADR-0047).
    payment_plan_id: uuid.UUID | None
    #: Trazida de outro sistema: as dívidas dela entram pelos saldos importados, sem gerar parcelas.
    imported: bool = False


@dataclass(frozen=True, slots=True)
class MoveInfo:
    """Movimentação já efetivada."""

    kind: str
    effective_date: date


def _members(qs: QuerySet[SectionEnrollment]) -> list[SectionMember]:
    rows = qs.exclude(status=SectionEnrollment.Status.CANCELLED).select_related("enrollment")
    return [
        SectionMember(r.id, r.section_id, r.enrollment_id, r.enrollment.student_id, r.start_date, r.end_date)
        for r in rows
    ]


def section_members(section_ids: Iterable[uuid.UUID]) -> list[SectionMember]:
    """Todos os vínculos das turmas-disciplina, inclusive os encerrados."""
    return _members(SectionEnrollment.objects.filter(section_id__in=list(section_ids)))


def enrollment_members(enrollment_ids: Iterable[uuid.UUID]) -> list[SectionMember]:
    """Todos os vínculos das matrículas, inclusive os das turmas de onde o aluno já saiu."""
    return _members(SectionEnrollment.objects.filter(enrollment_id__in=list(enrollment_ids)))


def _info(e: Enrollment) -> EnrollmentInfo:
    return EnrollmentInfo(
        e.id, e.student_id, e.unit_id, e.academic_period_id, e.level_id, e.class_group_id, e.status,
        e.financial_guardian_id, timezone.localdate(e.confirmed_at) if e.confirmed_at else None,
        e.payment_plan_id, e.imported,
    )  # fmt: skip


def active_enrollments(period_ids: Iterable[uuid.UUID]) -> list[EnrollmentInfo]:
    """Matrículas ativas dos períodos letivos."""
    qs = Enrollment.objects.filter(academic_period_id__in=list(period_ids), status=Enrollment.Status.ACTIVE)
    # Só as colunas usadas por ``_info``: são todas as matrículas do período.
    fields = ("student_id", "unit_id", "academic_period_id", "level_id", "class_group_id", "status",
              "financial_guardian_id", "confirmed_at", "payment_plan_id", "imported")  # fmt: skip
    return [_info(e) for e in qs.only(*fields)]


def active_members(section_ids: Iterable[uuid.UUID]) -> QuerySet[SectionEnrollment]:
    """Vínculos das matrículas ativas nas turmas-disciplina, para somar no banco (subconsulta)."""
    return SectionEnrollment.objects.filter(
        section_id__in=list(section_ids), enrollment__status=Enrollment.Status.ACTIVE
    )


def students_enrolled_in(unit_ids: Iterable[uuid.UUID]) -> QuerySet[Enrollment, uuid.UUID]:
    """Ids dos alunos com matrícula ativa nas unidades, que pode não ser a unidade do cadastro (subconsulta)."""
    return Enrollment.objects.filter(unit_id__in=list(unit_ids), status=Enrollment.Status.ACTIVE).values_list(
        "student_id", flat=True
    )


def class_enrollments(class_group_ids: Iterable[uuid.UUID]) -> list[EnrollmentInfo]:
    """Matrículas ativas das turmas."""
    qs = Enrollment.objects.filter(class_group_id__in=list(class_group_ids), status=Enrollment.Status.ACTIVE)
    return [_info(e) for e in qs]


def class_roster(class_group_id: uuid.UUID) -> list[EnrollmentInfo]:
    """Matrículas efetivadas da turma, inclusive as já encerradas (trancadas, transferidas, canceladas)."""
    return [_info(e) for e in Enrollment.objects.filter(class_group_id=class_group_id, confirmed_at__isnull=False)]


def status_label(status: str) -> str:
    return str(Enrollment.Status(status).label)


def enrollment_info(enrollment_id: uuid.UUID) -> EnrollmentInfo | None:
    """Matrícula efetivada, em qualquer situação posterior."""
    e = Enrollment.objects.filter(id=enrollment_id, confirmed_at__isnull=False).first()
    return _info(e) if e else None


def any_enrollment_info(enrollment_id: uuid.UUID) -> EnrollmentInfo | None:
    """Matrícula em qualquer situação, inclusive antes da efetivação."""
    e = Enrollment.objects.filter(id=enrollment_id).first()
    return _info(e) if e else None


def student_enrollments(student_ids: Iterable[uuid.UUID]) -> list[EnrollmentInfo]:
    """Matrículas efetivadas dos alunos (inclusive as encerradas), da mais recente à mais antiga."""
    qs = Enrollment.objects.filter(student_id__in=list(student_ids), confirmed_at__isnull=False)
    return [_info(e) for e in qs.order_by("-confirmed_at")]


def enrollment_infos(enrollment_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, EnrollmentInfo]:
    """Matrículas efetivadas, por identificador."""
    qs = Enrollment.objects.filter(id__in=list(enrollment_ids), confirmed_at__isnull=False)
    return {e.id: _info(e) for e in qs}


def existing_enrollments(enrollment_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    """Quais matrículas ainda existem, em qualquer situação (conferência da migração)."""
    return set(Enrollment.objects.filter(id__in=list(enrollment_ids)).values_list("id", flat=True))


def chosen_plans(plan_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    """Quais desses planos de pagamento foram escolhidos em alguma matrícula não cancelada."""
    qs = Enrollment.objects.filter(payment_plan_id__in=list(plan_ids)).exclude(status=Enrollment.Status.CANCELLED)
    return {x for x in qs.values_list("payment_plan_id", flat=True) if x}


def enrollment_moves(enrollment_id: uuid.UUID) -> list[MoveInfo]:
    """Movimentações efetivadas da matrícula, na ordem em que valeram."""
    qs = EnrollmentMovement.objects.filter(enrollment_id=enrollment_id, status=EnrollmentMovement.Status.APPLIED)
    return [MoveInfo(m.kind, m.effective_date) for m in qs.order_by("effective_date", "applied_at")]


__all__ = [
    "EnrollmentInfo",
    "MoveInfo",
    "SectionMember",
    "active_enrollments",
    "any_enrollment_info",
    "chosen_plans",
    "class_enrollments",
    "class_roster",
    "enrollment_info",
    "enrollment_infos",
    "enrollment_members",
    "enrollment_moves",
    "existing_enrollments",
    "import_current_enrollment",
    "seats_taken",
    "section_members",
    "status_label",
    "student_enrollments",
    "students_enrolled",
    "students_enrolled_in",
]
