"""Rotas do Financeiro (``/api/v1/finance/``)."""

from django.urls import path

from apps.finance.api import views

urlpatterns = [
    path("options/", views.PlanOptionsView.as_view(), name="finance-options"),
    path("plans/", views.PlanListView.as_view(), name="finance-plans"),
    path("plans/preview/", views.PlanPreviewView.as_view(), name="finance-plan-preview"),
    path("plans/<uuid:plan_id>/", views.PlanView.as_view(), name="finance-plan"),
    path("installments/", views.InstallmentListView.as_view(), name="finance-installments"),
    path(
        "installments/<uuid:installment_id>/due-date/",
        views.InstallmentDueDateView.as_view(),
        name="finance-installment-due-date",
    ),
    path(
        "installments/<uuid:installment_id>/cancel/",
        views.InstallmentCancelView.as_view(),
        name="finance-installment-cancel",
    ),
    path("pending/", views.PendingListView.as_view(), name="finance-pending"),
    path("generate/", views.GenerateView.as_view(), name="finance-generate"),
    path("enrollments/<uuid:enrollment_id>/", views.EnrollmentFinanceView.as_view(), name="finance-enrollment"),
]
