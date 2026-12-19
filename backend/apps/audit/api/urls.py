"""Rotas de ``/api/v1/audit/`` (hosts dos tenants)."""

from django.urls import path

from apps.audit.api import views

app_name = "audit"

urlpatterns = [
    path("entries/", views.TenantAuditListView.as_view(), name="entries"),
    path("entries/export/", views.TenantAuditExportView.as_view(), name="entries-export"),
]
