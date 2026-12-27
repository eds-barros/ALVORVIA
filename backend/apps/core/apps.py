"""Configuração do app core."""

from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class CoreConfig(AppConfig):
    """Registra system checks, logs estruturados e handlers de eventos de domínio."""

    name = "apps.core"
    label = "core"
    verbose_name = "Fundação"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core import checks  # noqa: F401  (registra core.E001/E002)
        from apps.core.health_report import outbox_failed, outbox_stuck, register_probe
        from apps.core.logging import configure_structlog

        configure_structlog()
        register_probe("outbox_failed", outbox_failed)
        register_probe("outbox_stuck", outbox_stuck)
        # Cada módulo registra seus handlers em ``apps/<modulo>/events/handlers.py`` (ADR-0005).
        autodiscover_modules("events.handlers")
