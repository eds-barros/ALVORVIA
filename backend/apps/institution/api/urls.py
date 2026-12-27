"""Rotas de ``/api/v1/institution/`` (somente nos hosts dos tenants)."""

from django.urls import path

from apps.institution.api import views

app_name = "institution"

urlpatterns = [
    path("units/", views.UnitListView.as_view(), name="units"),
    path("units/options/", views.UnitOptionsView.as_view(), name="unit-options"),
    path("units/<uuid:unit_id>/", views.UnitDetailView.as_view(), name="unit-detail"),
    path("periods/", views.PeriodListView.as_view(), name="periods"),
    path("periods/<uuid:period_id>/", views.PeriodDetailView.as_view(), name="period-detail"),
    path("periods/<uuid:period_id>/status/", views.PeriodStatusView.as_view(), name="period-status"),
    path("periods/<uuid:period_id>/school-days/", views.PeriodSchoolDaysView.as_view(), name="period-school-days"),
    path(
        "periods/<uuid:period_id>/grading-periods/",
        views.GradingPeriodListView.as_view(),
        name="period-grading-periods",
    ),
    path("grading-periods/<uuid:grading_id>/", views.GradingPeriodDetailView.as_view(), name="grading-period-detail"),
    path("events/", views.EventListView.as_view(), name="events"),
    path("events/<uuid:event_id>/", views.EventDetailView.as_view(), name="event-detail"),
    path("branding/", views.BrandingView.as_view(), name="branding"),
    path("branding/logo/", views.LogoView.as_view(), name="branding-logo"),
    path("parameters/", views.ParameterListView.as_view(), name="parameters"),
    path("parameters/<str:code>/", views.ParameterDetailView.as_view(), name="parameter-detail"),
]
