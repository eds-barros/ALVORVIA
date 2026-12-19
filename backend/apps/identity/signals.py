"""Invalidação do cache de vínculos (RN-IAM-007: efeito imediato)."""

from __future__ import annotations

from typing import Any

from django.core.cache import caches
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.identity.models import TenantMembership
from apps.identity.selectors import membership_cache_key


@receiver([post_save, post_delete], sender=TenantMembership)
def membership_changed(sender: type[TenantMembership], instance: TenantMembership, **kwargs: Any) -> None:
    key = membership_cache_key(instance.user_id, instance.tenant_id)
    caches["global"].delete(key)
    transaction.on_commit(lambda: caches["global"].delete(key))
