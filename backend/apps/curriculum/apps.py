"""Configuração do app curriculum."""

from django.apps import AppConfig


class CurriculumConfig(AppConfig):
    """Cursos, matrizes curriculares, disciplinas e salas (schema do tenant, ADR-0014)."""

    name = "apps.curriculum"
    label = "curriculum"
    verbose_name = "Estrutura acadêmica"
    default_auto_field = "django.db.models.BigAutoField"
