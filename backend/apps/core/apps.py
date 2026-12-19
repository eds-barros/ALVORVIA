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
        from apps.core.logging import configure_structlog

        configure_structlog()
        # Cada módulo registra seus handlers em ``apps/<modulo>/events/handlers.py`` (ADR-0005).
        autodiscover_modules("events.handlers")
