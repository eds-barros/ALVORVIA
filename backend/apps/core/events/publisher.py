"""Publicação de eventos de domínio no outbox transacional."""

from __future__ import annotations

import dataclasses
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, ClassVar

from django.db import connection, transaction
from django.utils import timezone

from apps.core.context import get_context
from apps.core.models import OutboxEvent


@dataclasses.dataclass(frozen=True, kw_only=True)
class DomainEvent:
    """Base dos eventos de domínio. Subclasses definem ``event_type`` e ``aggregate_type``.

    O payload é formado pelos demais campos e **não pode** conter dados restritos ou sensíveis
    (somente identificadores e valores necessários ao consumidor).
    """

    event_type: ClassVar[str]
    aggregate_type: ClassVar[str]
    version: ClassVar[int] = 1

    aggregate_id: uuid.UUID

    def payload(self) -> dict[str, Any]:
        """Campos do evento serializáveis em JSON, exceto ``aggregate_id``."""
        data = {f.name: getattr(self, f.name) for f in dataclasses.fields(self) if f.name != "aggregate_id"}
        return {key: _to_json(value) for key, value in data.items()}


def _to_json(value: Any) -> Any:
    if isinstance(value, uuid.UUID | Decimal):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, list | tuple):
        return [_to_json(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _to_json(v) for k, v in value.items()}
    return value


class OutsideTransactionError(RuntimeError):
    """``publish`` chamado fora de ``transaction.atomic``: o evento poderia divergir dos dados."""


def publish(event: DomainEvent) -> OutboxEvent:
    """Grava o evento no outbox na transação corrente e agenda o despacho após o commit."""
    if not connection.in_atomic_block:
        raise OutsideTransactionError("Eventos de domínio devem ser publicados dentro de transaction.atomic().")
    ctx = get_context()
    record = OutboxEvent.objects.create(
        event_type=event.event_type,
        version=event.version,
        aggregate_type=event.aggregate_type,
        aggregate_id=event.aggregate_id,
        payload=event.payload(),
        actor_id=ctx.actor_id,
        correlation_id=ctx.correlation_id or ctx.request_id,
        occurred_at=timezone.now(),
    )
    # Latência baixa: despacha logo após o commit. A varredura periódica cobre falhas do broker.
    from apps.core.tasks import dispatch_outbox

    transaction.on_commit(lambda: dispatch_outbox.delay())
    return record
