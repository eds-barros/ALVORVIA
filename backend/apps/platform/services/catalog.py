"""Planos, módulos por tenant, acesso do suporte e faturas (RF-PLT-003, 004, 008 e 010)."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.platform.models import Module, Plan, SubscriptionInvoice, SupportAccessGrant, Tenant, TenantModule


@transaction.atomic
def set_plan_modules(plan: Plan, module_codes: list[str]) -> Plan:
    """Define os módulos inclusos no plano, validando dependências (``Module.depends_on``)."""
    modules = list(Module.objects.filter(code__in=module_codes).prefetch_related("depends_on"))
    found = {m.code for m in modules}
    missing = sorted(set(module_codes) - found)
    if missing:
        raise DomainError("Módulos inexistentes.", code="module_not_found", errors={"modules": missing})
    core = set(Module.objects.filter(is_core=True).values_list("code", flat=True))
    for module in modules:
        unmet = {d.code for d in module.depends_on.all()} - found - core
        if unmet:
            raise DomainError(
                f"O módulo '{module.code}' depende de: {', '.join(sorted(unmet))}.",
                code="module_dependency_missing",
            )
    plan.modules.set(modules)
    record(AuditAction.UPDATE, entity_type="platform.Plan", entity_id=plan.id, changes={"modules": sorted(found)})
    return plan


@transaction.atomic
def set_tenant_module(tenant: Tenant, module_code: str, *, enabled: bool, reason: str) -> TenantModule:
    """Habilita ou bloqueia um módulo para o tenant (RF-PLT-004). Dados são preservados (RN-PLT-003)."""
    module = Module.objects.filter(code=module_code).first()
    if module is None:
        raise NotFoundError("Módulo não encontrado.", code="module_not_found")
    if module.is_core and not enabled:
        raise DomainError("Módulos do núcleo não podem ser desabilitados.", code="core_module_required")
    override, _ = TenantModule.objects.update_or_create(
        tenant=tenant, module=module, defaults={"enabled": enabled, "reason": reason}
    )
    record(
        AuditAction.UPDATE,
        entity_type="platform.TenantModule",
        entity_id=override.id,
        changes={"module": module_code, "enabled": enabled},
        reason=reason,
    )
    return override


@transaction.atomic
def clear_tenant_module(tenant: Tenant, module_code: str) -> None:
    """Remove a exceção: o módulo volta a seguir o plano."""
    deleted, _ = TenantModule.objects.filter(tenant=tenant, module_id=module_code).delete()
    if deleted:
        record(AuditAction.DELETE, entity_type="platform.TenantModule", changes={"module": module_code})


# ------------------------------------------------------------------ acesso do suporte (RF-PLT-008)


@transaction.atomic
def grant_support_access(
    *,
    tenant_id: uuid.UUID,
    support_user_id: uuid.UUID,
    granted_by: uuid.UUID,
    ticket_reference: str,
    expires_at: datetime,
) -> SupportAccessGrant:
    """Registra a autorização do Administrador do tenant para o suporte (duração máxima A VALIDAR)."""
    now = timezone.now()
    max_hours = settings.SUPPORT_GRANT_MAX_HOURS
    if expires_at <= now:
        raise DomainError("A expiração deve ser futura.", code="invalid_expiration")
    if expires_at - now > timedelta(hours=max_hours):
        raise DomainError(f"A autorização pode durar no máximo {max_hours} horas.", code="grant_too_long")
    grant = SupportAccessGrant.objects.create(
        tenant_id=tenant_id,
        support_user_id=support_user_id,
        granted_by_id=granted_by,
        ticket_reference=ticket_reference,
        starts_at=now,
        expires_at=expires_at,
    )
    return grant


@transaction.atomic
def revoke_support_access(grant_id: uuid.UUID, tenant_id: uuid.UUID) -> SupportAccessGrant:
    """Revoga a autorização; o acesso cessa na próxima requisição do suporte."""
    grant = SupportAccessGrant.objects.select_for_update().filter(id=grant_id, tenant_id=tenant_id).first()
    if grant is None:
        raise NotFoundError("Autorização não encontrada.")
    if grant.revoked_at is None:
        grant.revoked_at = timezone.now()
        grant.save(update_fields=["revoked_at", "updated_at"])
    return grant


# ------------------------------------------------------------------ faturas (RF-PLT-010, registro manual)


@transaction.atomic
def create_invoice(
    tenant: Tenant, *, reference_month: date, amount: Decimal, active_students: int, due_date: date, notes: str = ""
) -> SubscriptionInvoice:
    """Registra manualmente a fatura do mês de referência."""
    month = reference_month.replace(day=1)
    if SubscriptionInvoice.objects.filter(tenant=tenant, reference_month=month).exists():
        raise ConflictError("Já existe fatura para este mês.", code="invoice_month_conflict")
    if amount < 0:
        raise DomainError("Valor inválido.", code="invalid_amount")
    invoice = SubscriptionInvoice.objects.create(
        tenant=tenant,
        reference_month=month,
        amount=amount,
        active_students_snapshot=active_students,
        due_date=due_date,
        notes=notes,
    )
    record(AuditAction.CREATE, entity_type="platform.SubscriptionInvoice", entity_id=invoice.id)
    return invoice


@transaction.atomic
def set_invoice_status(invoice_id: uuid.UUID, new_status: str) -> SubscriptionInvoice:
    """Baixa (``paid``) ou cancela (``cancelled``) uma fatura em aberto."""
    invoice = SubscriptionInvoice.objects.select_for_update().filter(id=invoice_id).first()
    if invoice is None:
        raise NotFoundError("Fatura não encontrada.")
    if invoice.status != SubscriptionInvoice.Status.OPEN or new_status not in (
        SubscriptionInvoice.Status.PAID,
        SubscriptionInvoice.Status.CANCELLED,
    ):
        raise DomainError("Somente faturas em aberto podem ser baixadas ou canceladas.", code="invalid_invoice_status")
    old = invoice.status
    invoice.status = new_status
    invoice.paid_at = timezone.now() if new_status == SubscriptionInvoice.Status.PAID else None
    invoice.save(update_fields=["status", "paid_at", "updated_at"])
    record(
        AuditAction.UPDATE,
        entity_type="platform.SubscriptionInvoice",
        entity_id=invoice.id,
        changes={"status": {"from": old, "to": new_status}},
    )
    return invoice
