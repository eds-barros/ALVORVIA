"""Rotina diária do módulo privacy."""

from __future__ import annotations

from celery import shared_task
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context
from tenant_schemas_celery.task import TenantTask

from apps.privacy import services


@shared_task(base=TenantTask, name="apps.privacy.tasks.close_expired")
def close_expired() -> int:
    """Elimina os relatórios vencidos do tenant corrente."""
    return services.close_expired()


@shared_task(name="apps.privacy.tasks.close_expired_all_tenants")
def close_expired_all_tenants() -> int:
    schemas = list(
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )
    for schema in schemas:
        with schema_context(schema):
            close_expired.delay()
    return len(schemas)
