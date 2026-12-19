"""Rotas de ``/api/v1/platform/audit/`` (trilha do schema public, Console)."""

from django.urls import path

from apps.audit.api import views

app_name = "platform-audit"

urlpatterns = [
    path("entries/", views.PlatformAuditListView.as_view(), name="entries"),
    path("entries/export/", views.PlatformAuditExportView.as_view(), name="entries-export"),
]
