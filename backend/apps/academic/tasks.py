"""Rotinas do módulo acadêmico."""

from __future__ import annotations

from celery import shared_task
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.academic import frequency
from apps.core.tasks import TenantAtomicTask


@shared_task(base=TenantAtomicTask, name="apps.academic.tasks.attendance_alerts")
def attendance_alerts() -> int:
    """Alertas de faltas do tenant corrente (RN-ACA-009)."""
    return frequency.raise_alerts()


@shared_task(name="apps.academic.tasks.attendance_alerts_all_tenants")
def attendance_alerts_all_tenants() -> int:
    """Enfileira a rotina em cada tenant: a falha de um não impede os demais."""
    schemas = list(
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )
    for schema in schemas:
        with schema_context(schema):
            attendance_alerts.delay()
    return len(schemas)
