"""Configuração do app privacy."""

from django.apps import AppConfig


class PrivacyConfig(AppConfig):
    """Pedidos dos titulares e consentimentos (schema do tenant)."""

    name = "apps.privacy"
    label = "privacy"
    verbose_name = "Privacidade"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core.personal_data import register_personal_data
        from apps.privacy.personal_data import PrivacyData

        register_personal_data(PrivacyData())
