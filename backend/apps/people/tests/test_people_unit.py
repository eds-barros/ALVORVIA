"""Regras puras do cadastro de pessoas e a rotina de maioridade (RN-CAD-002/003)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

import pytest
from django_tenants.utils import schema_context

from apps.core.models import OutboxEvent
from apps.institution import services as institution
from apps.people import services
from apps.people.address_lookup import FakeLookup, lookup_address
from apps.people.selectors import mask_document


@pytest.mark.parametrize(
    ("birth", "reference", "expected"),
    [
        (date(2008, 6, 15), date(2026, 6, 14), True),
        (date(2008, 6, 15), date(2026, 6, 15), False),
        (None, date(2026, 1, 1), True),
    ],
)
def test_is_minor(birth: date | None, reference: date, expected: bool) -> None:
    assert services.is_minor(birth, reference) is expected


def test_mask_document() -> None:
    assert mask_document("52998224725") == "*********25"
    assert mask_document(None) is None
    assert mask_document("") == ""


def test_lookup_rejects_malformed_cep() -> None:
    assert lookup_address("123") is None
    assert lookup_address(FakeLookup.known.postal_code) == FakeLookup.known


@pytest.mark.postgres
def test_majority_routine_publishes_event(tenants: list[Any]) -> None:
    today = date(2026, 6, 15)
    with schema_context(tenants[0].schema_name):
        unit = institution.create_unit(
            institution.UnitInput(code="M1", name="M1", kind="school", offers_basic=True), actor_id=uuid.uuid4()
        )
        turning = services.create_person(services.PersonInput(full_name="Faz 18", birth_date=date(2008, 6, 15)))
        younger = services.create_person(services.PersonInput(full_name="Faz 17", birth_date=date(2009, 6, 15)))
        for person in (turning, younger):
            services.create_student(person.id, services.StudentInput(unit_id=unit.id))
        assert services.publish_majority_reached(today) == 1
        event = OutboxEvent.objects.get(event_type="StudentReachedMajority")
        assert event.payload == {"unit_id": str(unit.id)}
