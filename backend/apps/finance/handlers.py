"""Efeitos da matrícula nas parcelas."""

from __future__ import annotations

from django.db import connection

from apps.core.events import on_event
from apps.core.models import OutboxEvent
from apps.finance import installments
from apps.platform.interfaces import schema_has_module


@on_event("EnrollmentConfirmed")
def generate_installments(event: OutboxEvent) -> None:
    """Gera as parcelas (RN-FIN-002). Sem plano ou sem o módulo, a matrícula fica na lista de pendentes."""
    if schema_has_module(connection.schema_name, "finance"):  # type: ignore[attr-defined]
        installments.generate(event.aggregate_id)


@on_event("EnrollmentCancelled")
def enrollment_cancelled(event: OutboxEvent) -> None:
    installments.sync(event.aggregate_id)


@on_event("EnrollmentLocked")
def enrollment_locked(event: OutboxEvent) -> None:
    installments.sync(event.aggregate_id)


@on_event("EnrollmentResumed")
def enrollment_resumed(event: OutboxEvent) -> None:
    installments.sync(event.aggregate_id)


@on_event("EnrollmentTransferred")
def enrollment_transferred(event: OutboxEvent) -> None:
    installments.sync(event.aggregate_id)
