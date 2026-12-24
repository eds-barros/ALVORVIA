"""Comunicação assíncrona com o provedor de assinatura (HU-MAT-003, ADR-0009)."""

from __future__ import annotations

import uuid

from celery import shared_task
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context
from tenant_schemas_celery.task import TenantTask

from apps.core.tasks import TenantAtomicTask
from apps.enrollment import contracts, pre_enrollments


@shared_task(base=TenantAtomicTask, name="apps.enrollment.tasks.process_contract")
def process_contract(contract_id: str) -> str:
    """Envia, consulta ou cancela um contrato no provedor. Falha do provedor fica no contrato."""
    return contracts.process(uuid.UUID(contract_id))


@shared_task(base=TenantTask, name="apps.enrollment.tasks.process_contracts")
def process_contracts() -> int:
    """Enfileira os contratos vencidos do tenant corrente, uma tarefa por contrato."""
    due = contracts.due_contracts()
    for contract_id in due:
        process_contract.delay(str(contract_id))
    return len(due)


@shared_task(name="apps.enrollment.tasks.process_contracts_all_tenants")
def process_contracts_all_tenants() -> int:
    """Varredura periódica: novas tentativas e avisos perdidos."""
    schemas = list(
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )
    for schema in schemas:
        with schema_context(schema):
            process_contracts.delay()
    return len(schemas)


@shared_task(name="apps.enrollment.tasks.purge_pre_enrollments_all_tenants")
def purge_pre_enrollments_all_tenants() -> int:
    """Apaga rascunhos abandonados e pré-matrículas já decididas depois do prazo (RN-LGPD-001)."""
    total = 0
    schemas = list(
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )
    for schema in schemas:
        with schema_context(schema):
            total += pre_enrollments.purge_expired()
    return total
