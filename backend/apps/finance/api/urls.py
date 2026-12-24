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
    path("installments/<uuid:installment_id>/quote/", views.PaymentQuoteView.as_view(), name="finance-quote"),
    path("installments/<uuid:installment_id>/payment/", views.PaymentCreateView.as_view(), name="finance-payment"),
    path("installments/<uuid:installment_id>/reversal/", views.PaymentReversalView.as_view(), name="finance-reversal"),
    path("discount-types/", views.DiscountTypeListView.as_view(), name="finance-discount-types"),
    path("discount-types/<uuid:type_id>/", views.DiscountTypeView.as_view(), name="finance-discount-type"),
    path("discounts/", views.DiscountListView.as_view(), name="finance-discounts"),
    path("discounts/<uuid:grant_id>/decision/", views.DiscountDecisionView.as_view(), name="finance-decision"),
    path("discounts/<uuid:grant_id>/revoke/", views.DiscountRevokeView.as_view(), name="finance-revoke"),
    path(
        "enrollments/<uuid:enrollment_id>/discounts/",
        views.EnrollmentDiscountView.as_view(),
        name="finance-enrollment-discounts",
    ),
    path("pending/", views.PendingListView.as_view(), name="finance-pending"),
    path("generate/", views.GenerateView.as_view(), name="finance-generate"),
    path("enrollments/<uuid:enrollment_id>/", views.EnrollmentFinanceView.as_view(), name="finance-enrollment"),
]
