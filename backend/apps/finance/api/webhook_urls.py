"""Rotas de ``/api/v1/webhooks/payments/`` (avisos do gateway de pagamento)."""

from django.urls import path

from apps.finance.api.charge_views import PaymentWebhookView

urlpatterns = [path("<slug:provider>/<str:token>/", PaymentWebhookView.as_view(), name="payment-webhook")]
