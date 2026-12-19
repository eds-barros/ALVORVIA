"""Rotas de ``/api/v1/access/`` (somente nos hosts dos tenants)."""

from django.urls import path

from apps.access.api import views

app_name = "access"

urlpatterns = [
    path("me/", views.MeView.as_view(), name="me"),
    path("permissions/", views.PermissionListView.as_view(), name="permissions"),
    path("roles/", views.RoleListView.as_view(), name="roles"),
    path("roles/<uuid:role_id>/", views.RoleDetailView.as_view(), name="role-detail"),
    path("users/", views.MemberListView.as_view(), name="users"),
    path("users/<uuid:user_id>/", views.MemberDetailView.as_view(), name="user-detail"),
    path("users/<uuid:user_id>/roles/", views.MemberRolesView.as_view(), name="user-roles"),
    path(
        "users/<uuid:user_id>/roles/<uuid:assignment_id>/",
        views.MemberRoleDetailView.as_view(),
        name="user-role-detail",
    ),
    path("users/<uuid:user_id>/status/", views.MemberStatusView.as_view(), name="user-status"),
    path(
        "users/<uuid:user_id>/resend-invitation/",
        views.MemberResendInvitationView.as_view(),
        name="user-resend-invitation",
    ),
    path("support-grants/", views.SupportGrantListView.as_view(), name="support-grants"),
    path("support-grants/<uuid:grant_id>/revoke/", views.SupportGrantRevokeView.as_view(), name="support-grant-revoke"),
]
