"""Rotas de ``/api/v1/curriculum/`` (somente nos hosts dos tenants)."""

from django.urls import path

from apps.curriculum.api import class_views, views

app_name = "curriculum"

urlpatterns = [
    path("programs/", views.ProgramListView.as_view(), name="programs"),
    path("programs/<uuid:program_id>/", views.ProgramDetailView.as_view(), name="program-detail"),
    path("programs/<uuid:program_id>/units/", views.ProgramUnitsView.as_view(), name="program-units"),
    path("subjects/", views.SubjectListView.as_view(), name="subjects"),
    path("subjects/<uuid:subject_id>/", views.SubjectDetailView.as_view(), name="subject-detail"),
    path("curricula/", views.CurriculumListView.as_view(), name="curricula"),
    path("curricula/<uuid:curriculum_id>/", views.CurriculumDetailView.as_view(), name="curriculum-detail"),
    path("curricula/<uuid:curriculum_id>/activate/", views.CurriculumActivateView.as_view(), name="activate"),
    path("curricula/<uuid:curriculum_id>/retire/", views.CurriculumRetireView.as_view(), name="retire"),
    path("curricula/<uuid:curriculum_id>/new-version/", views.CurriculumNewVersionView.as_view(), name="new-version"),
    path("curricula/<uuid:curriculum_id>/levels/", views.LevelListView.as_view(), name="levels"),
    path("levels/<uuid:level_id>/", views.LevelDetailView.as_view(), name="level-detail"),
    path("curricula/<uuid:curriculum_id>/components/", views.ComponentListView.as_view(), name="components"),
    path("components/<uuid:component_id>/", views.ComponentDetailView.as_view(), name="component-detail"),
    path("components/<uuid:component_id>/requisites/", views.RequisiteListView.as_view(), name="requisites"),
    path("requisites/<uuid:requisite_id>/", views.RequisiteDetailView.as_view(), name="requisite-detail"),
    path("rooms/", views.RoomListView.as_view(), name="rooms"),
    path("rooms/<uuid:room_id>/", views.RoomDetailView.as_view(), name="room-detail"),
    path("class-groups/", class_views.ClassGroupListView.as_view(), name="class-groups"),
    path("class-groups/<uuid:group_id>/", class_views.ClassGroupDetailView.as_view(), name="class-group-detail"),
    path("class-groups/<uuid:group_id>/status/", class_views.ClassGroupStatusView.as_view(), name="class-group-status"),
    path("sections/", class_views.SectionListView.as_view(), name="sections"),
    path("sections/<uuid:section_id>/", class_views.SectionDetailView.as_view(), name="section-detail"),
    path("sections/<uuid:section_id>/status/", class_views.SectionStatusView.as_view(), name="section-status"),
    path("sections/<uuid:section_id>/assignments/", class_views.AssignmentListView.as_view(), name="assignments"),
    path("assignments/<uuid:assignment_id>/", class_views.AssignmentDetailView.as_view(), name="assignment-detail"),
    path("offer-options/", class_views.OfferOptionsView.as_view(), name="offer-options"),
    path("my-sections/", class_views.MySectionsView.as_view(), name="my-sections"),
]
