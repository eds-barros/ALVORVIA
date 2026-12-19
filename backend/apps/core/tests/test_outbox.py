"""Outbox transacional e inbox idempotente (ADR-0005, R-A05)."""

from __future__ import annotations

import dataclasses
import uuid
from collections.abc import Iterator
from typing import Any, ClassVar

import pytest
from django.db import transaction
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.core.events import DomainEvent, on_event, publish
from apps.core.events.registry import clear_registry, handler_name
from apps.core.models import InboxRecord, OutboxEvent
from apps.core.tasks import run_event_handler

pytestmark = pytest.mark.postgres

CALLS: list[tuple[str, str]] = []


@dataclasses.dataclass(frozen=True, kw_only=True)
class ThingHappened(DomainEvent):
    event_type: ClassVar[str] = "ThingHappened"
    aggregate_type: ClassVar[str] = "test.Thing"
    reference: str


@pytest.fixture(autouse=True)
def _handlers() -> Iterator[None]:
    clear_registry()
    CALLS.clear()

    @on_event("ThingHappened")
    def remember(event: OutboxEvent) -> None:
        CALLS.append((event.payload["reference"], str(event.id)))

    yield
    clear_registry()


def test_event_is_dispatched_after_commit_and_handled_once(tenants: list[Any]) -> None:
    alpha, _ = tenants
    reference = uuid.uuid4().hex
    with schema_context(alpha.schema_name):
        with transaction.atomic():
            record = publish(ThingHappened(aggregate_id=uuid.uuid4(), reference=reference))
            assert CALLS == []  # nada é despachado antes do commit
        assert [(reference, str(record.id))] == CALLS
        record.refresh_from_db()
        assert record.status == OutboxEvent.Status.DISPATCHED

        handler = next(iter(InboxRecord.objects.filter(event_id=record.id).values_list("handler", flat=True)))
        # Reentrega (ex.: broker reenviou a mensagem): não executa de novo.
        assert run_event_handler.delay(str(record.id), handler).get() is False
        assert len([c for c in CALLS if c[0] == reference]) == 1


def test_rolled_back_transaction_publishes_nothing(tenants: list[Any]) -> None:
    alpha, _ = tenants
    reference = uuid.uuid4().hex
    with schema_context(alpha.schema_name):
        with pytest.raises(RuntimeError, match="falha no service"):
            _publish_then_fail(reference)
        assert not OutboxEvent.objects.filter(payload__reference=reference).exists()
        assert CALLS == []


def test_failing_handler_marks_event_failed_and_keeps_inbox_clean(tenants: list[Any]) -> None:
    alpha, _ = tenants

    @on_event("ThingHappened")
    def explode(event: OutboxEvent) -> None:
        raise ValueError("handler quebrado")

    reference = uuid.uuid4().hex
    with schema_context(alpha.schema_name):
        with transaction.atomic():
            record = OutboxEvent.objects.create(
                event_type="ThingHappened",
                aggregate_type="test.Thing",
                aggregate_id=uuid.uuid4(),
                payload={"reference": reference},
                occurred_at=timezone.now(),
            )
        # retries=8 (= max_retries) simula a última tentativa; throw=False segue o caminho do worker,
        # que chama on_failure (com throw=True o Celery relança antes de on_failure).
        result = run_event_handler.apply(args=(str(record.id), handler_name(explode)), retries=8, throw=False)
        assert result.failed()
        assert isinstance(result.result, ValueError)
        record.refresh_from_db()
        assert record.status == OutboxEvent.Status.FAILED
        assert not InboxRecord.objects.filter(event_id=record.id, handler=handler_name(explode)).exists()


def _publish_then_fail(reference: str) -> None:
    with transaction.atomic():
        publish(ThingHappened(aggregate_id=uuid.uuid4(), reference=reference))
        raise RuntimeError("falha no service")
