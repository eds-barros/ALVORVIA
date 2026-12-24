"""Rotas do módulo acadêmico (``/api/v1/academic/``)."""

from django.urls import path

from apps.academic.api import grading_views as grading
from apps.academic.api import views

urlpatterns = [
    path("today/", views.TodayView.as_view(), name="academic-today"),
    path("my-sections/", views.MySectionsView.as_view(), name="academic-my-sections"),
    path("sections/", views.SectionListView.as_view(), name="academic-sections"),
    path("sections/<uuid:section_id>/", views.DiaryView.as_view(), name="academic-diary"),
    path("sections/<uuid:section_id>/lessons/", views.LessonCreateView.as_view(), name="academic-lessons"),
    path("lessons/<uuid:lesson_id>/", views.LessonView.as_view(), name="academic-lesson"),
    path("lessons/<uuid:lesson_id>/attendance/", views.AttendanceView.as_view(), name="academic-attendance"),
    path("sections/<uuid:section_id>/grades/", grading.GradeSheetView.as_view(), name="academic-grades"),
    path(
        "sections/<uuid:section_id>/assessments/", grading.AssessmentCreateView.as_view(), name="academic-assessments"
    ),
    path("assessments/<uuid:assessment_id>/", grading.AssessmentView.as_view(), name="academic-assessment"),
    path("sections/<uuid:section_id>/closing/", grading.StageClosingView.as_view(), name="academic-closing"),
    path("sections/<uuid:section_id>/reopening/", grading.StageReopeningView.as_view(), name="academic-reopening"),
    path("closings/", grading.ClosingListView.as_view(), name="academic-closings"),
    path("grading-schemes/", grading.SchemeListView.as_view(), name="academic-schemes"),
    path("grading-schemes/options/", grading.SchemeOptionsView.as_view(), name="academic-scheme-options"),
    path("grading-schemes/simulate/", grading.SchemeSimulationView.as_view(), name="academic-scheme-simulate"),
    path("grading-schemes/<uuid:scheme_id>/", grading.SchemeView.as_view(), name="academic-scheme"),
    path("attendance-alerts/", views.AttendanceAlertListView.as_view(), name="academic-attendance-alerts"),
    path(
        "portal/students/<uuid:student_id>/frequency/",
        views.PortalFrequencyView.as_view(),
        name="academic-portal-frequency",
    ),
]
