"""Rotas do Financeiro (``/api/v1/finance/``)."""

from django.urls import path

from apps.finance.api import charge_views, dunning_views, payable_views, report_views, views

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
    path("installments/<uuid:installment_id>/charge/", charge_views.ChargeCreateView.as_view(), name="finance-charge"),
    path("charges/attention/", charge_views.ChargeAttentionView.as_view(), name="finance-charge-attention"),
    path(
        "charges/<uuid:charge_id>/resolution/",
        charge_views.ChargeResolutionView.as_view(),
        name="finance-charge-resolution",
    ),
    path(
        "charges/<uuid:charge_id>/simulate/", charge_views.ChargeSimulateView.as_view(), name="finance-charge-simulate"
    ),
    path("gateway/", charge_views.GatewayView.as_view(), name="finance-gateway"),
    path(
        "portal/students/<uuid:student_id>/installments/",
        charge_views.PortalInstallmentListView.as_view(),
        name="finance-portal-installments",
    ),
    path(
        "portal/installments/<uuid:installment_id>/",
        charge_views.PortalInstallmentView.as_view(),
        name="finance-portal-installment",
    ),
    path(
        "portal/installments/<uuid:installment_id>/charge/",
        charge_views.PortalChargeView.as_view(),
        name="finance-portal-charge",
    ),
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
    path("delinquency/", dunning_views.DelinquencyView.as_view(), name="finance-delinquency"),
    path("monthly/", dunning_views.MonthlyView.as_view(), name="finance-monthly"),
    path("delinquency/<uuid:payer_id>/reminder/", dunning_views.ReminderView.as_view(), name="finance-reminder"),
    path("reports/options/", report_views.ReportOptionsView.as_view(), name="finance-report-options"),
    path("reports/delinquency/", report_views.DelinquencyReportView.as_view(), name="finance-report-delinquency"),
    path("reports/installments/", report_views.InstallmentReportView.as_view(), name="finance-report-installments"),
    path("reports/payables/", payable_views.PayableReportView.as_view(), name="finance-report-payables"),
    path("payables/", payable_views.PayableListView.as_view(), name="finance-payables"),
    path("payables/options/", payable_views.PayableOptionsView.as_view(), name="finance-payable-options"),
    path("payables/<uuid:payable_id>/", payable_views.PayableView.as_view(), name="finance-payable"),
    path(
        "payables/<uuid:payable_id>/decision/",
        payable_views.PayableDecisionView.as_view(),
        name="finance-payable-decision",
    ),
    path(
        "payables/<uuid:payable_id>/cancel/", payable_views.PayableCancelView.as_view(), name="finance-payable-cancel"
    ),
    path("payables/<uuid:payable_id>/payment/", payable_views.PayablePayView.as_view(), name="finance-payable-payment"),
    path(
        "payables/<uuid:payable_id>/reversal/",
        payable_views.PayableReversalView.as_view(),
        name="finance-payable-reversal",
    ),
    path("suppliers/", payable_views.SupplierListView.as_view(), name="finance-suppliers"),
    path("suppliers/<uuid:supplier_id>/", payable_views.SupplierView.as_view(), name="finance-supplier"),
    path("expense-categories/", payable_views.CategoryListView.as_view(), name="finance-expense-categories"),
    path(
        "expense-categories/<uuid:category_id>/", payable_views.CategoryView.as_view(), name="finance-expense-category"
    ),
    path("cash-flow/", payable_views.CashFlowView.as_view(), name="finance-cash-flow"),
    path("dunning/", dunning_views.DunningView.as_view(), name="finance-dunning"),
    path("dunning/steps/", dunning_views.DunningStepListView.as_view(), name="finance-dunning-steps"),
    path("dunning/suggested/", dunning_views.DunningSuggestedView.as_view(), name="finance-dunning-suggested"),
    path("dunning/steps/<uuid:step_id>/", dunning_views.DunningStepView.as_view(), name="finance-dunning-step"),
    path("pending/", views.PendingListView.as_view(), name="finance-pending"),
    path("generate/", views.GenerateView.as_view(), name="finance-generate"),
    path("enrollments/<uuid:enrollment_id>/", views.EnrollmentFinanceView.as_view(), name="finance-enrollment"),
]
