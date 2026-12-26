"""Configuração do app access."""

from __future__ import annotations

from typing import Any

from django.apps import AppConfig
from django.db import connection
from django.db.models.signals import post_migrate


def _sync_after_migrate(sender: AppConfig, **kwargs: Any) -> None:
    """Sincroniza catálogo e perfis padrão em cada schema de tenant migrado."""
    if getattr(connection, "schema_name", "public") == "public":
        return
    from apps.access.catalog import sync_catalog

    sync_catalog()


class AccessConfig(AppConfig):
    """Perfis, permissões e ABAC (schema do tenant)."""

    name = "apps.access"
    label = "access"
    verbose_name = "Acesso"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.access.port import AccessPort
        from apps.core.ports import register_tenant_access

        register_tenant_access(AccessPort())
        post_migrate.connect(_sync_after_migrate, sender=self, dispatch_uid="access.sync_catalog")

        from apps.access.personal_data import AccessData
        from apps.core.personal_data import register_personal_data

        register_personal_data(AccessData())
