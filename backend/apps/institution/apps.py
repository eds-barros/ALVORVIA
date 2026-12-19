"""Configuração do app institution."""

from django.apps import AppConfig


class InstitutionConfig(AppConfig):
    """Unidades, períodos letivos, calendário acadêmico e parâmetros (schema do tenant)."""

    name = "apps.institution"
    label = "institution"
    verbose_name = "Núcleo da instituição"
    default_auto_field = "django.db.models.BigAutoField"
