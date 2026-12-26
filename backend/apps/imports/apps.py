"""Configuração do app imports."""

from django.apps import AppConfig


class ImportsConfig(AppConfig):
    """Importação de cadastros legados com área de staging (schema do tenant)."""

    name = "apps.imports"
    label = "imports"
    verbose_name = "Importação"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core.personal_data import register_personal_data
        from apps.imports.personal_data import ImportsData

        register_personal_data(ImportsData())
