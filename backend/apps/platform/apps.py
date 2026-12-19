"""Configuração do app platform."""

from django.apps import AppConfig


class PlatformConfig(AppConfig):
    """Plataforma SaaS (schema public)."""

    name = "apps.platform"
    label = "platform"
    verbose_name = "Plataforma"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.platform import signals  # noqa: F401 (registra os receivers)
