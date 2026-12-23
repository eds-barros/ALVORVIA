"""Rotas de ``/api/v1/enrollment/``."""

from django.urls import path

from apps.enrollment.api import views

urlpatterns = [
    path("enrollments/", views.EnrollmentListView.as_view(), name="enrollment-list"),
    path("enrollments/<uuid:enrollment_id>/", views.EnrollmentDetailView.as_view(), name="enrollment-detail"),
    path("enrollments/<uuid:enrollment_id>/confirm/", views.EnrollmentConfirmView.as_view(), name="enrollment-confirm"),
    path("enrollments/<uuid:enrollment_id>/cancel/", views.EnrollmentCancelView.as_view(), name="enrollment-cancel"),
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
    path("document-requirements/", views.DocumentRequirementsView.as_view(), name="document-requirements"),
    path(
        "document-requirements/<uuid:requirement_id>/",
        views.DocumentRequirementDetailView.as_view(),
        name="document-requirement-detail",
    ),
    path("contract-template/", views.ContractTemplateView.as_view(), name="contract-template"),
    path("class-groups/", views.ClassGroupOccupancyView.as_view(), name="enrollment-class-groups"),
    path("students/", views.StudentOptionsView.as_view(), name="enrollment-students"),
    path("students/<uuid:student_id>/guardians/", views.GuardianOptionsView.as_view(), name="enrollment-guardians"),
]
