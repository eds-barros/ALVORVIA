"""Rotas de ``/api/v1/scheduling/``."""

from django.urls import path

from apps.scheduling.api import views as v

T = "timetables/<uuid:timetable_id>"

urlpatterns = [
    path("bell-schedules/", v.BellScheduleListView.as_view()),
    path("bell-schedules/<uuid:bell_schedule_id>/", v.BellScheduleView.as_view()),
    path("classes/", v.ClassListView.as_view()),
    path("classes/<uuid:owner_id>/", v.ClassView.as_view()),
    path("timetables/", v.TimetableListView.as_view()),
    path(f"{T}/", v.TimetableView.as_view()),
    path(f"{T}/cells/", v.TimetableCellView.as_view()),
    path(f"{T}/publish/", v.TimetablePublishView.as_view()),
    path("week/", v.WeekView.as_view()),
    path("my-week/", v.MyWeekView.as_view()),
    path("portal/students/<uuid:student_id>/", v.PortalWeekView.as_view()),
]
