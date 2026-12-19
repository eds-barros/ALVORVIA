"""Tarefas assíncronas da plataforma (schema public)."""

from __future__ import annotations

import uuid

from celery import shared_task

from apps.platform.services.tenants import provision_tenant


@shared_task(name="apps.platform.tasks.provision_tenant", acks_late=True)
def provision_tenant_task(tenant_id: str, admin_email: str, admin_name: str) -> str:
    """Provisiona o tenant (RF-PLT-002). Idempotente: tenant já provisionado é ignorado.

    Não herda ``TenantAtomicTask``: opera no ``public`` e as migrações abrem as próprias transações.
    """
    tenant = provision_tenant(uuid.UUID(tenant_id), admin_email, admin_name)
    return str(tenant.status)
