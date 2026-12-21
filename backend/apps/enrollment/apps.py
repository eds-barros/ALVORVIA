"""Configuração do app enrollment."""

from django.apps import AppConfig


class EnrollmentConfig(AppConfig):
    """Matrícula e rematrícula (schema do tenant)."""

    name = "apps.enrollment"
    label = "enrollment"
    verbose_name = "Matrícula"
    default_auto_field = "django.db.models.BigAutoField"
