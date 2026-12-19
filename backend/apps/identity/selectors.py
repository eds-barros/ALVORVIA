"""Consultas de identidade com cache global."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.core.cache import caches

from apps.identity.models import TenantMembership


def membership_cache_key(user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    """Chave do cache de vínculo ativo (invalidada em ``apps.identity.signals``)."""
    return f"iam:membership:{tenant_id}:{user_id}"


def membership_is_active(user_id: uuid.UUID, tenant_id: uuid.UUID, *, use_cache: bool = True) -> bool:
    """Indica se o vínculo do usuário com o tenant está ativo (RN-IAM-007)."""
    key = membership_cache_key(user_id, tenant_id)
    if use_cache:
        cached = caches["global"].get(key)
        if cached is not None:
            return bool(cached)
    active = TenantMembership.objects.filter(
        user_id=user_id, tenant_id=tenant_id, status=TenantMembership.Status.ACTIVE
    ).exists()
    caches["global"].set(key, int(active), settings.IAM_MEMBERSHIP_CACHE_SECONDS)
    return active
