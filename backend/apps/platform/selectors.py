"""Consultas da plataforma com cache global (chaves sem prefixo de schema)."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.core.cache import caches
from django.core.cache.backends.base import BaseCache
from django.utils import timezone

from apps.platform.models import Domain, Module, SupportAccessGrant, Tenant, TenantModule

_MISSING = "__missing__"


def _cache() -> BaseCache:
    return caches["global"]


def host_cache_key(hostname: str) -> str:
    """Chave de cache da resolução por host."""
    return f"platform:tenant:host:{hostname}"


def slug_cache_key(slug: str) -> str:
    """Chave de cache da resolução por slug."""
    return f"platform:tenant:slug:{slug}"


def modules_cache_key(tenant_id: uuid.UUID) -> str:
    """Chave de cache dos módulos efetivos de um tenant."""
    return f"platform:tenant:modules:{tenant_id}"


def tenant_by_hostname(hostname: str) -> Tenant | None:
    """Tenant do domínio informado, com cache curto invalidado por sinais (``apps.platform.signals``)."""
    key = host_cache_key(hostname)
    cached = _cache().get(key)
    if cached == _MISSING:
        return None
    if cached is not None:
        return cached  # type: ignore[no-any-return]
    domain = Domain.objects.select_related("tenant", "tenant__plan").filter(domain=hostname).first()
    tenant = domain.tenant if domain else None
    _cache().set(key, tenant or _MISSING, settings.TENANT_RESOLUTION_CACHE_SECONDS)
    return tenant


def tenant_by_slug(slug: str) -> Tenant | None:
    """Tenant pelo slug, com cache curto invalidado por sinais."""
    key = slug_cache_key(slug)
    cached = _cache().get(key)
    if cached == _MISSING:
        return None
    if cached is not None:
        return cached  # type: ignore[no-any-return]
    tenant = Tenant.objects.select_related("plan").filter(slug=slug).first()
    _cache().set(key, tenant or _MISSING, settings.TENANT_RESOLUTION_CACHE_SECONDS)
    return tenant


def effective_module_codes(tenant: Tenant) -> frozenset[str]:
    """Módulos efetivos: núcleo ∪ plano ∪ habilitados no tenant − bloqueados no tenant (RF-PLT-004).

    Módulos do núcleo não podem ser bloqueados.
    """
    key = modules_cache_key(tenant.id)
    cached = _cache().get(key)
    if cached is not None:
        return cached  # type: ignore[no-any-return]
    core = set(Module.objects.filter(is_core=True).values_list("code", flat=True))
    codes = core | set(tenant.plan.modules.values_list("code", flat=True))
    for module_id, enabled in TenantModule.objects.filter(tenant=tenant).values_list("module_id", "enabled"):
        if enabled:
            codes.add(module_id)
        elif module_id not in core:
            codes.discard(module_id)
    result = frozenset(codes)
    _cache().set(key, result, settings.TENANT_RESOLUTION_CACHE_SECONDS)
    return result


def active_support_grant(tenant_id: uuid.UUID, user_id: uuid.UUID) -> SupportAccessGrant | None:
    """Autorização de suporte vigente para o usuário no tenant (RF-PLT-008)."""
    now = timezone.now()
    return (
        SupportAccessGrant.objects.filter(
            tenant_id=tenant_id,
            support_user_id=user_id,
            revoked_at__isnull=True,
            starts_at__lte=now,
            expires_at__gt=now,
        )
        .order_by("-expires_at")
        .first()
    )
