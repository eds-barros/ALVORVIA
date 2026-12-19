"""Tarefas de manutenção da auditoria."""

from __future__ import annotations

from celery import shared_task
from django.conf import settings
from django.db import connection
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.audit.partitions import ensure_partitions
from apps.core.tasks import TenantAtomicTask


@shared_task(base=TenantAtomicTask, name="apps.audit.tasks.ensure_audit_partitions")
def ensure_audit_partitions() -> list[str]:
    """Garante as partições futuras no schema do tenant corrente."""
    return ensure_partitions(connection, settings.AUDIT_PARTITION_MONTHS_AHEAD)


@shared_task(name="apps.audit.tasks.ensure_audit_partitions_all_tenants")
def ensure_audit_partitions_all_tenants() -> int:
    """Enfileira a manutenção de partições no public (trilha da plataforma) e em todos os tenants (beat)."""
    schemas = [get_public_schema_name()]
    schemas += list(
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )
    count = 0
    for schema in schemas:
        with schema_context(schema):
            ensure_audit_partitions.delay()
        count += 1
    return count
