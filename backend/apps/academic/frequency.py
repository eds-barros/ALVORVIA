"""Apuração da frequência e alerta de faltas (RF-ACA-018; RN-ACA-001, RN-ACA-009; ADR-0036).

A frequência é contada em horas-aula. Na educação básica, o limite vale para o período inteiro, somando
as disciplinas que contam para frequência. Falta justificada conta como falta (RN-ACA-008).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import ClassVar

from django.db import transaction

from apps.academic.models import Attendance, AttendanceAlert, Lesson
from apps.core.events import DomainEvent, publish
from apps.curriculum.interfaces import SectionInfo, section_infos
from apps.enrollment.interfaces import (
    EnrollmentInfo,
    SectionMember,
    active_enrollments,
    enrollment_members,
    student_enrollments,
)
from apps.institution.interfaces import resolve_parameter, running_periods

ZERO = Decimal("0")


@dataclass(frozen=True, kw_only=True)
class AttendanceThresholdReached(DomainEvent):
    """Aluno atingiu um percentual do limite de faltas (RN-ACA-009)."""

    event_type: ClassVar[str] = "AttendanceThresholdReached"
    aggregate_type: ClassVar[str] = "enrollment.Enrollment"
    student_id: uuid.UUID
    unit_id: uuid.UUID
    threshold_pct: int


@dataclass(slots=True)
class Tally:
    """Horas-aula com chamada e faltas de um aluno em uma turma-disciplina."""

    given: Decimal = ZERO
    absent: Decimal = ZERO
    justified: Decimal = ZERO

    def add(self, other: Tally) -> None:
        self.given += other.given
        self.absent += other.absent
        self.justified += other.justified

    @property
    def attendance_pct(self) -> Decimal | None:
        """Percentual de presença até agora; ``None`` sem aulas."""
        if not self.given:
            return None
        return ((self.given - self.absent) * 100 / self.given).quantize(Decimal("0.1"))


@dataclass(frozen=True, slots=True)
class StudentFrequency:
    enrollment: EnrollmentInfo
    total: Tally
    #: Disciplina → apuração (soma das turmas pelas quais o aluno passou).
    subjects: dict[str, Tally]
    limit_hours: Decimal
    min_pct: Decimal


def tallies(members: Iterable[SectionMember], *, absences_only: bool = False) -> dict[uuid.UUID, Tally]:
    """Apuração por vínculo. Ignora aulas fora do intervalo em que o aluno esteve na turma."""
    by_id = {m.id: m for m in members}
    found: dict[uuid.UUID, Tally] = defaultdict(Tally)
    rows = Attendance.objects.filter(section_enrollment_id__in=list(by_id))
    if absences_only:
        rows = rows.exclude(status=Attendance.Status.PRESENT)
    fields = ("section_enrollment_id", "status", "absent_hours", "lesson__class_hours", "lesson__date")
    for member_id, status, absent, hours, on in rows.values_list(*fields).iterator():
        if not by_id[member_id].is_member_on(on):
            continue
        tally = found[member_id]
        tally.given += hours
        tally.absent += absent
        if status == Attendance.Status.JUSTIFIED:
            tally.justified += absent
    return found


def _limit(members: list[SectionMember], sections: dict[uuid.UUID, SectionInfo], min_pct: Decimal) -> Decimal:
    """Faltas permitidas no período: carga das disciplinas atuais × (100% − frequência mínima)."""
    workload = sum(
        (
            sections[m.section_id].workload_hours
            for m in members
            if m.end_date is None and m.section_id in sections and sections[m.section_id].counts_for_attendance
        ),
        ZERO,
    )
    return (workload * (100 - min_pct) / 100).quantize(Decimal("0.01"))


def _min_pct(unit_id: uuid.UUID) -> Decimal:
    return Decimal(str(resolve_parameter("academic.min_attendance_pct", unit_id)))


def frequencies(enrollments: list[EnrollmentInfo], *, absences_only: bool = False) -> list[StudentFrequency]:
    """Frequência de cada matrícula no período, somando as turmas pelas quais o aluno passou."""
    members: dict[uuid.UUID, list[SectionMember]] = defaultdict(list)
    for m in enrollment_members([e.id for e in enrollments]):
        members[m.enrollment_id].append(m)
    everyone = [m for group in members.values() for m in group]
    sections = section_infos({m.section_id for m in everyone})
    counted = tallies(everyone, absences_only=absences_only)
    min_pct = {unit_id: _min_pct(unit_id) for unit_id in {e.unit_id for e in enrollments}}
    out = []
    for e in enrollments:
        total = Tally()
        subjects: dict[str, Tally] = {}
        for m in members[e.id]:
            section = sections.get(m.section_id)
            if section is None or not section.counts_for_attendance:
                continue
            tally = counted.get(m.id, Tally())
            subjects.setdefault(section.subject_name, Tally()).add(tally)
            total.add(tally)
        limit = _limit(members[e.id], sections, min_pct[e.unit_id])
        out.append(StudentFrequency(e, total, dict(sorted(subjects.items())), limit, min_pct[e.unit_id]))
    return out


def student_frequency(student_id: uuid.UUID) -> list[StudentFrequency]:
    """Frequência do aluno nos períodos em andamento (portal)."""
    running = {p.id for p in running_periods()}
    return frequencies([e for e in student_enrollments([student_id]) if e.academic_period_id in running])


def _thresholds(unit_id: uuid.UUID) -> list[int]:
    codes = ("academic.attendance_first_alert_pct", "academic.attendance_second_alert_pct")
    return sorted({int(resolve_parameter(code, unit_id)) for code in codes})


@transaction.atomic
def raise_alerts() -> int:
    """Rotina diária: um alerta por matrícula e percentual. Avisa só do maior percentual novo."""
    enrollments = active_enrollments([p.id for p in running_periods()])
    already: dict[uuid.UUID, set[int]] = defaultdict(set)
    rows = AttendanceAlert.objects.filter(enrollment_id__in=[e.id for e in enrollments])
    for enrollment_id, pct in rows.values_list("enrollment_id", "threshold_pct"):
        already[enrollment_id].add(pct)
    thresholds = {unit_id: _thresholds(unit_id) for unit_id in {e.unit_id for e in enrollments}}
    raised = 0
    for item in frequencies(enrollments, absences_only=True):
        e = item.enrollment
        if item.limit_hours <= 0:
            continue
        reached = [
            pct
            for pct in thresholds[e.unit_id]
            if item.total.absent * 100 >= item.limit_hours * pct and pct not in already[e.id]
        ]
        if not reached:
            continue
        AttendanceAlert.objects.bulk_create(
            AttendanceAlert(
                enrollment_id=e.id, student_id=e.student_id, unit_id=e.unit_id,
                academic_period_id=e.academic_period_id, class_group_id=e.class_group_id, threshold_pct=pct,
                absent_hours=item.total.absent, limit_hours=item.limit_hours,
            )
            for pct in reached
        )  # fmt: skip
        if max(reached) > max(already[e.id], default=0):
            publish(
                AttendanceThresholdReached(
                    aggregate_id=e.id, student_id=e.student_id, unit_id=e.unit_id, threshold_pct=max(reached)
                )
            )
        raised += 1
    return raised


@dataclass(frozen=True, slots=True)
class LessonSummary:
    total: int = 0
    pending: int = 0
    last_date: date | None = None


def lesson_summaries(section_ids: list[uuid.UUID], today: date) -> dict[uuid.UUID, LessonSummary]:
    """Aulas até hoje, quantas sem chamada e a data da última, por turma-disciplina."""
    rows: dict[uuid.UUID, LessonSummary] = {}
    lessons = Lesson.objects.filter(section_id__in=section_ids, date__lte=today).order_by("date")
    for section_id, on, taken in lessons.values_list("section_id", "date", "attendance_taken_at"):
        old = rows.get(section_id, LessonSummary())
        rows[section_id] = LessonSummary(old.total + 1, old.pending + (taken is None), on)
    return rows
