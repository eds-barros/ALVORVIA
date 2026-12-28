"""Rotas de ``/api/v1/pedagogical/``."""

from django.urls import path

from apps.pedagogical.api import views as v

O = "occurrences/<uuid:occurrence_id>"  # noqa: E741

urlpatterns = [
    path("occurrence-types/", v.TypeListView.as_view()),
    path("occurrence-types/<uuid:type_id>/", v.TypeView.as_view()),
    path("students/", v.StudentSearchView.as_view()),
    path("occurrences/", v.OccurrenceListView.as_view()),
    path("occurrences/summary/", v.OccurrenceSummaryView.as_view()),
    path(f"{O}/", v.OccurrenceView.as_view()),
    path(f"{O}/publish/", v.OccurrencePublishView.as_view()),
    path(f"{O}/dismiss/", v.OccurrenceDismissView.as_view()),
    path(f"{O}/cancel/", v.OccurrenceCancelView.as_view()),
    path(f"{O}/acknowledgement/", v.OccurrenceInPersonView.as_view()),
    path("portal/students/<uuid:student_id>/occurrences/", v.PortalOccurrencesView.as_view()),
    path("portal/occurrences/<uuid:occurrence_id>/acknowledge/", v.PortalAcknowledgeView.as_view()),
]
