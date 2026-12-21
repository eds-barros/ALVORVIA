"""Tarefas da importação: gravação assíncrona do lote e expurgo periódico (ADR-0031)."""

from __future__ import annotations

import uuid

import structlog
from celery import shared_task
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context
from tenant_schemas_celery.task import TenantTask

from apps.imports import services

logger = structlog.get_logger(__name__)


@shared_task(base=TenantTask, name="apps.imports.tasks.run_import")
def run_import(job_id: str) -> int:
    """Grava as linhas prontas do lote no schema do tenant de origem."""
    try:
        job = services.run_import(uuid.UUID(job_id))
    except Exception:
        logger.exception("import_job_failed", job_id=job_id)
        services.mark_failed(uuid.UUID(job_id))
        raise
    return job.imported_rows


@shared_task(name="apps.imports.tasks.purge_expired_all_tenants")
def purge_expired_all_tenants() -> int:
    """Expurga o conteúdo das linhas dos lotes vencidos em todos os tenants (RN-LGPD-001)."""
    total = 0
    schemas = list(
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )
    for schema in schemas:
        with schema_context(schema):
            total += services.purge_expired()
    return total
