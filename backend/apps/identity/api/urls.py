"""Rotas de ``/api/v1/auth/`` (incluídas nos urlconfs do public e dos tenants)."""

from django.urls import path

from apps.identity.api import views

app_name = "auth"

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("mfa/verify/", views.MfaVerifyView.as_view(), name="mfa-verify"),
    path("select-tenant/", views.SelectContextView.as_view(), name="select-tenant"),
    path("refresh/", views.RefreshView.as_view(), name="refresh"),
    path("session/", views.SessionView.as_view(), name="session"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("logout-all/", views.LogoutAllView.as_view(), name="logout-all"),
    path("mfa/setup/", views.MfaSetupView.as_view(), name="mfa-setup"),
    path("mfa/confirm/", views.MfaConfirmView.as_view(), name="mfa-confirm"),
    path("password/forgot/", views.PasswordForgotView.as_view(), name="password-forgot"),
    path("password/reset/", views.PasswordResetView.as_view(), name="password-reset"),
    path("password/change/", views.PasswordChangeView.as_view(), name="password-change"),
    path("invitations/accept/", views.InvitationAcceptView.as_view(), name="invitation-accept"),
]
