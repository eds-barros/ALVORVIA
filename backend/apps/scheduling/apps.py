"""Configuração do app scheduling."""

from django.apps import AppConfig


class SchedulingConfig(AppConfig):
    """Quadro de horários das turmas (schema do tenant)."""

    name = "apps.scheduling"
    label = "scheduling"
    verbose_name = "Quadro de horários"
    default_auto_field = "django.db.models.BigAutoField"
