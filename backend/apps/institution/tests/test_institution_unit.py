"""Regras puras do núcleo: dias letivos (RN-NUC-002), parâmetros tipados e precedência (HU-NUC-004)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from apps.core.exceptions import DomainError, NotFoundError
from apps.institution.parameters import REGISTRY, get_definition
from apps.institution.selectors import DEFAULT, INSTITUTION, UNIT, _resolve, school_dates


def _period(start: date, end: date, weekdays: tuple[int, ...] = (1, 2, 3, 4, 5)) -> SimpleNamespace:
    return SimpleNamespace(start_date=start, end_date=end, school_weekdays=list(weekdays))


def _event(start: date, end: date, *, suspends: bool = False, counts: bool = False) -> SimpleNamespace:
    return SimpleNamespace(start_date=start, end_date=end, suspends_classes=suspends, counts_as_school_day=counts)


def test_school_dates_weekdays_minus_suspensions_plus_extra_days() -> None:
    # Fevereiro/2027: 01/02 é segunda-feira; 20 dias úteis no mês.
    period = _period(date(2027, 2, 1), date(2027, 2, 28))
    assert len(school_dates(period, [])) == 20  # type: ignore[arg-type]
    events = [
        _event(date(2027, 2, 8), date(2027, 2, 10), suspends=True),  # recesso seg–qua
        _event(date(2027, 2, 13), date(2027, 2, 13), counts=True),  # sábado letivo
        _event(date(2027, 3, 6), date(2027, 3, 6), counts=True),  # fora do período: ignorado
    ]
    days = school_dates(period, events)  # type: ignore[arg-type]
    assert len(days) == 20 - 3 + 1
    assert date(2027, 2, 13) in days and date(2027, 2, 8) not in days


def test_suspension_prevails_over_extra_school_day() -> None:
    period = _period(date(2027, 2, 1), date(2027, 2, 28))
    sat = date(2027, 2, 13)
    events = [_event(sat, sat, counts=True), _event(sat, sat, suspends=True)]
    assert sat not in school_dates(period, events)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("code", "raw", "expected"),
    [
        ("academic.min_attendance_pct", "80.5", Decimal("80.5")),
        ("academic.min_attendance_pct", 75, Decimal("75")),
        ("calendar.basic_min_school_days", "190", 190),
        ("calendar.higher_min_school_days", None, None),
        ("registration.number_mask", " {year}-{seq:04d} ", "{year}-{seq:04d}"),
    ],
)
def test_parameter_clean_accepts_valid_values(code: str, raw: object, expected: object) -> None:
    assert get_definition(code).clean(raw) == expected


@pytest.mark.parametrize(
    ("code", "raw"),
    [
        ("academic.min_attendance_pct", 101),
        ("academic.min_attendance_pct", "abc"),
        ("academic.min_attendance_pct", True),
        ("academic.min_attendance_pct", "NaN"),
        ("calendar.basic_min_school_days", 0),
        ("calendar.basic_min_school_days", 1.5),
        ("calendar.basic_min_school_days", None),
        ("registration.number_mask", "{year}"),  # sem {seq}
        ("registration.number_mask", "{seq}{cpf}"),  # campo não permitido
        ("registration.number_mask", "{seq:zz}"),  # formato inválido
        ("registration.number_mask", 10),
    ],
)
def test_parameter_clean_rejects_invalid_values(code: str, raw: object) -> None:
    with pytest.raises(DomainError) as exc:
        get_definition(code).clean(raw)
    assert exc.value.code == "invalid_parameter_value"


def test_unknown_parameter() -> None:
    with pytest.raises(NotFoundError):
        get_definition("nao.existe")


def test_precedence_unit_then_institution_then_default() -> None:
    definition = get_definition("academic.min_attendance_pct")
    unit_id = uuid.uuid4()
    code = definition.code
    resolved = _resolve(definition, {code: "75"}, {code: "80"}, unit_id)
    assert (resolved.value, resolved.source) == (Decimal("80"), UNIT)
    resolved = _resolve(definition, {code: "75"}, {}, unit_id)
    assert (resolved.value, resolved.source) == (Decimal("75"), INSTITUTION)
    resolved = _resolve(definition, {}, {}, None)
    assert (resolved.value, resolved.source) == (Decimal("75"), DEFAULT)


def test_registry_defaults_are_valid() -> None:
    for definition in REGISTRY:
        assert definition.clean(definition.default) == definition.default
