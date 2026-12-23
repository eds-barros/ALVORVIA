"""Rotas de ``/api/v1/webhooks/`` (avisos dos provedores de assinatura)."""

from django.urls import path

from apps.enrollment.api.views import SignatureWebhookView

urlpatterns = [path("<slug:provider>/<str:token>/", SignatureWebhookView.as_view(), name="signature-webhook")]
