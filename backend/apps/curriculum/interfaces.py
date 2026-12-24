"""Contrato público do módulo curriculum para os demais módulos."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any

from django.db.models import QuerySet

from apps.curriculum.class_services import _overlapping, teacher_sections
from apps.curriculum.models import ClassGroup, Curriculum, CurriculumLevel, Program, Section, TeachingAssignment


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


def class_groups_for(unit_id: uuid.UUID, academic_period_id: uuid.UUID) -> list[ClassGroupInfo]:
    """Turmas não encerradas da unidade no período, por nome."""
    qs = _class_groups().filter(unit_id=unit_id, academic_period_id=academic_period_id)
    return [_class_group_info(g) for g in qs.exclude(status=ClassGroup.Status.CLOSED).order_by("name")]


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


__all__ = [
    "ClassGroupInfo",
    "active_curricula",
    "class_group_info",
    "class_group_names",
    "class_group_section_ids",
    "class_group_teacher_ids",
    "class_group_units",
    "class_groups_for",
    "level_steps",
    "lock_class_group",
    "open_class_groups",
    "program_exists",
    "program_names",
    "program_offered_in",
    "section_exists",
    "teacher_section_ids",
]
