"""Rotas de ``/api/v1/documents/``."""

from django.urls import path

from apps.documents.api import views

app_name = "documents"

urlpatterns = [path("files/<str:token>/", views.LocalFileView.as_view(), name="local-file")]
