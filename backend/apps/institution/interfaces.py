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


def unit_offers(unit_id: uuid.UUID, education_level: str | None = None) -> bool:
    """A unidade existe e oferta o nível de ensino (``basic``, ``higher`` ou qualquer um, se ``None``)?"""
    qs = Unit.objects.filter(id=unit_id)
    if education_level == EducationLevel.BASIC:
        qs = qs.filter(offers_basic=True)
    elif education_level == EducationLevel.HIGHER:
        qs = qs.filter(offers_higher=True)
    else:
        qs = qs.filter(offers_basic=True) | qs.filter(offers_higher=True)
    return qs.exists()


__all__ = [
    "EducationLevel", "next_registration_number", "resolve_parameter", "unit_exists", "unit_names", "unit_offers",
]  # fmt: skip
