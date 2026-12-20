"""Contrato público do módulo curriculum para os demais módulos."""

from __future__ import annotations

import uuid

from apps.curriculum.models import Curriculum, Program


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


__all__ = ["active_curricula", "program_offered_in"]
