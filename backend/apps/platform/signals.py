"""Invalidação do cache de resolução de tenant e de módulos efetivos."""

from __future__ import annotations

from typing import Any

from django.core.cache import caches
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.platform.models import Domain, PlanModule, Tenant, TenantModule
from apps.platform.selectors import host_cache_key, modules_cache_key, slug_cache_key


def _forget_tenant(tenant: Tenant) -> None:
    keys = [slug_cache_key(tenant.slug), modules_cache_key(tenant.id)]
    keys += [host_cache_key(d) for d in Domain.objects.filter(tenant=tenant).values_list("domain", flat=True)]
    # Após o commit, para que nenhuma leitura concorrente recoloque o valor antigo no cache;
    # e também imediatamente, para a própria transação.
    caches["global"].delete_many(keys)
    transaction.on_commit(lambda: caches["global"].delete_many(keys))


@receiver([post_save, post_delete], sender=Tenant)
def tenant_changed(sender: type[Tenant], instance: Tenant, **kwargs: Any) -> None:
    _forget_tenant(instance)


@receiver([post_save, post_delete], sender=Domain)
def domain_changed(sender: type[Domain], instance: Domain, **kwargs: Any) -> None:
    key = host_cache_key(str(instance.domain))
    caches["global"].delete(key)
    transaction.on_commit(lambda: caches["global"].delete(key))


@receiver([post_save, post_delete], sender=TenantModule)
def tenant_module_changed(sender: type[TenantModule], instance: TenantModule, **kwargs: Any) -> None:
    key = modules_cache_key(instance.tenant_id)
    caches["global"].delete(key)
    transaction.on_commit(lambda: caches["global"].delete(key))


@receiver([post_save, post_delete], sender=PlanModule)
def plan_module_changed(sender: type[PlanModule], instance: PlanModule, **kwargs: Any) -> None:
    keys = [modules_cache_key(t) for t in Tenant.objects.filter(plan_id=instance.plan_id).values_list("id", flat=True)]
    caches["global"].delete_many(keys)
    transaction.on_commit(lambda: caches["global"].delete_many(keys))
