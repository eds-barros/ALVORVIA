"""Auditoria append-only e particionada (ADR-0010)."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from django.db import DatabaseError, connection, transaction
from django_tenants.utils import schema_context

from apps.audit.interfaces import AuditAction, record
from apps.audit.models import AuditEntry
from apps.audit.partitions import ensure_partitions
from apps.core.context import bound_context

pytestmark = pytest.mark.postgres


def test_record_uses_context_and_lands_in_monthly_partition(tenants: list[Any]) -> None:
    alpha, _ = tenants
    actor = uuid.uuid4()
    with schema_context(alpha.schema_name), transaction.atomic():
        with bound_context(actor_id=actor, actor_type="user", request_id="req-1"):
            entry = record(
                AuditAction.VIEW_SENSITIVE,
                entity_type="people.HealthRecord",
                entity_id=uuid.uuid4(),
                fields_viewed=["diagnosis"],
            )
        assert entry.actor_id == actor
        with connection.cursor() as cursor:
            cursor.execute("SELECT tableoid::regclass::text FROM audit_entry WHERE id = %s", [entry.id])
            partition = cursor.fetchone()[0]
        assert partition.startswith("audit_entry_y")  # não caiu na partição padrão


def test_audit_entries_cannot_be_updated_or_deleted(tenants: list[Any]) -> None:
    alpha, _ = tenants
    with schema_context(alpha.schema_name):
        with transaction.atomic():
            entry = record(AuditAction.EXPORT, entity_type="people.Student")
        for statement in ("UPDATE audit_entry SET reason = 'x' WHERE id = %s", "DELETE FROM audit_entry WHERE id = %s"):
            with pytest.raises(DatabaseError, match="somente inserção"):
                _execute_in_transaction(statement, entry.id)
        assert AuditEntry.objects.filter(id=entry.id).count() == 1


def test_ensure_partitions_is_idempotent(tenants: list[Any]) -> None:
    alpha, _ = tenants
    with schema_context(alpha.schema_name), transaction.atomic():
        ensure_partitions(connection, months_ahead=4)
        assert ensure_partitions(connection, months_ahead=4) == []


def _execute_in_transaction(statement: str, entry_id: uuid.UUID) -> None:
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(statement, [entry_id])
