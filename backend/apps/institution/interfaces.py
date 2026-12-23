"""Contrato público do módulo institution para os demais módulos."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any

from apps.institution.models import AcademicPeriod, EducationLevel, Unit
from apps.institution.selectors import resolve_parameter
from apps.institution.services import next_registration_number


def unit_exists(unit_id: uuid.UUID) -> bool:
    """A unidade existe (ativa ou não) no tenant corrente?"""
    return Unit.objects.filter(id=unit_id).exists()


@dataclass(frozen=True, slots=True)
class PeriodInfo:
    id: uuid.UUID
    unit_id: uuid.UUID
    education_level: str
    name: str
    status: str
    start_date: date
    end_date: date


def period_info(period_id: uuid.UUID) -> PeriodInfo | None:
    """Dados do período letivo para validação em outros módulos."""
    p = AcademicPeriod.objects.filter(id=period_id).first()
    if p is None:
        return None
    return PeriodInfo(p.id, p.unit_id, p.education_level, p.name, p.status, p.start_date, p.end_date)


def unit_periods(unit_id: uuid.UUID) -> list[PeriodInfo]:
    """Períodos letivos não encerrados da unidade, do mais recente ao mais antigo."""
    rows = AcademicPeriod.objects.filter(unit_id=unit_id).exclude(status=AcademicPeriod.Status.CLOSED)
    return [
        PeriodInfo(p.id, p.unit_id, p.education_level, p.name, p.status, p.start_date, p.end_date)
        for p in rows.order_by("-start_date")
    ]


def period_names(period_ids: Any) -> dict[uuid.UUID, str]:
    """Nomes dos períodos (para exibição em outros módulos)."""
    return dict(AcademicPeriod.objects.filter(id__in=list(period_ids)).values_list("id", "name"))


def unit_names(unit_ids: Any) -> dict[uuid.UUID, str]:
    """Nomes das unidades informadas (para exibição em outros módulos)."""
    return dict(Unit.all_objects.filter(id__in=list(unit_ids)).values_list("id", "name"))


def unit_cnpj(unit_id: uuid.UUID) -> str:
    """CNPJ próprio da unidade (vazio se usa o da instituição)."""
    return Unit.all_objects.filter(id=unit_id).values_list("cnpj", flat=True).first() or ""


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


def active_units() -> list[tuple[uuid.UUID, str]]:
    """Unidades ativas (id, nome) em ordem alfabética, para seleção em outros módulos."""
    return list(Unit.objects.filter(is_active=True).order_by("name").values_list("id", "name"))


def unit_ids_by_code() -> dict[str, uuid.UUID]:
    """Unidades ativas por código (maiúsculo), para planilhas de importação."""
    return {code.upper(): uid for uid, code in Unit.objects.filter(is_active=True).values_list("id", "code")}


__all__ = [
    "EducationLevel",
    "PeriodInfo",
    "active_units",
    "next_registration_number",
    "period_info",
    "period_names",
    "resolve_parameter",
    "unit_cnpj",
    "unit_exists",
    "unit_ids_by_code",
    "unit_names",
    "unit_offers",
    "unit_periods",
]
