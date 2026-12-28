"""Contrato público do módulo curriculum para os demais módulos."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import Q, QuerySet, TextField
from django.db.models.functions import Cast, Coalesce

from apps.curriculum.class_services import _overlapping, teacher_sections
from apps.curriculum.models import (
    ClassGroup,
    Curriculum,
    CurriculumLevel,
    Program,
    Room,
    Section,
    Shift,
    TeachingAssignment,
)
from apps.institution.interfaces import period_stages, unit_names, units_periods


def program_offered_in(program_id: uuid.UUID, unit_id: uuid.UUID) -> bool:
    """O curso está ativo e é ofertado na unidade?"""
    return Program.objects.filter(id=program_id, is_active=True, units__unit_id=unit_id).exists()


def program_exists(program_id: uuid.UUID) -> bool:
    return Program.objects.filter(id=program_id).exists()


def program_names(program_ids: Any) -> dict[uuid.UUID, str]:
    return dict(Program.objects.filter(id__in=list(program_ids)).values_list("id", "name"))


def active_curricula(program_id: uuid.UUID) -> list[uuid.UUID]:
    """Matrizes vigentes do curso, da mais recente para a mais antiga."""
    return list(
        Curriculum.objects.filter(program_id=program_id, status=Curriculum.Status.ACTIVE)
        .order_by("-version")
        .values_list("id", flat=True)
    )


@dataclass(frozen=True, slots=True)
class CurriculumOption:
    """Matriz não arquivada com as séries, para configurações por série."""

    id: uuid.UUID
    label: str
    levels: list[tuple[uuid.UUID, str]]


def curriculum_options() -> list[CurriculumOption]:
    rows = Curriculum.objects.filter(status=Curriculum.Status.ACTIVE).select_related("program")
    return [
        CurriculumOption(
            c.id, f"{c.program.name} · versão {c.version}", [(lv.id, lv.name) for lv in c.levels.order_by("sequence")]
        )
        for c in rows.prefetch_related("levels").order_by("program__name", "-version")
    ]


def teacher_section_ids(teacher_id: uuid.UUID, on: date) -> list[uuid.UUID]:
    """Turmas-disciplina em que o professor tem alocação vigente na data (RN-ACA-006)."""
    return list(teacher_sections(teacher_id, on).values_list("id", flat=True))


def section_exists(section_id: uuid.UUID) -> bool:
    """A turma-disciplina existe e não foi cancelada?"""
    return Section.objects.filter(id=section_id).exclude(status=Section.Status.CANCELLED).exists()


def class_group_units(class_group_ids: list[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
    """Unidade de cada turma informada (turmas inexistentes ficam de fora)."""
    return dict(ClassGroup.objects.filter(id__in=class_group_ids).values_list("id", "unit_id"))


def class_group_teacher_ids(class_group_ids: list[uuid.UUID], on: date) -> set[uuid.UUID]:
    """Professores com alocação vigente na data em turmas-disciplina das turmas (comunicados)."""
    current = _overlapping(
        TeachingAssignment.objects.filter(section__class_group_id__in=class_group_ids).exclude(
            section__status=Section.Status.CANCELLED
        ),
        on,
        on,
    )
    return set(current.values_list("teacher_id", flat=True))


def open_class_groups(unit_ids: list[uuid.UUID] | None) -> list[tuple[uuid.UUID, uuid.UUID, str]]:
    """Turmas não encerradas (id, unidade, nome), opcionalmente restritas às unidades."""
    qs = ClassGroup.objects.exclude(status=ClassGroup.Status.CLOSED)
    if unit_ids is not None:
        qs = qs.filter(unit_id__in=unit_ids)
    return list(qs.order_by("name").values_list("id", "unit_id", "name"))


@dataclass(frozen=True, slots=True)
class ClassGroupInfo:
    """Dados da turma usados na matrícula (RF-MAT-005)."""

    id: uuid.UUID
    name: str
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    level_id: uuid.UUID
    level_name: str
    level_sequence: int
    curriculum_id: uuid.UUID
    program_id: uuid.UUID
    program_name: str
    education_level: str
    shift: str
    shift_label: str
    capacity: int
    status: str
    #: Etapa da educação básica (``early_childhood``...); vazio no superior.
    stage: str


def _class_group_info(group: ClassGroup) -> ClassGroupInfo:
    level = group.level
    curriculum = level.curriculum
    return ClassGroupInfo(
        id=group.id,
        name=group.name,
        unit_id=group.unit_id,
        academic_period_id=group.academic_period_id,
        level_id=level.id,
        level_name=level.name,
        level_sequence=level.sequence,
        curriculum_id=curriculum.id,
        program_id=curriculum.program_id,
        program_name=curriculum.program.name,
        education_level=curriculum.program.education_level,
        shift=group.shift,
        shift_label=group.get_shift_display(),
        capacity=group.capacity,
        status=group.status,
        stage=curriculum.program.stage,
    )


def _class_groups() -> QuerySet[ClassGroup]:
    return ClassGroup.objects.select_related("level__curriculum__program")


def class_group_info(class_group_id: uuid.UUID) -> ClassGroupInfo | None:
    group = _class_groups().filter(id=class_group_id).first()
    return _class_group_info(group) if group else None


def lock_class_group(class_group_id: uuid.UUID) -> ClassGroupInfo | None:
    """Trava a linha da turma (``SELECT ... FOR UPDATE``) para contar vagas sem corrida (RN-MAT-001).

    Deve ser chamada dentro de ``transaction.atomic``.
    """
    group = ClassGroup.objects.select_for_update().filter(id=class_group_id).first()
    if group is None:
        return None
    return class_group_info(group.id)


def class_group_infos(class_group_ids: Any) -> dict[uuid.UUID, ClassGroupInfo]:
    return {g.id: _class_group_info(g) for g in _class_groups().filter(id__in=list(class_group_ids))}


def class_groups_for(unit_id: uuid.UUID, academic_period_id: uuid.UUID) -> list[ClassGroupInfo]:
    """Turmas não encerradas da unidade no período, por nome."""
    qs = _class_groups().filter(unit_id=unit_id, academic_period_id=academic_period_id)
    return [_class_group_info(g) for g in qs.exclude(status=ClassGroup.Status.CLOSED).order_by("name")]


def class_groups_query() -> QuerySet[ClassGroup]:
    """Turmas não encerradas, para a busca geral aplicar o escopo do usuário."""
    return ClassGroup.objects.exclude(status=ClassGroup.Status.CLOSED)


@dataclass(frozen=True, slots=True)
class NamedOption:
    id: uuid.UUID
    name: str


@dataclass(frozen=True, slots=True)
class ReportPeriod:
    """Período letivo com turmas e etapas, para os filtros dos relatórios."""

    id: uuid.UUID
    name: str
    unit_name: str
    class_groups: list[NamedOption]
    stages: list[NamedOption]


def report_periods(unit_ids: Any) -> list[ReportPeriod]:
    """Períodos com turma nas unidades, inclusive os encerrados; os que estão em andamento vêm primeiro."""
    units = list(unit_ids)
    groups: dict[uuid.UUID, list[NamedOption]] = {}
    rows = ClassGroup.objects.filter(unit_id__in=units).order_by("name")
    for group_id, name, period_id in rows.values_list("id", "name", "academic_period_id"):
        groups.setdefault(period_id, []).append(NamedOption(group_id, name))
    names = unit_names(units)
    return [
        ReportPeriod(
            p.id, p.name, names.get(p.unit_id, ""), groups[p.id],
            [NamedOption(s.id, s.name) for s in period_stages(p.id) if not s.is_final_assessment],
        )
        for p in sorted(units_periods(units), key=lambda x: x.status != "in_progress")
        if p.id in groups
    ]  # fmt: skip


def class_group_names(class_group_ids: Any) -> dict[uuid.UUID, str]:
    return dict(ClassGroup.objects.filter(id__in=class_group_ids).values_list("id", "name"))


def level_steps(level_ids: Any) -> dict[uuid.UUID, tuple[int, str]]:
    """Ordem e nome de cada série na matriz, para achar a série seguinte na rematrícula."""
    rows = CurriculumLevel.objects.filter(id__in=list(level_ids)).values_list("id", "sequence", "name")
    return {level_id: (sequence, name) for level_id, sequence, name in rows}


def class_group_section_ids(class_group_id: uuid.UUID) -> list[uuid.UUID]:
    """Turmas-disciplina não canceladas da turma (o aluno entra em todas na matrícula)."""
    return list(
        Section.objects.filter(class_group_id=class_group_id)
        .exclude(status=Section.Status.CANCELLED)
        .order_by("code")
        .values_list("id", flat=True)
    )


@dataclass(frozen=True, slots=True)
class SectionInfo:
    """Turma-disciplina como o diário precisa dela."""

    id: uuid.UUID
    code: str
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    class_group_id: uuid.UUID | None
    class_group_name: str
    subject_name: str
    shift_label: str
    workload_hours: Decimal
    counts_for_attendance: bool
    status: str
    curriculum_id: uuid.UUID
    level_id: uuid.UUID | None
    #: numeric, concept, descriptive ou none.
    assessment_type: str
    component_id: uuid.UUID


def _section_infos(qs: QuerySet[Section]) -> list[SectionInfo]:
    # Lê só as colunas usadas: uma escola grande tem mais de mil turmas-disciplina por período.
    rows = qs.exclude(status=Section.Status.CANCELLED).order_by("class_group__name", "component__subject__name", "code")
    shifts = dict(Shift.choices)
    return [
        SectionInfo(
            id=r[0], code=r[1], unit_id=r[2], academic_period_id=r[3], class_group_id=r[4], class_group_name=r[5] or "",
            subject_name=r[6], shift_label=str(shifts.get(r[7], r[7])), workload_hours=r[8], counts_for_attendance=r[9],
            status=r[10], curriculum_id=r[11], level_id=r[12], assessment_type=r[13], component_id=r[14],
        )
        for r in rows.values_list(
            "id", "code", "unit_id", "academic_period_id", "class_group_id", "class_group__name",
            "component__subject__name", "shift", "component__workload_hours", "component__counts_for_attendance",
            "status", "component__curriculum_id", "component__level_id", "component__assessment_type", "component_id",
        )
    ]  # fmt: skip


def section_infos(section_ids: Any) -> dict[uuid.UUID, SectionInfo]:
    """Turmas-disciplina não canceladas, por id."""
    return {s.id: s for s in _section_infos(Section.objects.filter(id__in=list(section_ids)))}


def sections_in(
    unit_ids: list[uuid.UUID] | None,
    academic_period_ids: list[uuid.UUID] | None = None,
    class_group_id: uuid.UUID | None = None,
) -> list[SectionInfo]:
    """Turmas-disciplina das unidades (``None`` = todas), por turma e disciplina."""
    qs = Section.objects.all()
    if unit_ids is not None:
        qs = qs.filter(unit_id__in=unit_ids)
    if academic_period_ids is not None:
        qs = qs.filter(academic_period_id__in=academic_period_ids)
    if class_group_id is not None:
        qs = qs.filter(class_group_id=class_group_id)
    return _section_infos(qs)


def sections_of_groups(class_group_ids: Iterable[uuid.UUID]) -> list[SectionInfo]:
    """Turmas-disciplina de várias turmas."""
    return _section_infos(Section.objects.filter(class_group_id__in=list(class_group_ids)))


@dataclass(frozen=True, slots=True)
class Allocation:
    """Intervalo em que o professor responde pela turma-disciplina (datas inclusivas)."""

    section_id: uuid.UUID
    teacher_id: uuid.UUID
    valid_from: date
    valid_until: date | None

    def covers(self, on: date) -> bool:
        return self.valid_from <= on and (self.valid_until is None or on <= self.valid_until)


def _allocations(qs: QuerySet[TeachingAssignment]) -> list[Allocation]:
    rows = qs.exclude(section__status=Section.Status.CANCELLED).order_by("valid_from")
    return [Allocation(a.section_id, a.teacher_id, a.valid_from, a.valid_until) for a in rows]


def teacher_allocations(teacher_id: uuid.UUID) -> list[Allocation]:
    """Todas as alocações do professor, inclusive as encerradas e as futuras."""
    return _allocations(TeachingAssignment.objects.filter(teacher_id=teacher_id))


def section_allocations(section_ids: Any) -> list[Allocation]:
    return _allocations(TeachingAssignment.objects.filter(section_id__in=list(section_ids)))


@dataclass(frozen=True, slots=True)
class RoomInfo:
    """Sala como o quadro de horários precisa dela."""

    id: uuid.UUID
    name: str
    unit_id: uuid.UUID
    is_active: bool


def _room_infos(qs: QuerySet[Room]) -> list[RoomInfo]:
    return [RoomInfo(*r) for r in qs.order_by("name").values_list("id", "name", "unit_id", "is_active")]


def room_infos(room_ids: Any) -> dict[uuid.UUID, RoomInfo]:
    """Salas não excluídas, por id."""
    return {r.id: r for r in _room_infos(Room.objects.filter(id__in=list(room_ids)))}


def unit_rooms(unit_ids: list[uuid.UUID] | None) -> list[RoomInfo]:
    """Salas ativas das unidades (``None`` = todas), por nome."""
    rooms = Room.objects.filter(is_active=True)
    return _room_infos(rooms if unit_ids is None else rooms.filter(unit_id__in=unit_ids))


def default_rooms(section_ids: Any) -> dict[uuid.UUID, uuid.UUID]:
    """Sala da oferta ou, na escola, a sala padrão da turma. Sem sala, a turma-disciplina fica de fora."""
    rows = Section.objects.filter(id__in=list(section_ids)).values_list("id", "room_id", "class_group__default_room_id")
    return {section_id: room or default for section_id, room, default in rows if room or default}


@dataclass(frozen=True, slots=True)
class Offering:
    """Turma ou, no superior, oferta sem turma: quem tem um quadro de horários."""

    id: uuid.UUID
    name: str
    is_class_group: bool
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    shift_label: str


def offerings(unit_ids: list[uuid.UUID] | None, academic_period_ids: list[uuid.UUID]) -> list[Offering]:
    """Turmas com disciplina e ofertas sem turma, nas unidades (``None`` = todas) e nos períodos."""
    shifts = dict(Shift.choices)
    active = Section.objects.filter(academic_period_id__in=academic_period_ids).exclude(status=Section.Status.CANCELLED)
    groups = ClassGroup.objects.filter(id__in=active.filter(class_group__isnull=False).values("class_group_id"))
    single = active.filter(class_group__isnull=True)
    if unit_ids is not None:
        groups, single = groups.filter(unit_id__in=unit_ids), single.filter(unit_id__in=unit_ids)
    fields = ("unit_id", "academic_period_id", "shift")
    return [
        Offering(r[0], r[1], True, r[2], r[3], str(shifts.get(r[4], r[4])))
        for r in groups.values_list("id", "name", *fields)
    ] + [
        Offering(r[0], f"{r[1]} ({r[2]})", False, r[3], r[4], str(shifts.get(r[5], r[5])))
        for r in single.values_list("id", "component__subject__name", "code", *fields)
    ]


def teacher_pairs(sections: QuerySet[Any]) -> list[tuple[str, str]]:
    """Pares (turma-disciplina, professor) de qualquer data, em texto, para varrer a escola inteira."""
    rows = TeachingAssignment.objects.filter(section_id__in=sections).annotate(
        s=Cast("section_id", TextField()), t=Cast("teacher_id", TextField())
    )
    return list(rows.values_list("s", "t").distinct())


def room_pairs(sections: QuerySet[Any]) -> list[tuple[str, str]]:
    """Pares (turma-disciplina, sala de uso normal), em texto."""
    rows = Section.objects.filter(id__in=sections).annotate(
        s=Cast("id", TextField()), r=Cast(Coalesce("room_id", "class_group__default_room_id"), TextField())
    )
    return list(rows.filter(r__isnull=False).values_list("s", "r"))


def sections_of_teachers(teacher_ids: Any) -> set[uuid.UUID]:
    """Turmas-disciplina dos professores, em qualquer data."""
    rows = TeachingAssignment.objects.filter(teacher_id__in=list(teacher_ids))
    return set(rows.values_list("section_id", flat=True))


def sections_in_rooms(room_ids: Any) -> set[uuid.UUID]:
    """Turmas-disciplina que usam normalmente as salas."""
    ids = list(room_ids)
    rows = Section.objects.filter(Q(room_id__in=ids) | Q(room__isnull=True, class_group__default_room_id__in=ids))
    return set(rows.values_list("id", flat=True))


def unit_teacher_ids(
    unit_ids: list[uuid.UUID] | None, academic_period_ids: list[uuid.UUID], on: date
) -> set[uuid.UUID]:
    """Professores com alocação em aberto ou futura nas unidades (``None`` = todas)."""
    rows = TeachingAssignment.objects.filter(section__academic_period_id__in=academic_period_ids).filter(
        Q(valid_until__isnull=True) | Q(valid_until__gte=on)
    )
    if unit_ids is not None:
        rows = rows.filter(section__unit_id__in=unit_ids)
    return set(rows.values_list("teacher_id", flat=True).distinct())


__all__ = [
    "Allocation",
    "ClassGroupInfo",
    "Offering",
    "RoomInfo",
    "SectionInfo",
    "active_curricula",
    "class_group_info",
    "class_group_infos",
    "class_group_names",
    "class_group_section_ids",
    "class_group_teacher_ids",
    "class_group_units",
    "class_groups_for",
    "default_rooms",
    "level_steps",
    "lock_class_group",
    "offerings",
    "open_class_groups",
    "program_exists",
    "program_names",
    "program_offered_in",
    "report_periods",
    "room_infos",
    "room_pairs",
    "section_allocations",
    "section_exists",
    "section_infos",
    "sections_in",
    "sections_in_rooms",
    "sections_of_teachers",
    "teacher_allocations",
    "teacher_pairs",
    "teacher_section_ids",
    "unit_rooms",
    "unit_teacher_ids",
]
