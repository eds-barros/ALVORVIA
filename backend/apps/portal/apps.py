"""Configuração do app portal."""

from django.apps import AppConfig


class PortalConfig(AppConfig):
    """Portal do aluno e do responsável (RF-POR-001, RF-POR-004). Sem models: compõe outros módulos."""

    name = "apps.portal"
    label = "portal"
    verbose_name = "Portal"
    default_auto_field = "django.db.models.BigAutoField"
