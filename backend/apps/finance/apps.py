"""Configuração do app finance."""

from django.apps import AppConfig


class FinanceConfig(AppConfig):
    """Planos de pagamento, parcelas e cobrança (schema do tenant)."""

    name = "apps.finance"
    label = "finance"
    verbose_name = "Financeiro"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core.ports import register_financial_standing, register_payment_plans
        from apps.finance import handlers  # noqa: F401 (registra os handlers de eventos)
        from apps.finance.offers import PaymentPlans
        from apps.finance.payments import FinancialStanding

        register_financial_standing(FinancialStanding())
        register_payment_plans(PaymentPlans())

        from apps.core.personal_data import register_personal_data
        from apps.finance.personal_data import FinanceData

        register_personal_data(FinanceData())
