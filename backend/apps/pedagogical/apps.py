"""Configuração do app pedagogical."""

from django.apps import AppConfig


class PedagogicalConfig(AppConfig):
    """Ocorrências disciplinares e ciência da família (schema do tenant)."""

    name = "apps.pedagogical"
    label = "pedagogical"
    verbose_name = "Pedagógico"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core.personal_data import register_personal_data
        from apps.pedagogical.personal_data import PedagogicalData

        register_personal_data(PedagogicalData())
