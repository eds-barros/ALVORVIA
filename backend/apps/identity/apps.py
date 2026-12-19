"""Configuração do app identity."""

from django.apps import AppConfig


class IdentityConfig(AppConfig):
    """Identidade global (schema public)."""

    name = "apps.identity"
    label = "identity"
    verbose_name = "Identidade"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.identity import schema, signals  # noqa: F401 (receivers e extensão OpenAPI)
