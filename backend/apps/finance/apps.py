"""Configuração do app finance."""

from django.apps import AppConfig


class FinanceConfig(AppConfig):
    """Planos de pagamento, parcelas e cobrança (schema do tenant)."""

    name = "apps.finance"
    label = "finance"
    verbose_name = "Financeiro"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.finance import handlers  # noqa: F401
