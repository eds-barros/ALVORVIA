"""Diário de classe: aulas e chamada (HU-ACA-001; RF-ACA-001; RN-ACA-006, RN-ACA-008; ADR-0036).

Quem escreve:
- o Professor, nas turmas-disciplina em que estava alocado **na data da aula** e até o prazo da etapa;
- a Direção (``academic.diary.override``), em exceção, sempre com justificativa auditada.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.academic.models import Attendance, DiaryClosure, Lesson
from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import SectionInfo, section_infos, teacher_allocations
from apps.enrollment.interfaces import SectionMember, section_members
from apps.institution.interfaces import StageInfo, period_info, period_school_dates, period_stages

MAX_CLASS_HOURS = Decimal("12")
TEXT_MAX = 5000
REASON_MAX = 1000
CLOSED = "closed"
ST = Attendance.Status


@dataclass(frozen=True, slots=True)
class Author:
    """Quem está escrevendo no diário: professor alocado ou Direção em exceção."""

    teacher_id: uuid.UUID | None
    can_override: bool
    reason: str = ""


@dataclass(frozen=True, slots=True)
class LessonInput:
    date: date
    class_hours: Decimal = Decimal("1")
    plan: str = ""
    content: str = ""


@dataclass(frozen=True, slots=True)
class AttendanceEntry:
    section_enrollment_id: uuid.UUID
    status: str
    justification: str = ""


def _invalid(field: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field: [message]})


def _audit(action: str, lesson: Lesson, changes: dict[str, Any], reason: str = "") -> None:
    record(
        action,
        entity_type=Lesson._meta.label,
        entity_id=lesson.id,
        unit_id=lesson.unit_id,
        changes=changes,
        reason=reason,
    )


def get_section(section_id: uuid.UUID) -> SectionInfo:
    section = section_infos([section_id]).get(section_id)
    if section is None:
        raise NotFoundError("Turma-disciplina não encontrada.", code="section_not_found")
    return section


def get_lesson(lesson_id: uuid.UUID, *, lock: bool = False) -> Lesson:
    qs = Lesson.objects.select_for_update() if lock else Lesson.objects.all()
    lesson: Lesson | None = qs.filter(id=lesson_id).first()
    if lesson is None:
        raise NotFoundError("Aula não encontrada.", code="lesson_not_found")
    return lesson


def is_allocated(teacher_id: uuid.UUID | None, section_id: uuid.UUID, on: date | None = None) -> bool:
    """O professor está (ou esteve, sem data) alocado na turma-disciplina?"""
    if teacher_id is None:
        return False
    return any(
        a.section_id == section_id and (on is None or a.covers(on)) for a in teacher_allocations(teacher_id)
    )  # fmt: skip


def stage_on(period_id: uuid.UUID, on: date) -> StageInfo | None:
    return next((s for s in period_stages(period_id) if s.start_date <= on <= s.end_date), None)


def lock_closure(section: SectionInfo, stage: StageInfo) -> DiaryClosure:
    """Situação do diário na etapa, travada até o fim da transação: lançar e fechar não se cruzam."""
    key = {"section_id": section.id, "grading_period_id": stage.id}
    DiaryClosure.objects.get_or_create(
        **key, defaults={"unit_id": section.unit_id, "academic_period_id": section.academic_period_id}
    )
    closure: DiaryClosure = DiaryClosure.objects.select_for_update().get(**key)
    return closure


def _authorize(section: SectionInfo, on: date, author: Author, *, lock: bool = True) -> str:
    """Confere escopo, período, etapa e prazo. Retorna a justificativa a auditar (vazia para o professor)."""
    allocated = is_allocated(author.teacher_id, section.id, on)
    if not allocated and not author.can_override:
        raise PermissionDeniedError("Você não está alocado nesta turma na data da aula.", code="section_out_of_scope")
    period = period_info(section.academic_period_id)
    if period is None or period.status == CLOSED:
        raise _invalid("date", "O período letivo está encerrado.", code="period_closed")
    stage = stage_on(section.academic_period_id, on)
    if stage is None:
        raise _invalid("date", "A data não pertence a nenhuma etapa do período letivo.", code="date_without_stage")
    if stage.is_closed:
        raise _invalid("date", f"A etapa {stage.name} está fechada.", code="stage_closed")
    if lock:
        closure: DiaryClosure | None = lock_closure(section, stage)
    else:
        closure = DiaryClosure.objects.filter(section_id=section.id, grading_period_id=stage.id).first()
    status = closure.status if closure else DiaryClosure.Status.OPEN
    if status == DiaryClosure.Status.CLOSED:
        raise _invalid(
            "date",
            f"O diário de {stage.name} está fechado. Só a Direção pode reabrir, com justificativa.",
            code="diary_closed",
        )
    # Diário reaberto: o professor corrige mesmo depois do prazo.
    is_late = timezone.localdate() > stage.entry_deadline and status != DiaryClosure.Status.REOPENED
    if allocated and not is_late:
        return ""
    if not author.can_override:
        raise _invalid(
            "date",
            f"O prazo da etapa {stage.name} terminou em {stage.entry_deadline:%d/%m/%Y}. Procure a Coordenação.",
            code="entry_deadline_passed",
        )
    reason = author.reason.strip()
    if not reason or len(reason) > REASON_MAX:
        raise _invalid("reason", "Informe a justificativa da correção.", code="reason_required")
    return reason


def stage_reference(stage: StageInfo) -> date:
    """Data que define professor e alunos da etapa: hoje ou, se ela já terminou, o último dia."""
    return min(timezone.localdate(), stage.end_date)


def authorize_stage(section: SectionInfo, stage: StageInfo, author: Author) -> str:
    """Mesma regra da aula, para notas e fechamento da etapa."""
    if stage.start_date > timezone.localdate():
        raise _invalid("stage_id", f"A etapa {stage.name} ainda não começou.", code="stage_not_started")
    return _authorize(section, stage_reference(stage), author)


def stage_condition(section: SectionInfo, stage: StageInfo, author: Author) -> tuple[bool, bool, str]:
    if stage.start_date > timezone.localdate():
        return False, False, f"A etapa {stage.name} ainda não começou."
    return write_condition(section, stage_reference(stage), author)


def write_condition(section: SectionInfo, on: date, author: Author) -> tuple[bool, bool, str]:
    """Para a tela: ``(pode escrever, precisa de justificativa, motivo do bloqueio)``."""
    try:
        _authorize(section, on, author, lock=False)
    except DomainError as exc:
        if exc.code == "reason_required":
            return True, True, ""
        return False, False, str(exc.detail)
    return True, False, ""


def _clean(data: LessonInput, section: SectionInfo) -> LessonInput:
    hours = data.class_hours
    if not (Decimal("0") < hours <= MAX_CLASS_HOURS) or hours != hours.quantize(Decimal("0.01")):
        raise _invalid("class_hours", f"Informe uma carga entre 0,01 e {MAX_CLASS_HOURS} horas-aula.")
    for name, value in (("plan", data.plan), ("content", data.content)):
        if len(value) > TEXT_MAX:
            raise _invalid(name, f"Use até {TEXT_MAX} caracteres.")
    if data.date not in period_school_dates(section.academic_period_id):
        raise _invalid(
            "date",
            "A data não é um dia letivo do calendário da unidade. Para reposição, cadastre um dia letivo extra.",
            code="not_school_day",
        )
    return LessonInput(data.date, hours, data.plan.strip(), data.content.strip())


@transaction.atomic
def create_lesson(section_id: uuid.UUID, data: LessonInput, author: Author) -> Lesson:
    """Registra uma aula dada ou planejada (data futura)."""
    section = get_section(section_id)
    reason = _authorize(section, data.date, author)
    data = _clean(data, section)
    lesson: Lesson = Lesson.objects.create(
        section_id=section.id,
        unit_id=section.unit_id,
        academic_period_id=section.academic_period_id,
        date=data.date,
        class_hours=data.class_hours,
        plan=data.plan,
        content=data.content,
        teacher_id=author.teacher_id,
    )
    _audit(AuditAction.CREATE, lesson, {"date": [None, data.date.isoformat()]}, reason)
    return lesson


@transaction.atomic
def update_lesson(lesson_id: uuid.UUID, data: LessonInput, author: Author) -> Lesson:
    """Altera a aula. Mudar a carga ajusta as faltas; a data não muda depois da chamada."""
    lesson = get_lesson(lesson_id, lock=True)
    section = get_section(lesson.section_id)
    reason = _authorize(section, lesson.date, author)
    if data.date != lesson.date:
        if lesson.attendance_taken_at is not None:
            raise _invalid("date", "A data não pode mudar depois da chamada.", code="attendance_taken")
        reason = _authorize(section, data.date, author)
    data = _clean(data, section)
    changes: dict[str, Any] = {}
    for name in ("date", "class_hours", "plan", "content"):
        old, new = getattr(lesson, name), getattr(data, name)
        if old != new:
            changes[name] = [str(old), str(new)]
            setattr(lesson, name, new)
    if not changes:
        return lesson
    lesson.save()
    if "class_hours" in changes:
        lesson.attendances.exclude(status=ST.PRESENT).update(absent_hours=lesson.class_hours)
    _audit(AuditAction.UPDATE, lesson, changes, reason)
    return lesson


@transaction.atomic
def delete_lesson(lesson_id: uuid.UUID, author: Author) -> None:
    """Exclui a aula registrada por engano. Com chamada feita, só a Direção, com justificativa."""
    lesson = get_lesson(lesson_id, lock=True)
    reason = _authorize(get_section(lesson.section_id), lesson.date, author)
    if lesson.attendance_taken_at is not None and not reason:
        if not author.can_override:
            raise ConflictError("A chamada já foi feita. Peça a exclusão à Coordenação.", code="attendance_taken")
        reason = author.reason.strip()
        if not reason:
            raise _invalid("reason", "Informe a justificativa da exclusão.", code="reason_required")
    taken = lesson.attendance_taken_at is not None
    _audit(AuditAction.DELETE, lesson, {"date": [lesson.date.isoformat(), None], "attendance": [taken, None]}, reason)
    lesson.delete()


def roster(section_id: uuid.UUID, on: date) -> list[SectionMember]:
    """Alunos que estavam na turma-disciplina na data."""
    return [m for m in section_members([section_id]) if m.is_member_on(on)]


@transaction.atomic
def take_attendance(lesson_id: uuid.UUID, entries: Iterable[AttendanceEntry], author: Author) -> Lesson:
    """Grava a chamada inteira. Quem não vier na lista fica presente (HU-ACA-001)."""
    lesson = get_lesson(lesson_id, lock=True)
    reason = _authorize(get_section(lesson.section_id), lesson.date, author)
    if lesson.date > timezone.localdate():
        raise _invalid("entries", "A chamada só pode ser feita a partir do dia da aula.", code="lesson_in_future")
    members = {m.id for m in roster(lesson.section_id, lesson.date)}
    if not members:
        raise _invalid("entries", "Não há alunos nesta turma na data da aula.", code="roster_empty")
    given = {e.section_enrollment_id: e for e in entries}
    if given.keys() - members:
        raise _invalid(
            "entries", "A lista de alunos mudou. Recarregue a página e confira a chamada.", code="roster_changed"
        )
    current = {a.section_enrollment_id: a for a in lesson.attendances.all()}
    changed: dict[str, list[str | None]] = {}
    new: list[Attendance] = []
    for member_id in members:
        entry = given.get(member_id) or AttendanceEntry(member_id, ST.PRESENT)
        note = entry.justification.strip() if entry.status == ST.JUSTIFIED else ""
        if entry.status == ST.JUSTIFIED and not note:
            raise _invalid("entries", "Informe o motivo de cada falta justificada.", code="justification_required")
        hours = Decimal("0") if entry.status == ST.PRESENT else lesson.class_hours
        row = current.get(member_id)
        if row is None:
            new.append(
                Attendance(
                    lesson=lesson, section_enrollment_id=member_id, status=entry.status, absent_hours=hours,
                    justification=note,
                )
            )  # fmt: skip
        elif (row.status, row.justification) != (entry.status, note):
            changed[str(member_id)] = [row.status, entry.status]
            row.status, row.absent_hours, row.justification = entry.status, hours, note
            row.save(update_fields=["status", "absent_hours", "justification", "updated_at"])
    Attendance.objects.bulk_create(new)
    # Quem deixou a turma com data retroativa sai da chamada refeita.
    lesson.attendances.exclude(section_enrollment_id__in=members).delete()
    is_first = lesson.attendance_taken_at is None
    lesson.attendance_taken_at = timezone.now()
    lesson.save(update_fields=["attendance_taken_at", "updated_at"])
    if is_first or changed or new:
        absent = lesson.attendances.exclude(status=ST.PRESENT).count()
        _audit(
            AuditAction.UPDATE,
            lesson,
            {"attendance": [None if is_first else "refeita", f"{len(members)} alunos, {absent} faltas"], **changed},
            reason,
        )
    return lesson
