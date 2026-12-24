"""Contrato público do módulo platform para os demais módulos."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from apps.platform.models import Domain, Tenant
from apps.platform.selectors import active_support_grant, effective_module_codes
from apps.platform.services.catalog import grant_support_access, revoke_support_access

TenantStatus = Tenant.Status


@dataclass(frozen=True, slots=True)
class TenantInfo:
    """Dados não sensíveis de um tenant."""

    id: uuid.UUID
    slug: str
    display_name: str
    schema_name: str
    status: str


def _info(tenant: Tenant) -> TenantInfo:
    return TenantInfo(tenant.id, tenant.slug, tenant.display_name, tenant.schema_name, tenant.status)


def tenant_info(tenant: Tenant) -> TenantInfo:
    """Converte o tenant da requisição (``request.tenant``) para o DTO público."""
    return _info(tenant)


def get_tenant(tenant_id: uuid.UUID) -> TenantInfo | None:
    """Tenant pelo identificador."""
    tenant = Tenant.objects.filter(id=tenant_id).first()
    return _info(tenant) if tenant else None


def tenant_legal(tenant_id: uuid.UUID) -> tuple[str, str]:
    """Razão social e CNPJ da instituição, para documentos emitidos."""
    row = Tenant.objects.filter(id=tenant_id).values_list("legal_name", "cnpj").first()
    return row or ("", "")


def tenants_by_ids(ids: list[uuid.UUID]) -> list[TenantInfo]:
    """Tenants pelos identificadores, ordenados pelo nome de exibição."""
    return [_info(t) for t in Tenant.objects.filter(id__in=ids).order_by("display_name")]


def primary_domains(ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    """Domínio principal de cada tenant ativo informado (links entre instituições)."""
    rows = Domain.objects.filter(tenant_id__in=ids, is_primary=True, tenant__status=Tenant.Status.ACTIVE).values_list(
        "tenant_id", "domain"
    )
    return dict(rows)


def is_module_enabled(tenant: Tenant, module_code: str) -> bool:
    """Indica se o módulo está habilitado para o tenant (RF-PLT-004)."""
    return module_code in effective_module_codes(tenant)


def schema_has_module(schema_name: str, module_code: str) -> bool:
    """O módulo está habilitado para o tenant do schema? (tarefas e eventos, sem ``request.tenant``)"""
    tenant = Tenant.objects.filter(schema_name=schema_name).first()
    return tenant is not None and is_module_enabled(tenant, module_code)


def enabled_modules(tenant: Tenant) -> frozenset[str]:
    """Códigos dos módulos efetivos do tenant."""
    return effective_module_codes(tenant)


def has_support_grant(tenant_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    """Indica se há autorização de suporte vigente (RF-PLT-008)."""
    return active_support_grant(tenant_id, user_id) is not None


@dataclass(frozen=True, slots=True)
class SupportGrantInfo:
    """Autorização de acesso do suporte."""

    id: uuid.UUID
    support_user_id: uuid.UUID
    granted_by: uuid.UUID
    ticket_reference: str
    starts_at: datetime
    expires_at: datetime
    revoked_at: datetime | None


def list_support_grants(tenant_id: uuid.UUID) -> list[SupportGrantInfo]:
    """Autorizações do tenant, mais recentes primeiro."""
    from apps.platform.models import SupportAccessGrant

    return [
        SupportGrantInfo(
            g.id, g.support_user_id, g.granted_by_id, g.ticket_reference, g.starts_at, g.expires_at, g.revoked_at
        )
        for g in SupportAccessGrant.objects.filter(tenant_id=tenant_id).order_by("-created_at")[:200]
    ]


def create_support_grant(
    *,
    tenant_id: uuid.UUID,
    support_user_id: uuid.UUID,
    granted_by: uuid.UUID,
    ticket_reference: str,
    expires_at: datetime,
) -> SupportGrantInfo:
    """Cria a autorização (chamado pelo Administrador do tenant via ``access``)."""
    g = grant_support_access(
        tenant_id=tenant_id,
        support_user_id=support_user_id,
        granted_by=granted_by,
        ticket_reference=ticket_reference,
        expires_at=expires_at,
    )
    return SupportGrantInfo(
        g.id, g.support_user_id, g.granted_by_id, g.ticket_reference, g.starts_at, g.expires_at, g.revoked_at
    )


def revoke_support_grant(grant_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    """Revoga a autorização."""
    revoke_support_access(grant_id, tenant_id)


def __getattr__(name: str) -> Any:
    # Importação tardia: a classe DRF depende de identity, que depende desta interface (ciclo).
    if name == "PlatformPermission":
        from apps.platform.api.permissions import PlatformPermission

        return PlatformPermission
    raise AttributeError(name)


# ``PlatformPermission`` também é exportada, de forma tardia (``__getattr__``).
__all__ = [
    "SupportGrantInfo",
    "TenantInfo",
    "TenantStatus",
    "create_support_grant",
    "enabled_modules",
    "get_tenant",
    "has_support_grant",
    "is_module_enabled",
    "list_support_grants",
    "primary_domains",
    "revoke_support_grant",
    "schema_has_module",
    "tenant_info",
    "tenant_legal",
    "tenants_by_ids",
]
