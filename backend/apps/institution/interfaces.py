"""Contrato público do módulo institution para os demais módulos."""

from __future__ import annotations

import uuid
from typing import Any

from apps.institution.models import EducationLevel, Unit
from apps.institution.selectors import resolve_parameter
from apps.institution.services import next_registration_number


def unit_exists(unit_id: uuid.UUID) -> bool:
    """A unidade existe (ativa ou não) no tenant corrente?"""
    return Unit.objects.filter(id=unit_id).exists()


def unit_names(unit_ids: Any) -> dict[uuid.UUID, str]:
    """Nomes das unidades informadas (para exibição em outros módulos)."""
    return dict(Unit.all_objects.filter(id__in=list(unit_ids)).values_list("id", "name"))


__all__ = ["EducationLevel", "next_registration_number", "resolve_parameter", "unit_exists", "unit_names"]
