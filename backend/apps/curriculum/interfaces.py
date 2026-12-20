"""Contrato público do módulo curriculum para os demais módulos."""

from __future__ import annotations

import uuid
from datetime import date

from apps.curriculum.class_services import teacher_sections
from apps.curriculum.models import Curriculum, Program, Section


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


__all__ = ["active_curricula", "program_offered_in", "section_exists", "teacher_section_ids"]
