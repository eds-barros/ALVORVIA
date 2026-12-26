"""Calendário de provas (RF-ACA-019, RF-POR-002).

A gestão marca as provas por turma e publica. Prova publicada aparece no portal do aluno e da família
e para os professores; em rascunho, só para quem monta o calendário. É independente da avaliação do
diário (``Assessment``), que guarda peso e nota e continua sendo do professor.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, time
from typing import Any, ClassVar

from django.db import transaction
from django.utils import timezone

from apps.academic.diary import CLOSED, get_section
from apps.academic.models import Exam
from apps.audit.interfaces import AuditAction, record
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.interfaces import SectionInfo, section_infos
from apps.enrollment.interfaces import enrollment_infos, enrollment_members, section_members, student_enrollments
from apps.institution.interfaces import period_info, period_school_dates

NAME_MAX = 60
CONTENT_MAX = 2000
BATCH_MAX = 40
ACTIVE = "active"


@dataclass(frozen=True, slots=True)
class ExamInput:
    name: str
    date: date
    start_time: time | None = None
    content: str = ""
    is_published: bool = False


@dataclass(frozen=True, kw_only=True)
class ExamCalendarChanged(DomainEvent):
    """Provas publicadas, alteradas ou retiradas do calendário de um aluno, em uma única operação."""

    event_type: ClassVar[str] = "ExamCalendarChanged"
    aggregate_type: ClassVar[str] = "enrollment.Enrollment"
    student_id: uuid.UUID
    unit_id: uuid.UUID
    kind: str
    exams: list[dict[str, str]]


PUBLISHED, CHANGED, REMOVED = "published", "changed", "removed"


@dataclass(frozen=True, slots=True)
class _Notified:
    """O que a família precisa saber da prova, e as datas em que o aluno precisa estar na turma."""

    exam: Exam
    dates: frozenset[date]


def _announce(kind: str, items: Sequence[_Notified]) -> None:
    """Avisa cada aluno uma vez por operação, com todas as provas dele. Prova passada não gera aviso."""
    today = timezone.localdate()
    upcoming = [x for x in items if max(x.dates) >= today]
    if not upcoming:
        return
    sections = section_infos({x.exam.section_id for x in upcoming})
    members = section_members({x.exam.section_id for x in upcoming})
    enrollments = enrollment_infos({m.enrollment_id for m in members})
    found: dict[uuid.UUID, list[Exam]] = {}
    for x in sorted(upcoming, key=lambda n: (n.exam.date, n.exam.start_time or time.min)):
        reached = {
            m.enrollment_id
            for m in members
            if m.section_id == x.exam.section_id and any(m.is_member_on(d) for d in x.dates)
        }
        for enrollment_id in reached:
            info = enrollments.get(enrollment_id)
            if info is not None and info.status == ACTIVE and x.exam.section_id in sections:
                found.setdefault(enrollment_id, []).append(x.exam)
    for enrollment_id, exams in found.items():
        publish(
            ExamCalendarChanged(
                aggregate_id=enrollment_id,
                student_id=enrollments[enrollment_id].student_id,
                unit_id=exams[0].unit_id,
                kind=kind,
                exams=[
                    {
                        "subject_name": sections[e.section_id].subject_name, "name": e.name,
                        "date": e.date.isoformat(),
                        "start_time": e.start_time.strftime("%H:%M") if e.start_time else "",
                    }
                    for e in exams
                ],
            )
        )  # fmt: skip


def _on_date(exam: Exam, *others: date) -> _Notified:
    return _Notified(exam, frozenset({exam.date, *others}))


def _invalid(field: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field: [message]})


def _audit(action: str, exam: Exam, changes: dict[str, Any]) -> None:
    record(action, entity_type=Exam._meta.label, entity_id=exam.id, unit_id=exam.unit_id, changes=changes)


def get_exam(exam_id: uuid.UUID, *, lock: bool = False) -> Exam:
    qs = Exam.objects.select_for_update() if lock else Exam.objects.all()
    exam: Exam | None = qs.filter(id=exam_id).first()
    if exam is None:
        raise NotFoundError("Prova não encontrada.", code="exam_not_found")
    return exam


def _check_date(section: SectionInfo, on: date, school_dates: set[date]) -> None:
    period = period_info(section.academic_period_id)
    if period is None or period.status == CLOSED:
        raise _invalid("date", "O período letivo está encerrado.", code="period_closed")
    if on not in school_dates:
        raise _invalid(
            "date", f"{section.subject_name}: {on:%d/%m/%Y} não é dia letivo do período.", code="not_school_day"
        )


def _save(section: SectionInfo, data: ExamInput, item: Exam | None = None) -> Exam:
    name = data.name.strip()
    if not name:
        raise _invalid("name", "Informe o nome da prova.")
    same = Exam.objects.filter(section_id=section.id, date=data.date, name__iexact=name)
    if (same.exclude(id=item.id) if item else same).exists():
        raise ConflictError(
            f"{section.subject_name} já tem uma prova com este nome em {data.date:%d/%m/%Y}.", code="exam_duplicate"
        )
    new: dict[str, Any] = {
        "name": name, "date": data.date, "start_time": data.start_time, "content": data.content.strip(),
        "is_published": data.is_published,
    }  # fmt: skip
    if item is None:
        item = Exam(
            section_id=section.id, class_group_id=section.class_group_id, unit_id=section.unit_id, **new
        )  # fmt: skip
        item.save()
        _audit(AuditAction.CREATE, item, {f: [None, str(v)] for f, v in new.items() if v not in (None, "")})
        return item
    changes = {f: [str(getattr(item, f)), str(v)] for f, v in new.items() if getattr(item, f) != v}
    if changes:
        for f, v in new.items():
            setattr(item, f, v)
        item.save()
        _audit(AuditAction.UPDATE, item, changes)
    return item


@transaction.atomic
def create_exams(rows: Sequence[tuple[SectionInfo, ExamInput]]) -> list[Exam]:
    """Cadastra o conjunto de provas de uma vez: ou entram todas, ou nenhuma."""
    dates = {p: period_school_dates(p) for p in {section.academic_period_id for section, _ in rows}}
    created = []
    for section, data in rows:
        _check_date(section, data.date, dates[section.academic_period_id])
        created.append(_save(section, data))
    _announce(PUBLISHED, [_on_date(x) for x in created if x.is_published])
    return created


def _shown(exam: Exam) -> tuple[Any, ...]:
    """O que o portal mostra da prova: mudar qualquer um destes campos gera aviso."""
    return (exam.name, exam.date, exam.start_time, exam.content)


@transaction.atomic
def update_exam(exam_id: uuid.UUID, data: ExamInput) -> Exam:
    item = get_exam(exam_id, lock=True)
    section = get_section(item.section_id)
    if data.date != item.date:  # prova já aplicada continua editável depois que o calendário muda
        _check_date(section, data.date, period_school_dates(section.academic_period_id))
    was_published, before, old_date = item.is_published, _shown(item), item.date
    if was_published and not data.is_published:
        _announce(REMOVED, [_on_date(item)])  # antes de gravar: a família só conhece os dados antigos
    saved = _save(section, data, item)
    if saved.is_published and not was_published:
        _announce(PUBLISHED, [_on_date(saved)])
    elif saved.is_published and _shown(saved) != before:
        _announce(CHANGED, [_on_date(saved, old_date)])
    return saved


@transaction.atomic
def delete_exam(exam_id: uuid.UUID) -> None:
    item = get_exam(exam_id, lock=True)
    _audit(AuditAction.DELETE, item, {"name": [item.name, None], "date": [str(item.date), None]})
    if item.is_published:
        _announce(REMOVED, [_on_date(item)])
    item.delete()


@transaction.atomic
def publish_exams(exam_ids: Iterable[uuid.UUID]) -> int:
    """Publica os rascunhos informados. Retorna quantos mudaram."""
    drafts = list(Exam.objects.select_for_update().filter(id__in=list(exam_ids), is_published=False))
    for item in drafts:
        item.is_published = True
        item.save()
        _audit(AuditAction.UPDATE, item, {"is_published": ["False", "True"]})
    _announce(PUBLISHED, [_on_date(x) for x in drafts])
    return len(drafts)


def student_exams(student_id: uuid.UUID) -> list[Exam]:
    """Provas publicadas das turmas-disciplina em que o aluno está na data da prova."""
    active = [e.id for e in student_enrollments([student_id]) if e.status == ACTIVE]
    members = enrollment_members(active)
    exams = Exam.objects.filter(section_id__in={m.section_id for m in members}, is_published=True)
    return [x for x in exams if any(m.section_id == x.section_id and m.is_member_on(x.date) for m in members)]
