"""Contrato público do módulo curriculum para os demais módulos."""

from __future__ import annotations

import uuid
from datetime import date

from apps.curriculum.class_services import _overlapping, teacher_sections
from apps.curriculum.models import ClassGroup, Curriculum, Program, Section, TeachingAssignment


def program_offered_in(program_id: uuid.UUID, unit_id: uuid.UUID) -> bool:
    """O curso está ativo e é ofertado na unidade?"""
    return Program.objects.filter(id=program_id, is_active=True, units__unit_id=unit_id).exists()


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


__all__ = [
    "active_curricula",
    "class_group_teacher_ids",
    "class_group_units",
    "open_class_groups",
    "program_offered_in",
    "section_exists",
    "teacher_section_ids",
]
