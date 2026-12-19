"""Registro de auditoria (síncrono, na transação da operação, ADR-0010)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from typing import Any

from django.db import models
from django.utils import timezone

from apps.audit.models import AuditEntry
from apps.core.context import get_context
from apps.core.data_classification import MASKED_CLASSES, DataClass

MASK = "***"


def compute_changes(
    model: type[models.Model], before: Mapping[str, Any] | None, after: Mapping[str, Any] | None
) -> dict[str, dict[str, Any]]:
    """Diferença campo a campo, mascarando campos restritos e sensíveis.

    Para campos mascarados registra-se apenas que mudaram (``{"from": "***", "to": "***"}``).
    """
    declared: dict[str, DataClass] = getattr(model, "PERSONAL_DATA", {}) or {}
    before = before or {}
    after = after or {}
    changes: dict[str, dict[str, Any]] = {}
    for field in sorted(set(before) | set(after)):
        old, new = before.get(field), after.get(field)
        if old == new:
            continue
        if declared.get(field) in MASKED_CLASSES:
            changes[field] = {"from": MASK if old is not None else None, "to": MASK if new is not None else None}
        else:
            changes[field] = {"from": _jsonable(old), "to": _jsonable(new)}
    return changes


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, str | int | float | bool):
        return value
    return str(value)


def record(
    action: str,
    *,
    entity_type: str = "",
    entity_id: uuid.UUID | None = None,
    unit_id: uuid.UUID | None = None,
    changes: dict[str, Any] | None = None,
    fields_viewed: Iterable[str] | None = None,
    reason: str = "",
    outcome: str = AuditEntry.Outcome.SUCCESS,
) -> AuditEntry:
    """Grava uma entrada de auditoria com o ator e a origem do contexto corrente."""
    ctx = get_context()
    return AuditEntry.objects.create(
        occurred_at=timezone.now(),
        actor_id=ctx.actor_id,
        actor_type=ctx.actor_type if ctx.actor_type in AuditEntry.ActorType.values else AuditEntry.ActorType.SYSTEM,
        active_role=ctx.active_role,
        action=action,
        outcome=outcome,
        entity_type=entity_type,
        entity_id=entity_id,
        unit_id=unit_id,
        changes=changes,
        fields_viewed=list(fields_viewed) if fields_viewed is not None else None,
        reason=reason,
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        request_id=ctx.request_id,
        correlation_id=ctx.correlation_id,
    )
