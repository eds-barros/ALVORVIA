"""Configuração do app supplies."""

from django.apps import AppConfig


class SuppliesConfig(AppConfig):
    """Almoxarifado (schema do tenant)."""

    name = "apps.supplies"
    label = "supplies"
    verbose_name = "Almoxarifado"
    default_auto_field = "django.db.models.BigAutoField"
