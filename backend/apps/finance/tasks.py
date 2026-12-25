"""Tarefas do gateway de pagamento (ADR-0009, ADR-0041)."""

from __future__ import annotations

import uuid

from celery import shared_task
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context
from tenant_schemas_celery.task import TenantTask

from apps.core.tasks import TenantAtomicTask
from apps.finance import charges, dunning, settlement


@shared_task(base=TenantAtomicTask, name="apps.finance.tasks.process_charge")
def process_charge(charge_id: str) -> str:
    """Emite, consulta ou cancela uma cobrança no gateway."""
    return settlement.process(uuid.UUID(charge_id))


@shared_task(base=TenantTask, name="apps.finance.tasks.process_charges")
def process_charges() -> int:
    """Enfileira as cobranças vencidas do tenant corrente, uma tarefa por cobrança."""
    due = charges.due_charges()
    for charge_id in due:
        process_charge.delay(str(charge_id))
    return len(due)


@shared_task(base=TenantTask, name="apps.finance.tasks.issue_charges")
def issue_charges() -> int:
    """Emite as cobranças das parcelas que estão para vencer."""
    return charges.issue_upcoming()


@shared_task(base=TenantTask, name="apps.finance.tasks.send_reminders")
def send_reminders() -> int:
    """Envia os lembretes da régua que caem hoje, dentro do horário da unidade."""
    return dunning.send_due()


def _schemas() -> list[str]:
    return list(
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )


@shared_task(name="apps.finance.tasks.process_charges_all_tenants")
def process_charges_all_tenants() -> int:
    """Varredura periódica: novas tentativas, cancelamentos e avisos perdidos."""
    schemas = _schemas()
    for schema in schemas:
        with schema_context(schema):
            process_charges.delay()
    return len(schemas)


@shared_task(name="apps.finance.tasks.issue_charges_all_tenants")
def issue_charges_all_tenants() -> int:
    schemas = _schemas()
    for schema in schemas:
        with schema_context(schema):
            issue_charges.delay()
    return len(schemas)


@shared_task(name="apps.finance.tasks.send_reminders_all_tenants")
def send_reminders_all_tenants() -> int:
    schemas = _schemas()
    for schema in schemas:
        with schema_context(schema):
            send_reminders.delay()
    return len(schemas)
