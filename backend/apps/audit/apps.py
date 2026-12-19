"""Configuração do app audit."""

from django.apps import AppConfig


class AuditConfig(AppConfig):
    """Trilha de auditoria (schema do tenant)."""

    name = "apps.audit"
    label = "audit"
    verbose_name = "Auditoria"
    default_auto_field = "django.db.models.BigAutoField"
