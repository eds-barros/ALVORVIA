"""Montagem e publicação do quadro de horários (RF-ACA-012, RN-ACA-011, ADR-0056)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, time, timedelta
from itertools import pairwise
from typing import Any

from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.interfaces import SectionInfo, room_infos, section_infos, sections_in
from apps.institution.interfaces import PeriodInfo, period_info, unit_offers
from apps.scheduling.board import find_conflicts
from apps.scheduling.models import BellSchedule, BellSlot, Timetable, TimetableEntry

SLOTS_MAX = 20
SPLIT_MAX = 4
SATURDAY = 6
CLOSED = "closed"
Status = Timetable.Status


def _invalid(field: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field: [message]})


def _audit(action: str, item: BellSchedule | Timetable, changes: dict[str, Any]) -> None:
    record(action, entity_type=item._meta.label, entity_id=item.id, unit_id=item.unit_id, changes=changes)


# ------------------------------------------------------------------ horários de aula


@dataclass(frozen=True, slots=True)
class SlotInput:
    start_time: time
    end_time: time
    id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class BellScheduleInput:
    name: str
    has_saturday: bool
    slots: Sequence[SlotInput]


def get_bell_schedule(bell_schedule_id: uuid.UUID, *, lock: bool = False) -> BellSchedule:
    qs = BellSchedule.objects.select_for_update() if lock else BellSchedule.objects.all()
    item: BellSchedule | None = qs.filter(id=bell_schedule_id).first()
    if item is None:
        raise NotFoundError("Conjunto de horários não encontrado.", code="bell_schedule_not_found")
    return item


def _clean_bell(unit_id: uuid.UUID, data: BellScheduleInput, current: BellSchedule | None) -> list[SlotInput]:
    name = data.name.strip()
    if not name:
        raise _invalid("name", "Informe o nome.")
    same = BellSchedule.objects.filter(unit_id=unit_id, name__iexact=name)
    if (same.exclude(id=current.id) if current else same).exists():
        raise ConflictError("Já existe um conjunto de horários com este nome na unidade.", code="bell_schedule_exists")
    slots = sorted(data.slots, key=lambda s: s.start_time)
    if not 1 <= len(slots) <= SLOTS_MAX:
        raise _invalid("slots", f"Informe de 1 a {SLOTS_MAX} horários.")
    if any(s.end_time <= s.start_time for s in slots):
        raise _invalid("slots", "O fim de cada aula deve ser depois do início.")
    if any(b.start_time < a.end_time for a, b in pairwise(slots)):
        raise _invalid("slots", "Há horários sobrepostos.")
    return slots


def _describe(slots: Sequence[SlotInput | BellSlot]) -> str:
    return ", ".join(f"{s.start_time:%H:%M}-{s.end_time:%H:%M}" for s in slots)


@transaction.atomic
def create_bell_schedule(unit_id: uuid.UUID, data: BellScheduleInput) -> BellSchedule:
    if not unit_offers(unit_id):
        raise _invalid("unit_id", "Unidade não encontrada ou sem oferta de ensino.", "unit_not_found")
    slots = _clean_bell(unit_id, data, None)
    item = BellSchedule.objects.create(unit_id=unit_id, name=data.name.strip(), has_saturday=data.has_saturday)
    for s in slots:
        BellSlot.objects.create(bell_schedule=item, start_time=s.start_time, end_time=s.end_time)
    _audit(AuditAction.CREATE, item, {"name": [None, item.name], "slots": [None, _describe(slots)]})
    return item


@transaction.atomic
def update_bell_schedule(bell_schedule_id: uuid.UUID, data: BellScheduleInput) -> BellSchedule:
    """Horário usado por quadro publicado não muda: o que a família já viu continua valendo."""
    item = get_bell_schedule(bell_schedule_id, lock=True)
    slots = _clean_bell(item.unit_id, data, item)
    before = list(item.slots.all())
    current = {s.id: s for s in before}
    if any(s.id is not None and s.id not in current for s in slots) or len({s.id for s in slots if s.id}) != sum(
        s.id is not None for s in slots
    ):
        raise _invalid("slots", "Horário não encontrado neste conjunto.")
    old, new = _describe(before), _describe(slots)
    times_changed = old != new or {s.id for s in slots} != set(current)
    if (times_changed or item.has_saturday != data.has_saturday) and item.timetables.exclude(
        status=Status.DRAFT
    ).exists():
        raise ConflictError(
            "Estes horários estão em um quadro já publicado. Duplique o conjunto para mudar os horários.",
            code="bell_schedule_in_use",
        )
    removed = set(current) - {s.id for s in slots}
    used = TimetableEntry.objects.filter(slot__bell_schedule=item)
    if used.filter(slot_id__in=removed).exists():
        raise ConflictError("Há aulas em um horário retirado. Remova as aulas primeiro.", code="slot_in_use")
    if not data.has_saturday and used.filter(weekday=SATURDAY).exists():
        raise ConflictError("Há aulas no sábado. Remova as aulas primeiro.", code="slot_in_use")
    changes: dict[str, Any] = {}
    for name, value in (("name", data.name.strip()), ("has_saturday", data.has_saturday)):
        if getattr(item, name) != value:
            changes[name] = [str(getattr(item, name)), str(value)]
            setattr(item, name, value)
    if old != new:
        changes["slots"] = [old, new]
    BellSlot.objects.filter(id__in=removed).delete()
    for s in slots:
        slot = current[s.id] if s.id else BellSlot(bell_schedule=item)
        slot.start_time, slot.end_time = s.start_time, s.end_time
        slot.save()
    item.save()
    if changes:
        _audit(AuditAction.UPDATE, item, changes)
    return item


@transaction.atomic
def delete_bell_schedule(bell_schedule_id: uuid.UUID) -> None:
    item = get_bell_schedule(bell_schedule_id, lock=True)
    if item.timetables.exists():
        raise ConflictError("Há quadros que usam estes horários.", code="bell_schedule_in_use")
    _audit(AuditAction.DELETE, item, {"name": [item.name, None]})
    item.delete()


# ------------------------------------------------------------------ quadro da turma


@dataclass(frozen=True, slots=True)
class Owner:
    """Turma da escola ou oferta sem turma (superior): cada uma tem o próprio quadro."""

    id: uuid.UUID
    name: str
    is_class_group: bool
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    shift_label: str
    sections: list[SectionInfo]


def owners(sections: Sequence[SectionInfo]) -> list[Owner]:
    groups: dict[uuid.UUID, list[SectionInfo]] = {}
    for x in sections:
        groups.setdefault(x.class_group_id or x.id, []).append(x)
    return [
        Owner(
            id=key, name=items[0].class_group_name or f"{items[0].subject_name} ({items[0].code})",
            is_class_group=items[0].class_group_id is not None, unit_id=items[0].unit_id,
            academic_period_id=items[0].academic_period_id, shift_label=items[0].shift_label, sections=items,
        )
        for key, items in groups.items()
    ]  # fmt: skip


def get_owner(owner_id: uuid.UUID) -> Owner:
    found = sections_in(None, class_group_id=owner_id)
    if not found:
        found = [x for x in section_infos([owner_id]).values() if x.class_group_id is None]
    if not found:
        raise NotFoundError("Turma não encontrada.", code="class_group_not_found")
    return owners(found)[0]


def owned_by(owner_id: uuid.UUID) -> Q:
    return Q(class_group_id=owner_id) | Q(section_id=owner_id)


def get_timetable(timetable_id: uuid.UUID) -> Timetable:
    item: Timetable | None = Timetable.objects.filter(id=timetable_id).first()
    if item is None:
        raise NotFoundError("Quadro de horários não encontrado.", code="timetable_not_found")
    return item


def _draft(timetable_id: uuid.UUID) -> Timetable:
    item: Timetable | None = Timetable.objects.select_for_update().filter(id=timetable_id).first()
    if item is None:
        raise NotFoundError("Quadro de horários não encontrado.", code="timetable_not_found")
    if item.status != Status.DRAFT:
        raise ConflictError(
            "Quadro publicado não é alterado. Crie uma nova versão.", code="timetable_already_published"
        )
    return item


def _open_period(period_id: uuid.UUID) -> PeriodInfo:
    period = period_info(period_id)
    if period is None or period.status == CLOSED:
        raise DomainError("O período letivo está encerrado.", code="period_closed")
    return period


def _check_start(period: PeriodInfo, valid_from: date) -> None:
    if not period.start_date <= valid_from <= period.end_date:
        raise _invalid(
            "valid_from",
            f"A vigência deve começar entre {period.start_date:%d/%m/%Y} e {period.end_date:%d/%m/%Y}.",
            "outside_period",
        )


@transaction.atomic
def create_draft(owner: Owner, bell_schedule_id: uuid.UUID, valid_from: date | None = None) -> Timetable:
    """Abre um rascunho; com os mesmos horários do quadro publicado, começa com as aulas dele."""
    period = _open_period(owner.academic_period_id)
    start = valid_from or min(max(timezone.localdate(), period.start_date), period.end_date)
    _check_start(period, start)
    bell = get_bell_schedule(bell_schedule_id, lock=True)
    if bell.unit_id != owner.unit_id:
        raise _invalid("bell_schedule_id", "Os horários são de outra unidade.", "bell_schedule_other_unit")
    mine = Timetable.objects.filter(owned_by(owner.id))
    if mine.filter(status=Status.DRAFT).exists():
        raise ConflictError("Esta turma já tem um rascunho.", code="timetable_draft_exists")
    item = Timetable.objects.create(
        unit_id=owner.unit_id, academic_period_id=owner.academic_period_id, bell_schedule=bell, valid_from=start,
        class_group_id=owner.id if owner.is_class_group else None,
        section_id=None if owner.is_class_group else owner.id,
    )  # fmt: skip
    source = mine.filter(status=Status.PUBLISHED).order_by("-valid_from").first()
    if source is not None and source.bell_schedule_id == bell.id:
        valid = {s.id for s in owner.sections}
        TimetableEntry.objects.bulk_create(
            TimetableEntry(
                timetable=item, weekday=e.weekday, slot_id=e.slot_id, section_id=e.section_id, room_id=e.room_id
            )
            for e in source.entries.filter(section_id__in=valid)
        )
    _audit(AuditAction.CREATE, item, {"valid_from": [None, str(start)], "bell_schedule": [None, bell.name]})
    return item


@transaction.atomic
def set_start(timetable_id: uuid.UUID, valid_from: date) -> Timetable:
    item = _draft(timetable_id)
    _check_start(_open_period(item.academic_period_id), valid_from)
    if item.valid_from != valid_from:
        _audit(AuditAction.UPDATE, item, {"valid_from": [str(item.valid_from), str(valid_from)]})
        item.valid_from = valid_from
        item.save()
    return item


@dataclass(frozen=True, slots=True)
class CellLesson:
    section_id: uuid.UUID
    room_id: uuid.UUID | None = None


@transaction.atomic
def set_cell(timetable_id: uuid.UUID, weekday: int, slot_id: uuid.UUID, lessons: Sequence[CellLesson]) -> Timetable:
    """Define as aulas de um dia e horário. Mais de uma = turma dividida (exceção da RN-ACA-011).

    Conflito não impede salvar o rascunho; impede publicar.
    """
    item = _draft(timetable_id)
    _open_period(item.academic_period_id)
    bell = BellSchedule.objects.select_for_update().get(id=item.bell_schedule_id)
    if not 1 <= weekday <= (SATURDAY if bell.has_saturday else SATURDAY - 1):
        raise _invalid("weekday", "Dia da semana inválido para estes horários.")
    if not bell.slots.filter(id=slot_id).exists():
        raise _invalid("slot_id", "Horário não encontrado neste conjunto.")
    chosen = [x.section_id for x in lessons]
    if len(chosen) > SPLIT_MAX or len(set(chosen)) != len(chosen):
        raise _invalid("lessons", f"Informe até {SPLIT_MAX} disciplinas diferentes no mesmo horário.")
    if not set(chosen) <= {s.id for s in get_owner(item.owner_id).sections}:
        raise _invalid("lessons", "A disciplina não é desta turma.", "section_not_in_class")
    wanted = {x.room_id for x in lessons if x.room_id}
    rooms = room_infos(wanted)
    if any(r not in rooms or rooms[r].unit_id != item.unit_id or not rooms[r].is_active for r in wanted):
        raise _invalid("lessons", "Sala não encontrada, inativa ou de outra unidade.", "room_unavailable")
    item.entries.filter(weekday=weekday, slot_id=slot_id).delete()
    for x in lessons:
        TimetableEntry.objects.create(
            timetable=item, weekday=weekday, slot_id=slot_id, section_id=x.section_id, room_id=x.room_id
        )
    return item


@transaction.atomic
def delete_draft(timetable_id: uuid.UUID) -> None:
    item = _draft(timetable_id)
    _audit(AuditAction.DELETE, item, {"valid_from": [str(item.valid_from), None]})
    item.delete()


def _one_at_a_time() -> None:
    """Uma publicação por vez na escola: duas ao mesmo tempo não veriam o conflito uma da outra."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext('scheduling:' || current_schema()))")


@transaction.atomic
def publish(timetable_id: uuid.UUID) -> Timetable:
    """Publica a partir da data do rascunho e encerra a versão anterior na véspera."""
    _one_at_a_time()
    item = _draft(timetable_id)
    _check_start(_open_period(item.academic_period_id), item.valid_from)
    valid = {s.id for s in get_owner(item.owner_id).sections}
    if not item.entries.filter(section_id__in=valid).exists():
        raise DomainError("O quadro está vazio. Inclua ao menos uma aula.", code="timetable_empty")
    if conflicts := len(find_conflicts(item)):
        text = "1 conflito" if conflicts == 1 else f"{conflicts} conflitos"
        raise ConflictError(f"Há {text} de professor ou de sala. Resolva para publicar.", code="timetable_conflict")
    for old in Timetable.objects.select_for_update().filter(owned_by(item.owner_id), status=Status.PUBLISHED):
        if old.valid_from >= item.valid_from:
            old.status = Status.REPLACED
            _audit(AuditAction.UPDATE, old, {"status": [Status.PUBLISHED, Status.REPLACED]})
        elif old.valid_until is None or old.valid_until >= item.valid_from:
            last = item.valid_from - timedelta(days=1)
            _audit(AuditAction.UPDATE, old, {"valid_until": [str(old.valid_until or ""), str(last)]})
            old.valid_until = last
        else:
            continue
        old.save()
    item.status, item.published_at = Status.PUBLISHED, timezone.now()
    item.save()
    _audit(
        AuditAction.UPDATE, item,
        {"status": [Status.DRAFT, Status.PUBLISHED], "valid_from": [None, str(item.valid_from)],
         "lessons": [None, item.entries.count()]},
    )  # fmt: skip
    return item
