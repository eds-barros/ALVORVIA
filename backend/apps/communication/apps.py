"""Configuração do app communication."""

from django.apps import AppConfig


class CommunicationConfig(AppConfig):
    """Comunicados, notificações por e-mail, modelos de mensagem e preferências (schema do tenant)."""

    name = "apps.communication"
    label = "communication"
    verbose_name = "Comunicação"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.communication import handlers  # noqa: F401 (registra os handlers de eventos)
