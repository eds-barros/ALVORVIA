"""Consultas do núcleo: parâmetros resolvidos e cômputo de dias letivos (RN-NUC-002, RN-NUC-003)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import Q

from apps.institution.models import AcademicPeriod, CalendarEvent, EducationLevel, ParameterValue
from apps.institution.parameters import REGISTRY, ParameterDef, get_definition

INSTITUTION = "institution"
UNIT = "unit"
DEFAULT = "default"


@dataclass(frozen=True, slots=True)
class ResolvedParameter:
    """Valor efetivo de um parâmetro e a origem (``unit``, ``institution`` ou ``default``)."""

    definition: ParameterDef
    value: Any
    source: str
    institution_value: Any
    has_institution_value: bool
    unit_value: Any
    has_unit_value: bool


def resolve_parameters(unit_id: uuid.UUID | None = None) -> list[ResolvedParameter]:
    """Todos os parâmetros do registro, resolvidos para a unidade (ou para a instituição)."""
    institution, unit = _stored_values(ParameterValue.objects.filter(_scope(unit_id)))
    return [_resolve(d, institution, unit, unit_id) for d in REGISTRY]


def resolve_parameter(code: str, unit_id: uuid.UUID | None = None) -> Any:
    """Valor efetivo de um parâmetro (precedência unidade → instituição → padrão; HU-NUC-004)."""
    definition = get_definition(code)
    institution, unit = _stored_values(ParameterValue.objects.filter(_scope(unit_id), code=code))
    return _resolve(definition, institution, unit, unit_id).value


def _scope(unit_id: uuid.UUID | None) -> Q:
    """Valores da instituição e, se informada, da unidade."""
    if unit_id is None:
        return Q(unit__isnull=True)
    return Q(unit__isnull=True) | Q(unit_id=unit_id)


def _stored_values(rows: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    institution: dict[str, Any] = {}
    unit: dict[str, Any] = {}
    for row in rows:
        (unit if row.unit_id else institution)[row.code] = row.value
    return institution, unit


def _resolve(
    definition: ParameterDef, institution: dict[str, Any], unit: dict[str, Any], unit_id: uuid.UUID | None
) -> ResolvedParameter:
    code = definition.code
    has_unit = unit_id is not None and definition.unit_scope and code in unit
    has_institution = code in institution
    if has_unit:
        value, source = definition.from_json(unit[code]), UNIT
    elif has_institution:
        value, source = definition.from_json(institution[code]), INSTITUTION
    else:
        value, source = definition.default, DEFAULT
    return ResolvedParameter(
        definition=definition,
        value=value,
        source=source,
        institution_value=definition.from_json(institution.get(code)),
        has_institution_value=has_institution,
        unit_value=definition.from_json(unit.get(code)) if has_unit else None,
        has_unit_value=has_unit,
    )


# ------------------------------------------------------------------ dias letivos (RF-NUC-005)


@dataclass(frozen=True, slots=True)
class SchoolDaysSummary:
    """Dias letivos e carga horária prevista de um período, com alerta de mínimo (RN-NUC-003)."""

    school_days: int
    daily_hours: Decimal
    expected_hours: Decimal
    min_school_days: int | None
    min_hours: int | None
    deficit_days: int
    deficit_hours: Decimal
    below_minimum: bool


def school_dates(period: AcademicPeriod, events: list[CalendarEvent] | None = None) -> set[date]:
    """Datas letivas do período (RN-NUC-002).

    Dia letivo = dia da semana letivo do período ou coberto por evento "dia letivo extra",
    exceto se coberto por evento que suspende aulas (feriado, recesso, dia não letivo). A
    suspensão prevalece sobre o dia letivo extra. Valem os eventos da unidade sem período e os do
    próprio período.
    """
    if events is None:
        events = list(period_events(period))
    suspended: set[date] = set()
    extra: set[date] = set()
    for event in events:
        if event.suspends_classes:
            suspended.update(_days(event.start_date, event.end_date))
        elif event.counts_as_school_day:
            extra.update(_days(event.start_date, event.end_date))
    weekdays = set(period.school_weekdays)
    result = {d for d in _days(period.start_date, period.end_date) if d.isoweekday() in weekdays}
    result |= {d for d in extra if period.start_date <= d <= period.end_date}
    return result - suspended


def period_events(period: AcademicPeriod) -> Any:
    """Eventos que afetam o período: da unidade (sem período) ou do próprio período, no intervalo."""
    return CalendarEvent.objects.filter(
        Q(academic_period__isnull=True) | Q(academic_period=period),
        unit_id=period.unit_id,
        start_date__lte=period.end_date,
        end_date__gte=period.start_date,
    )


def school_days_summary(period: AcademicPeriod) -> SchoolDaysSummary:
    """Total de dias letivos, carga prevista e déficit em relação aos mínimos parametrizados."""
    days = len(school_dates(period))
    if period.education_level == EducationLevel.BASIC:
        min_days = resolve_parameter("calendar.basic_min_school_days", period.unit_id)
        min_hours = resolve_parameter("calendar.basic_min_hours", period.unit_id)
        daily = resolve_parameter("calendar.basic_daily_hours", period.unit_id)
    else:
        min_days = resolve_parameter("calendar.higher_min_school_days", period.unit_id)
        min_hours = None
        daily = resolve_parameter("calendar.higher_daily_hours", period.unit_id)
    daily = Decimal(str(daily))
    expected = (daily * days).quantize(Decimal("0.01"))
    deficit_days = max(0, int(min_days) - days) if min_days is not None else 0
    deficit_hours = max(Decimal("0"), Decimal(int(min_hours)) - expected) if min_hours is not None else Decimal("0")
    return SchoolDaysSummary(
        school_days=days,
        daily_hours=daily,
        expected_hours=expected,
        min_school_days=min_days,
        min_hours=min_hours,
        deficit_days=deficit_days,
        deficit_hours=deficit_hours.quantize(Decimal("0.01")),
        below_minimum=deficit_days > 0 or deficit_hours > 0,
    )


def _days(start: date, end: date) -> list[date]:
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]
