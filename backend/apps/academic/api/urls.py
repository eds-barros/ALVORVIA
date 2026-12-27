"""Rotas do módulo acadêmico (``/api/v1/academic/``)."""

from django.urls import path

from apps.academic.api import exam_views as exams
from apps.academic.api import grading_views as grading
from apps.academic.api import report_views as reports
from apps.academic.api import result_views as results
from apps.academic.api import views

urlpatterns = [
    path("today/", views.TodayView.as_view(), name="academic-today"),
    path("overview/", views.OverviewView.as_view(), name="academic-overview"),
    path("charts/", views.ChartsView.as_view(), name="academic-charts"),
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
    path("reports/options/", reports.ReportOptionsView.as_view(), name="academic-report-options"),
    path(
        "reports/classes/<uuid:class_group_id>/frequency/",
        reports.FrequencyReportView.as_view(),
        name="academic-report-frequency",
    ),
    path(
        "reports/classes/<uuid:class_group_id>/grades/",
        reports.GradesReportView.as_view(),
        name="academic-report-grades",
    ),
    path("exams/", exams.ExamListView.as_view(), name="academic-exams"),
    path("exams/options/", exams.ExamOptionsView.as_view(), name="academic-exam-options"),
    path("exams/publish/", exams.ExamPublishView.as_view(), name="academic-exam-publish"),
    path("exams/<uuid:exam_id>/", exams.ExamView.as_view(), name="academic-exam"),
    path("portal/students/<uuid:student_id>/exams/", exams.PortalExamsView.as_view(), name="academic-portal-exams"),
    path("attendance-alerts/", views.AttendanceAlertListView.as_view(), name="academic-attendance-alerts"),
    path(
        "portal/students/<uuid:student_id>/frequency/",
        views.PortalFrequencyView.as_view(),
        name="academic-portal-frequency",
    ),
    path("results/", results.ResultListView.as_view(), name="academic-results"),
    path("results/<uuid:class_group_id>/", results.ResultView.as_view(), name="academic-result"),
    path("results/<uuid:class_group_id>/compute/", results.ResultComputeView.as_view(), name="academic-compute"),
    path("results/<uuid:class_group_id>/publish/", results.ResultPublishView.as_view(), name="academic-publish"),
    path("results/<uuid:class_group_id>/reopen/", results.ResultReopenView.as_view(), name="academic-reopen"),
    path("results/<uuid:class_group_id>/council/", results.CouncilView.as_view(), name="academic-council"),
    path(
        "results/<uuid:class_group_id>/council/document/",
        results.CouncilDocumentView.as_view(),
        name="academic-council-document",
    ),
    path(
        "results/<uuid:class_group_id>/report-cards/",
        results.ClassReportCardsView.as_view(),
        name="academic-class-report-cards",
    ),
    path(
        "enrollments/<uuid:enrollment_id>/report-card/",
        results.EnrollmentReportCardView.as_view(),
        name="academic-report-card",
    ),
    path(
        "sections/<uuid:section_id>/final-recovery/",
        results.FinalRecoveryView.as_view(),
        name="academic-final-recovery",
    ),
    path("students/<uuid:student_id>/transcript/", results.TranscriptView.as_view(), name="academic-transcript"),
    path(
        "students/<uuid:student_id>/prior-studies/",
        results.PriorStudyCreateView.as_view(),
        name="academic-prior-studies",
    ),
    path("prior-studies/<uuid:prior_id>/", results.PriorStudyView.as_view(), name="academic-prior-study"),
    path(
        "portal/students/<uuid:student_id>/summary/",
        results.PortalAcademicSummaryView.as_view(),
        name="academic-portal-summary",
    ),
    path(
        "portal/students/<uuid:student_id>/report-cards/",
        results.PortalReportCardsView.as_view(),
        name="academic-portal-report-cards",
    ),
    path(
        "portal/students/<uuid:student_id>/report-cards/<uuid:enrollment_id>/",
        results.PortalReportCardPdfView.as_view(),
        name="academic-portal-report-card",
    ),
]
