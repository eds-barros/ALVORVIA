"""Cadastro, provisionamento e ciclo de vida dos tenants (RF-PLT-001, RF-PLT-002, RN-PLT-004)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from functools import partial
from typing import Any, cast

import structlog
from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.audit.interfaces import AuditAction, AuditOutcome, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.core.ports import tenant_access
from apps.core.validators import is_valid_cnpj, normalize_cnpj
from apps.identity.interfaces import invite_user
from apps.platform.models import Domain, Plan, Tenant

logger = structlog.get_logger(__name__)

# Transições permitidas (RN-PLT-004). ``failed`` volta a ``provisioning`` pelo reprocessamento.
TRANSITIONS: dict[str, frozenset[str]] = {
    Tenant.Status.PROVISIONING: frozenset({Tenant.Status.ONBOARDING, Tenant.Status.FAILED}),
    Tenant.Status.FAILED: frozenset({Tenant.Status.PROVISIONING}),
    Tenant.Status.ONBOARDING: frozenset({Tenant.Status.ACTIVE, Tenant.Status.CANCELLED}),
    Tenant.Status.ACTIVE: frozenset({Tenant.Status.SUSPENDED, Tenant.Status.CANCELLED}),
    Tenant.Status.SUSPENDED: frozenset({Tenant.Status.ACTIVE, Tenant.Status.CANCELLED}),
    Tenant.Status.CANCELLED: frozenset(),
}


@dataclass(frozen=True, slots=True)
class NewTenant:
    """Dados para cadastrar um tenant."""

    slug: str
    display_name: str
    legal_name: str
    cnpj: str
    plan_code: str
    contact_email: str
    admin_email: str
    admin_name: str


def schema_name_for(slug: str) -> str:
    """Schema derivado do slug (imutável, RN-PLT-005)."""
    return f"t_{slug}"


def primary_domain_for(slug: str) -> str:
    """Subdomínio padrão do tenant."""
    return f"{slug}.{settings.ALVORVIA_BASE_DOMAIN}"


@transaction.atomic
def create_tenant(data: NewTenant, *, enqueue: bool = True) -> Tenant:
    """Cadastra o tenant em ``provisioning`` e agenda o provisionamento após o commit.

    ``enqueue=False`` é usado pelo comando ``provision_tenant``, que provisiona de forma síncrona.

    Erros: 409 ``tenant_domain_conflict`` (slug, schema ou domínio em uso), 409
    ``tenant_cnpj_conflict``, 422 ``invalid_cnpj`` e 422 ``plan_not_found``.
    """
    cnpj = normalize_cnpj(data.cnpj)
    if not is_valid_cnpj(cnpj):
        raise DomainError("CNPJ inválido.", code="invalid_cnpj", errors={"cnpj": ["CNPJ inválido."]})
    plan = Plan.objects.filter(code=data.plan_code, is_active=True).first()
    if plan is None:
        raise DomainError("Plano inexistente ou inativo.", code="plan_not_found")
    domain = primary_domain_for(data.slug)
    schema = schema_name_for(data.slug)
    if (
        Tenant.objects.filter(slug=data.slug).exists()
        or Tenant.objects.filter(schema_name=schema).exists()
        or Domain.objects.filter(domain=domain).exists()
    ):
        raise ConflictError("Identificador ou domínio já em uso.", code="tenant_domain_conflict")
    if Tenant.objects.filter(cnpj=cnpj).exists():
        raise ConflictError("Já existe um tenant com este CNPJ.", code="tenant_cnpj_conflict")

    tenant = Tenant.objects.create(
        schema_name=schema,
        slug=data.slug,
        display_name=data.display_name,
        legal_name=data.legal_name,
        cnpj=cnpj,
        plan=plan,
        contact_email=data.contact_email.lower(),
        status=Tenant.Status.PROVISIONING,
    )
    Domain.objects.create(domain=domain, tenant=tenant, is_primary=True)
    record(AuditAction.CREATE, entity_type="platform.Tenant", entity_id=tenant.id)
    if enqueue:
        transaction.on_commit(partial(_enqueue_provisioning, tenant.id, data.admin_email, data.admin_name))
    return tenant


def _enqueue_provisioning(tenant_id: uuid.UUID, admin_email: str, admin_name: str) -> None:
    from apps.platform.tasks import provision_tenant_task  # evita ciclo tasks → services

    provision_tenant_task.delay(str(tenant_id), admin_email, admin_name)


@transaction.atomic
def retry_provisioning(tenant_id: uuid.UUID, admin_email: str, admin_name: str) -> Tenant:
    """Reagenda o provisionamento de um tenant em ``failed``."""
    tenant = Tenant.objects.filter(id=tenant_id).first()
    if tenant is None:
        raise NotFoundError("Tenant não encontrado.")
    if tenant.status != Tenant.Status.FAILED:
        raise DomainError("Somente tenants com falha podem ser reprocessados.", code="invalid_status_transition")
    transaction.on_commit(partial(_enqueue_provisioning, tenant.id, admin_email, admin_name))
    return tenant


def provision_tenant(tenant_id: uuid.UUID, admin_email: str, admin_name: str) -> Tenant:
    """Cria o schema, aplica as migrações, cria os perfis padrão e convida o Administrador.

    Executa fora de uma transação externa (as migrações abrem as suas). Em caso de falha, remove o
    schema parcialmente criado e marca o tenant como ``failed``; o reprocessamento é seguro.
    """
    with transaction.atomic():
        tenant = Tenant.objects.select_for_update().filter(id=tenant_id).first()
        if tenant is None:
            raise NotFoundError("Tenant não encontrado.")
        if tenant.status not in (Tenant.Status.PROVISIONING, Tenant.Status.FAILED):
            return tenant  # idempotente: já provisionado
        tenant.status = Tenant.Status.PROVISIONING
        tenant.save(update_fields=["status", "updated_at"])

    try:
        tenant.create_schema(check_if_exists=True, sync_schema=True, verbosity=0)
        with schema_context(tenant.schema_name), transaction.atomic():
            tenant_access().seed_tenant()
            admin_id = invite_user(tenant.id, admin_email, admin_name, invited_by=None)
            tenant_access().grant_admin_role(admin_id)
    except Exception:
        logger.exception("platform.provisioning_failed", tenant_id=str(tenant.id))
        _drop_schema(tenant.schema_name)
        with transaction.atomic():
            Tenant.objects.filter(id=tenant.id).update(status=Tenant.Status.FAILED, updated_at=timezone.now())
            record(
                AuditAction.UPDATE,
                entity_type="platform.Tenant",
                entity_id=tenant.id,
                changes={"status": {"from": "provisioning", "to": "failed"}},
                outcome=AuditOutcome.FAILURE,
            )
        raise

    with transaction.atomic():
        Tenant.objects.filter(id=tenant.id).update(status=Tenant.Status.ONBOARDING, updated_at=timezone.now())
        record(
            AuditAction.UPDATE,
            entity_type="platform.Tenant",
            entity_id=tenant.id,
            changes={"status": {"from": "provisioning", "to": "onboarding"}},
        )
    tenant.refresh_from_db()
    return tenant


def _drop_schema(schema_name: str) -> None:
    if not schema_name.startswith("t_"):  # proteção contra remoção do public
        return
    cast(Any, connection).set_schema_to_public()  # backend do django-tenants
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE')  # nome validado pelo slug


@transaction.atomic
def change_status(
    tenant_id: uuid.UUID, new_status: str, *, reason: str, data_retention_until: date | None = None
) -> Tenant:
    """Altera a situação do tenant respeitando ``TRANSITIONS`` (RN-PLT-004).

    O cancelamento exige ``data_retention_until`` (prazo contratual — A VALIDAR, RN-LGPD-005).
    """
    tenant = Tenant.objects.select_for_update().filter(id=tenant_id).first()
    if tenant is None:
        raise NotFoundError("Tenant não encontrado.")
    old = tenant.status
    if new_status not in TRANSITIONS.get(old, frozenset()):
        raise DomainError(f"Transição de '{old}' para '{new_status}' não permitida.", code="invalid_status_transition")
    if new_status == Tenant.Status.CANCELLED and data_retention_until is None:
        raise DomainError(
            "Informe o prazo de retenção dos dados.",
            code="retention_required",
            errors={"data_retention_until": ["Obrigatório no cancelamento."]},
        )
    now = timezone.now()
    tenant.status = new_status
    fields = ["status", "updated_at"]
    if new_status == Tenant.Status.ACTIVE and tenant.activated_at is None:
        tenant.activated_at = now
        fields.append("activated_at")
    if new_status == Tenant.Status.SUSPENDED:
        tenant.suspended_at = now
        fields.append("suspended_at")
    if new_status == Tenant.Status.CANCELLED:
        tenant.cancelled_at = now
        tenant.data_retention_until = data_retention_until
        fields += ["cancelled_at", "data_retention_until"]
    tenant.save(update_fields=fields)
    record(
        AuditAction.UPDATE,
        entity_type="platform.Tenant",
        entity_id=tenant.id,
        changes={"status": {"from": old, "to": new_status}},
        reason=reason,
    )
    return tenant
