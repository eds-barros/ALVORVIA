"""Rotas de ``/api/v1/imports/``."""

from django.urls import path

from apps.imports.api import views

urlpatterns = [
    path("template/", views.TemplateView.as_view(), name="imports-template"),
    path("jobs/", views.JobListView.as_view(), name="imports-jobs"),
    path("jobs/<uuid:job_id>/", views.JobDetailView.as_view(), name="imports-job"),
    path("jobs/<uuid:job_id>/rows/", views.JobRowsView.as_view(), name="imports-job-rows"),
    path("jobs/<uuid:job_id>/rejections/", views.JobRejectionsView.as_view(), name="imports-job-rejections"),
    path("jobs/<uuid:job_id>/confirm/", views.JobConfirmView.as_view(), name="imports-job-confirm"),
    path("jobs/<uuid:job_id>/cancel/", views.JobCancelView.as_view(), name="imports-job-cancel"),
]
