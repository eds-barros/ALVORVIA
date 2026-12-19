"""Configuração do app documents."""

from django.apps import AppConfig


class DocumentsConfig(AppConfig):
    """Arquivos versionados no S3 (ADR-0012); a autorização é do módulo dono."""

    name = "apps.documents"
    label = "documents"
    verbose_name = "Documentos"
    default_auto_field = "django.db.models.BigAutoField"
