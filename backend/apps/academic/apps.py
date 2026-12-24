"""Configuração do app academic."""

from django.apps import AppConfig


class AcademicConfig(AppConfig):
    """Diário de classe, frequência, avaliação e resultados (schema do tenant)."""

    name = "apps.academic"
    label = "academic"
    verbose_name = "Acadêmico"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.academic.results import AcademicOutcome
        from apps.core.ports import register_academic_outcome

        register_academic_outcome(AcademicOutcome())
