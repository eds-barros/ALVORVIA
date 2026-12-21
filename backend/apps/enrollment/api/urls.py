"""Rotas de ``/api/v1/enrollment/``."""

from django.urls import path

from apps.enrollment.api import views

urlpatterns = [
    path("enrollments/", views.EnrollmentListView.as_view(), name="enrollment-list"),
    path("enrollments/<uuid:enrollment_id>/", views.EnrollmentDetailView.as_view(), name="enrollment-detail"),
    path("enrollments/<uuid:enrollment_id>/confirm/", views.EnrollmentConfirmView.as_view(), name="enrollment-confirm"),
    path("enrollments/<uuid:enrollment_id>/cancel/", views.EnrollmentCancelView.as_view(), name="enrollment-cancel"),
    path("class-groups/", views.ClassGroupOccupancyView.as_view(), name="enrollment-class-groups"),
    path("students/", views.StudentOptionsView.as_view(), name="enrollment-students"),
    path("students/<uuid:student_id>/guardians/", views.GuardianOptionsView.as_view(), name="enrollment-guardians"),
]
