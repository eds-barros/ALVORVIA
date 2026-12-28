"""Rotas de ``/api/v1/enrollment/``."""

from django.urls import path

from apps.enrollment.api import movement_views as moves
from apps.enrollment.api import online_views as online
from apps.enrollment.api import pending_views as pending
from apps.enrollment.api import report_views as reports
from apps.enrollment.api import views

urlpatterns = [
    path("enrollments/", views.EnrollmentListView.as_view(), name="enrollment-list"),
    path("enrollments/summary/", views.EnrollmentSummaryView.as_view(), name="enrollment-summary"),
    path("enrollments/<uuid:enrollment_id>/", views.EnrollmentDetailView.as_view(), name="enrollment-detail"),
    path("enrollments/<uuid:enrollment_id>/confirm/", views.EnrollmentConfirmView.as_view(), name="enrollment-confirm"),
    path("enrollments/<uuid:enrollment_id>/cancel/", views.EnrollmentCancelView.as_view(), name="enrollment-cancel"),
    path("enrollments/<uuid:enrollment_id>/movements/", moves.EnrollmentMovementsView.as_view()),
    path("enrollments/<uuid:enrollment_id>/transfer-options/", moves.TransferOptionsView.as_view()),
    path("movements/", moves.MovementListView.as_view()),
    path("movements/<uuid:movement_id>/withdraw/", moves.MovementWithdrawView.as_view()),
    path("movements/<uuid:movement_id>/statement/", moves.MovementStatementView.as_view()),
    path(
        "enrollments/<uuid:enrollment_id>/requirements/",
        views.RequirementsView.as_view(),
        name="enrollment-requirements",
    ),
    path(
        "enrollments/<uuid:enrollment_id>/requirements/<uuid:requirement_id>/waiver/",
        views.WaiverView.as_view(),
        name="enrollment-waiver",
    ),
    path("enrollments/<uuid:enrollment_id>/contract/", views.ContractCreateView.as_view(), name="enrollment-contract"),
    path("contracts/<uuid:contract_id>/sign-on-paper/", views.ContractPaperView.as_view(), name="contract-paper"),
    path("contracts/<uuid:contract_id>/resend/", views.ContractResendView.as_view(), name="contract-resend"),
    path("contracts/<uuid:contract_id>/cancel/", views.ContractCancelView.as_view(), name="contract-cancel"),
    path("contracts/<uuid:contract_id>/download/", views.ContractDownloadView.as_view(), name="contract-download"),
    path("contracts/<uuid:contract_id>/simulate/", views.ContractSimulateView.as_view(), name="contract-simulate"),
    path("pending-documents/", pending.PendingDocumentsView.as_view(), name="pending-documents"),
    path("document-requirements/", views.DocumentRequirementsView.as_view(), name="document-requirements"),
    path(
        "document-requirements/<uuid:requirement_id>/",
        views.DocumentRequirementDetailView.as_view(),
        name="document-requirement-detail",
    ),
    path("contract-template/", views.ContractTemplateView.as_view(), name="contract-template"),
    path("reports/options/", reports.ReportOptionsView.as_view(), name="enrollment-report-options"),
    path("reports/students/", reports.StudentListReportView.as_view(), name="enrollment-report-students"),
    path("class-groups/", views.ClassGroupOccupancyView.as_view(), name="enrollment-class-groups"),
    path("students/", views.StudentOptionsView.as_view(), name="enrollment-students"),
    path("students/<uuid:student_id>/guardians/", views.GuardianOptionsView.as_view(), name="enrollment-guardians"),
    path("public/offer/", online.PreEnrollmentOfferView.as_view()),
    path("public/pre-enrollments/", online.PreEnrollmentStartView.as_view()),
    path("public/pre-enrollments/lookup/", online.PreEnrollmentLookupView.as_view()),
    path("public/pre-enrollments/documents/", online.PreEnrollmentUploadView.as_view()),
    path("public/pre-enrollments/submit/", online.PreEnrollmentSubmitView.as_view()),
    path("pre-enrollments/", online.PreEnrollmentListView.as_view()),
    path("pre-enrollments/<uuid:item_id>/", online.PreEnrollmentDetailView.as_view()),
    path("pre-enrollments/<uuid:item_id>/reject/", online.PreEnrollmentRejectView.as_view()),
    path("pre-enrollments/<uuid:item_id>/convert/", online.PreEnrollmentConvertView.as_view()),
    path(
        "pre-enrollments/<uuid:item_id>/documents/<uuid:document_id>/download/",
        online.PreEnrollmentDocumentView.as_view(),
    ),
    path("re-enrollment-campaigns/", online.CampaignListView.as_view()),
    path("re-enrollment-campaigns/<uuid:campaign_id>/", online.CampaignDetailView.as_view()),
    path("re-enrollment-campaigns/<uuid:campaign_id>/close/", online.CampaignCloseView.as_view()),
    path("portal/re-enrollments/", online.PortalReEnrollmentView.as_view()),
    path(
        "portal/re-enrollments/<uuid:enrollment_id>/documents/<uuid:requirement_id>/",
        online.PortalRenewalDocumentView.as_view(),
    ),
    path("portal/re-enrollments/<uuid:enrollment_id>/contract/", online.PortalRenewalContractView.as_view()),
]
