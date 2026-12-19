"""Rotinas do cadastro de pessoas."""

from __future__ import annotations

from celery import shared_task
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.core.tasks import TenantAtomicTask
from apps.people.services import publish_majority_reached


@shared_task(base=TenantAtomicTask, name="apps.people.tasks.majority_review")
def majority_review() -> int:
    """RN-CAD-003: alunos que completam 18 anos hoje no tenant corrente."""
    return publish_majority_reached()


@shared_task(name="apps.people.tasks.majority_review_all_tenants")
def majority_review_all_tenants() -> int:
    """Enfileira a rotina de maioridade em todos os tenants (beat diário)."""
    schemas = (
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )
    count = 0
    for schema in schemas:
        with schema_context(schema):
            majority_review.delay()
        count += 1
    return count
