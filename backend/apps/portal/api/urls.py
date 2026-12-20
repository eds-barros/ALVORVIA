"""Rotas do portal (``/api/v1/portal/``)."""

from django.urls import path

from apps.portal.api import views

urlpatterns = [
    path("context/", views.PortalContextView.as_view()),
    path("students/<uuid:student_id>/", views.PortalStudentView.as_view()),
]
