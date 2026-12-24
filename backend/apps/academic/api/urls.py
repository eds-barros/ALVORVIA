"""Rotas do módulo acadêmico (``/api/v1/academic/``)."""

from django.urls import path

from apps.academic.api import views

urlpatterns = [
    path("today/", views.TodayView.as_view(), name="academic-today"),
    path("my-sections/", views.MySectionsView.as_view(), name="academic-my-sections"),
    path("sections/", views.SectionListView.as_view(), name="academic-sections"),
    path("sections/<uuid:section_id>/", views.DiaryView.as_view(), name="academic-diary"),
    path("sections/<uuid:section_id>/lessons/", views.LessonCreateView.as_view(), name="academic-lessons"),
    path("lessons/<uuid:lesson_id>/", views.LessonView.as_view(), name="academic-lesson"),
    path("lessons/<uuid:lesson_id>/attendance/", views.AttendanceView.as_view(), name="academic-attendance"),
    path("attendance-alerts/", views.AttendanceAlertListView.as_view(), name="academic-attendance-alerts"),
    path(
        "portal/students/<uuid:student_id>/frequency/",
        views.PortalFrequencyView.as_view(),
        name="academic-portal-frequency",
    ),
]
