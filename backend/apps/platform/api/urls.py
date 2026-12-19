"""Rotas de ``/api/v1/platform/`` (somente no Console, schema public)."""

from django.urls import include, path

from apps.platform.api import views

app_name = "platform"

urlpatterns = [
    path("me/", views.PlatformMeView.as_view(), name="me"),
    path("tenants/", views.TenantListView.as_view(), name="tenants"),
    path("tenants/<uuid:tenant_id>/", views.TenantDetailView.as_view(), name="tenant-detail"),
    path("tenants/<uuid:tenant_id>/status/", views.TenantStatusView.as_view(), name="tenant-status"),
    path(
        "tenants/<uuid:tenant_id>/retry-provisioning/", views.TenantRetryProvisioningView.as_view(), name="tenant-retry"
    ),
    path("tenants/<uuid:tenant_id>/modules/", views.TenantModulesView.as_view(), name="tenant-modules"),
    path(
        "tenants/<uuid:tenant_id>/modules/<slug:module_code>/",
        views.TenantModuleDetailView.as_view(),
        name="tenant-module",
    ),
    path("tenants/<uuid:tenant_id>/invoices/", views.InvoiceListView.as_view(), name="invoices"),
    path(
        "tenants/<uuid:tenant_id>/invoices/<uuid:invoice_id>/status/",
        views.InvoiceStatusView.as_view(),
        name="invoice-status",
    ),
    path("modules/", views.ModuleListView.as_view(), name="modules"),
    path("plans/", views.PlanListView.as_view(), name="plans"),
    path("plans/<uuid:plan_id>/", views.PlanDetailView.as_view(), name="plan-detail"),
    path("plans/<uuid:plan_id>/modules/", views.PlanModulesView.as_view(), name="plan-modules"),
    path("audit/", include("apps.audit.api.urls_platform")),
]
