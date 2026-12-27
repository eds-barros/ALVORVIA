"""Configuração do app audit."""

from django.apps import AppConfig


class AuditConfig(AppConfig):
    """Trilha de auditoria (schema do tenant)."""

    name = "apps.audit"
    label = "audit"
    verbose_name = "Auditoria"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.audit.partitions import default_partition_rows
        from apps.core.health_report import register_probe

        register_probe("audit_default_rows", default_partition_rows)
