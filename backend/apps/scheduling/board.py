"""Leitura do quadro: aulas em vigor e conflitos de professor e de sala (RN-ACA-011, ADR-0056)."""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, time
from itertools import combinations

from django.db.models import Q, QuerySet, TextField
from django.db.models.functions import Cast
from django.utils import timezone

from apps.curriculum.interfaces import (
    default_rooms,
    room_infos,
    room_pairs,
    section_allocations,
    sections_in_rooms,
    sections_of_teachers,
    teacher_pairs,
)
from apps.institution.interfaces import PeriodInfo, periods_by_id
from apps.scheduling.models import BellSlot, Timetable, TimetableEntry

TEACHER, ROOM = "teacher", "room"
Status = Timetable.Status


@dataclass(frozen=True, slots=True)
class Lesson:
    """Aula da semana, com a vigência do quadro a que pertence."""

    id: uuid.UUID
    timetable_id: uuid.UUID
    owner_id: uuid.UUID
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    section_id: uuid.UUID
    weekday: int
    start_time: time
    end_time: time
    room_id: uuid.UUID | None
    first_day: date
    last_day: date


@dataclass(frozen=True, slots=True)
class Conflict:
    kind: str
    #: Professor ou sala disputada.
    resource_id: uuid.UUID
    lesson: Lesson
    other: Lesson


def _lessons(timetables: Iterable[Timetable], entries: QuerySet[TimetableEntry]) -> list[Lesson]:
    """Aulas dos quadros, com a sala resolvida e o fim da vigência limitado ao período letivo."""
    found = {t.id: t for t in timetables}
    periods: dict[uuid.UUID, PeriodInfo] = periods_by_id({t.academic_period_id for t in found.values()})
    rows = list(
        entries.filter(timetable_id__in=list(found)).values_list(
            "id", "timetable_id", "section_id", "weekday", "slot__start_time", "slot__end_time", "room_id"
        )
    )
    default = default_rooms({r[2] for r in rows})
    existing = room_infos({r[6] for r in rows if r[6]})
    lessons = []
    for entry_id, timetable_id, section_id, weekday, start, end, room_id in rows:
        item = found[timetable_id]
        period = periods.get(item.academic_period_id)
        if period is None:  # pragma: no cover - período removido
            continue
        lessons.append(
            Lesson(
                id=entry_id, timetable_id=timetable_id, owner_id=item.owner_id, unit_id=item.unit_id,
                academic_period_id=item.academic_period_id, section_id=section_id, weekday=weekday,
                start_time=start, end_time=end,
                # Sala excluída do cadastro: vale a padrão.
                room_id=room_id if room_id in existing else default.get(section_id),
                first_day=item.valid_from, last_day=min(item.valid_until or period.end_date, period.end_date),
            )
        )  # fmt: skip
    return sorted(lessons, key=lambda x: (x.weekday, x.start_time))


def _published(since: date) -> QuerySet[Timetable]:
    return Timetable.objects.filter(Q(valid_until__isnull=True) | Q(valid_until__gte=since), status=Status.PUBLISHED)


def current_lessons(section_ids: Iterable[uuid.UUID], room_id: uuid.UUID | None = None) -> list[Lesson]:
    """Aulas das turmas-disciplina (ou da sala) no quadro em vigor ou, se ainda não começou, no próximo."""
    today = timezone.localdate()
    wanted = Q(section_id__in=list(section_ids))
    if room_id:
        wanted |= Q(room_id=room_id)
    entries = TimetableEntry.objects.filter(wanted)
    timetables = _published(today).filter(id__in=entries.values("timetable_id"))
    lessons = [x for x in _lessons(timetables, entries) if x.last_day >= today]
    first: dict[uuid.UUID, date] = {}
    for x in lessons:
        first[x.owner_id] = min(first.get(x.owner_id, x.first_day), x.first_day)
    return [x for x in lessons if x.first_day == first[x.owner_id]]


def room_lessons(room_id: uuid.UUID) -> list[Lesson]:
    return [x for x in current_lessons(sections_in_rooms([room_id]), room_id) if x.room_id == room_id]


def draft_lessons(timetable: Timetable) -> list[Lesson]:
    return _lessons([timetable], TimetableEntry.objects.all())


def _spans(lessons: Iterable[Lesson]) -> dict[tuple[str, uuid.UUID, int], list[Lesson]]:
    """Aulas de cada professor e sala por dia da semana; a do professor vale só enquanto ele está alocado."""
    items = list(lessons)
    allocations = defaultdict(list)
    for a in section_allocations({x.section_id for x in items}):
        allocations[a.section_id].append(a)
    busy: dict[tuple[str, uuid.UUID, int], list[Lesson]] = defaultdict(list)
    for x in items:
        if x.room_id:
            busy[(ROOM, x.room_id, x.weekday)].append(x)
        for a in allocations[x.section_id]:
            first, last = max(x.first_day, a.valid_from), min(x.last_day, a.valid_until or x.last_day)
            if first <= last:
                busy[(TEACHER, a.teacher_id, x.weekday)].append(replace(x, first_day=first, last_day=last))
    return busy


def _clash(kind: str, a: Lesson, b: Lesson) -> bool:
    if a.id == b.id or (a.owner_id == b.owner_id and a.timetable_id != b.timetable_id):
        return False  # a mesma aula, ou versões da mesma turma, que nunca valem juntas
    if kind == ROOM and a.timetable_id == b.timetable_id:
        return False  # turma dividida na mesma sala
    return (
        a.start_time < b.end_time and b.start_time < a.end_time
        and a.first_day <= b.last_day and b.first_day <= a.last_day
    )  # fmt: skip


def _rivals(lessons: list[Lesson]) -> Q:
    """Só as aulas que podem disputar professor ou sala com as informadas."""
    teachers = {a.teacher_id for a in section_allocations({x.section_id for x in lessons})}
    rooms = {x.room_id for x in lessons if x.room_id}
    return Q(section_id__in=sections_of_teachers(teachers) | sections_in_rooms(rooms)) | Q(room_id__in=rooms)


def find_conflicts(focus: Timetable) -> list[Conflict]:
    """Conflitos de um quadro, nele mesmo e com os publicados das outras turmas."""
    mine = draft_lessons(focus)
    others = _published(focus.valid_from).exclude(class_group_id=focus.class_group_id, section_id=focus.section_id)
    rivals = _lessons(others, TimetableEntry.objects.filter(_rivals(mine)))
    found = _conflicts(mine + [x for x in rivals if x.last_day >= focus.valid_from])
    return [
        c if c.lesson.timetable_id == focus.id else replace(c, lesson=c.other, other=c.lesson)
        for c in found
        if focus.id in (c.lesson.timetable_id, c.other.timetable_id)
    ]


def _conflicts(lessons: list[Lesson]) -> list[Conflict]:
    found = {}
    for (kind, resource_id, _), items in _spans(lessons).items():
        for a, b in combinations(items, 2):
            if _clash(kind, a, b):
                # O professor alocado em dois intervalos na mesma disciplina repete a aula: conta uma vez.
                found[(kind, resource_id, frozenset((a.id, b.id)))] = Conflict(kind, resource_id, a, b)
    return sorted(found.values(), key=lambda c: (c.lesson.weekday, c.lesson.start_time, c.kind))


def _suspects(timetables: QuerySet[Timetable]) -> set[str]:
    """Turmas-disciplina com professor ou sala em duas aulas na mesma hora, sem olhar as datas.

    A escola inteira tem milhares de aulas e quase nenhum conflito, porque a publicação os impede. Esta
    passada barata, em texto, separa as poucas aulas que merecem a conferência completa.
    """
    entries = TimetableEntry.objects.filter(timetable__in=timetables)
    sections = entries.values("section_id")
    using: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for section, teacher in teacher_pairs(sections):
        using[section].append((TEACHER, teacher))
    for section, room in room_pairs(sections):
        using[section].append((ROOM, room))
    rows = entries.annotate(
        s=Cast("section_id", TextField()), r=Cast("room_id", TextField()), sl=Cast("slot_id", TextField())
    ).values_list("s", "r", "sl", "weekday")
    busy: dict[tuple[str, str, int], list[tuple[str, str]]] = defaultdict(list)
    for section, room, slot, weekday in rows:
        for kind, resource in using[section]:
            busy[(kind, resource, weekday)].append((slot, section))
        if room:
            busy[(ROOM, room, weekday)].append((slot, section))
    times = {str(i): (a, b) for i, a, b in BellSlot.objects.values_list("id", "start_time", "end_time")}
    found: set[str] = set()
    for items in busy.values():
        ordered = sorted(items, key=lambda x: times[x[0]])
        latest = ordered[0]
        for item in ordered[1:]:
            if times[item[0]][0] < times[latest[0]][1]:
                found.update((item[1], latest[1]))
            if times[item[0]][1] > times[latest[0]][1]:
                latest = item
    return found


def conflicts_by_owner() -> Counter[uuid.UUID]:
    """Quantos conflitos cada turma tem nos quadros publicados."""
    today = timezone.localdate()
    timetables = _published(today)
    total: Counter[uuid.UUID] = Counter()
    if suspects := _suspects(timetables):
        lessons = _lessons(timetables, TimetableEntry.objects.filter(section_id__in=suspects))
        for c in _conflicts([x for x in lessons if x.last_day >= today]):
            total.update({c.lesson.owner_id, c.other.owner_id})
    return total
