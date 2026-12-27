"""Endpoints de autenticação: ``/api/v1/auth/`` (nos hosts dos tenants e no Console).

Endpoints públicos não aplicam autenticação (um Bearer inválido não deve impedir o login) e têm
limite por IP (``auth``/``auth_sensitive``), além do bloqueio por conta (RN-IAM-002).
"""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit.interfaces import AuditAction, AuditOutcome, record
from apps.core.api.request import user_of
from apps.core.exceptions import DomainError
from apps.identity.api import serializers as s
from apps.identity.authentication import TenantJWTAuthentication, request_tenant_info, session_claims
from apps.identity.services import accounts, auth, mfa

TAG = ["auth"]


def _login_response(result: auth.LoginResult) -> Response:
    body: dict[str, Any] = {"status": result.status}
    if result.tokens is not None:
        body |= {
            "access": result.tokens.access,
            "refresh": result.tokens.refresh,
            "access_expires_in": result.tokens.access_expires_in,
            "session": result.session,
        }
    if result.preauth_token:
        body["preauth_token"] = result.preauth_token
    if result.options:
        body["options"] = result.options
    if result.recovery_codes is not None:
        body["recovery_codes"] = result.recovery_codes
    return Response(body, headers={"Cache-Control": "no-store"})


class PublicAuthView(APIView):
    """Base dos endpoints sem autenticação prévia."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class LoginView(PublicAuthView):
    @extend_schema(
        tags=TAG, request=s.LoginSerializer, responses={200: s.LoginResultSerializer}, operation_id="auth_login"
    )
    def post(self, request: Request) -> Response:
        data = s.LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = auth.login(
            data.validated_data["login"], data.validated_data["password"], origin=request_tenant_info(request)
        )
        return _login_response(result)


class MfaVerifyView(PublicAuthView):
    @extend_schema(
        tags=TAG,
        request=s.MfaVerifySerializer,
        responses={200: s.LoginResultSerializer},
        operation_id="auth_mfa_verify",
    )
    def post(self, request: Request) -> Response:
        data = s.MfaVerifySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = auth.verify_mfa(
            data.validated_data["preauth_token"], data.validated_data["code"], origin=request_tenant_info(request)
        )
        return _login_response(result)


class SelectContextView(PublicAuthView):
    @extend_schema(
        tags=TAG,
        request=s.SelectContextSerializer,
        responses={200: s.LoginResultSerializer},
        operation_id="auth_select_tenant",
    )
    def post(self, request: Request) -> Response:
        data = s.SelectContextSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = auth.select_context(
            data.validated_data["preauth_token"], data.validated_data["target"], origin=request_tenant_info(request)
        )
        return _login_response(result)


class RefreshView(PublicAuthView):
    @extend_schema(
        tags=TAG, request=s.RefreshSerializer, responses={200: s.TokenPairSerializer}, operation_id="auth_refresh"
    )
    def post(self, request: Request) -> Response:
        data = s.RefreshSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        tokens, session = auth.refresh_session(
            data.validated_data["refresh"], request_tenant=request_tenant_info(request)
        )
        body = {
            "access": tokens.access,
            "refresh": tokens.refresh,
            "access_expires_in": tokens.access_expires_in,
            "session": session,
        }
        return Response(body, headers={"Cache-Control": "no-store"})


class MfaSetupView(APIView):
    """Inicia a ativação do TOTP: com ``preauth_token`` (MFA obrigatório no login) ou autenticado."""

    authentication_classes = [TenantJWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(
        tags=TAG,
        request=s.OptionalPreauthSerializer,
        responses={200: s.MfaSetupResultSerializer},
        operation_id="auth_mfa_setup",
    )
    def post(self, request: Request) -> Response:
        data = s.OptionalPreauthSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        token = data.validated_data.get("preauth_token")
        if token:
            setup = auth.setup_mfa_with_preauth(token, origin=request_tenant_info(request))
        elif request.user and request.user.is_authenticated:
            setup = mfa.start_setup(request.user)
        else:
            raise DomainError("Autenticação necessária.", code="not_authenticated")
        body = {"secret": setup.secret, "otpauth_uri": setup.otpauth_uri, "qr_svg": setup.qr_svg}
        return Response(body, headers={"Cache-Control": "no-store"})


class MfaConfirmView(MfaSetupView):
    @extend_schema(
        tags=TAG,
        request=s.MfaConfirmSerializer,
        responses={200: s.LoginResultSerializer},
        operation_id="auth_mfa_confirm",
    )
    def post(self, request: Request) -> Response:
        data = s.MfaConfirmSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        token = data.validated_data.get("preauth_token")
        try:
            if token:
                return _login_response(
                    auth.confirm_mfa_with_preauth(
                        token, data.validated_data["code"], origin=request_tenant_info(request)
                    )
                )
            if not (request.user and request.user.is_authenticated):
                raise DomainError("Autenticação necessária.", code="not_authenticated")
            codes = mfa.confirm_setup(request.user, data.validated_data["code"])
            auth.notify_mfa_enabled(request.user)
            return Response({"status": "mfa_enabled", "recovery_codes": codes}, headers={"Cache-Control": "no-store"})
        except DomainError as exc:
            if exc.code == "mfa_invalid_code":
                record(AuditAction.MFA, reason="setup_invalid_code", outcome=AuditOutcome.FAILURE)
            raise


class PasswordForgotView(PublicAuthView):
    throttle_scope = "auth_sensitive"

    @extend_schema(
        tags=TAG,
        request=s.PasswordForgotSerializer,
        responses={202: OpenApiResponse(description="Sempre aceito")},
        operation_id="auth_password_forgot",
    )
    def post(self, request: Request) -> Response:
        data = s.PasswordForgotSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        tenant = request_tenant_info(request)
        accounts.request_password_reset(data.validated_data["login"], tenant_slug=tenant.slug if tenant else None)
        return Response(status=status.HTTP_202_ACCEPTED)


class PasswordResetView(PublicAuthView):
    throttle_scope = "auth_sensitive"

    @extend_schema(
        tags=TAG, request=s.PasswordResetSerializer, responses={204: None}, operation_id="auth_password_reset"
    )
    def post(self, request: Request) -> Response:
        data = s.PasswordResetSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        accounts.reset_password(
            data.validated_data["uid"], data.validated_data["token"], data.validated_data["new_password"]
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class InvitationAcceptView(PublicAuthView):
    throttle_scope = "auth_sensitive"

    @extend_schema(
        tags=TAG, request=s.InvitationAcceptSerializer, responses={204: None}, operation_id="auth_invitation_accept"
    )
    def post(self, request: Request) -> Response:
        data = s.InvitationAcceptSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        accounts.accept_invitation(
            data.validated_data["token"], data.validated_data["password"], data.validated_data.get("display_name", "")
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AuthenticatedView(APIView):
    permission_classes = [IsAuthenticated]


class SessionView(AuthenticatedView):
    @extend_schema(tags=TAG, responses={200: s.SessionSerializer}, operation_id="auth_session")
    def get(self, request: Request) -> Response:
        return Response(auth.session_payload(user_of(request), session_claims(request), request_tenant_info(request)))


class LogoutView(AuthenticatedView):
    @extend_schema(tags=TAG, request=s.RefreshSerializer, responses={204: None}, operation_id="auth_logout")
    def post(self, request: Request) -> Response:
        data = s.RefreshSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        auth.logout(user_of(request), data.validated_data["refresh"], session_claims(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class LogoutAllView(AuthenticatedView):
    @extend_schema(tags=TAG, request=None, responses={204: None}, operation_id="auth_logout_all")
    def post(self, request: Request) -> Response:
        auth.logout_all(user_of(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordChangeView(AuthenticatedView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_sensitive"

    @extend_schema(
        tags=TAG, request=s.PasswordChangeSerializer, responses={204: None}, operation_id="auth_password_change"
    )
    def post(self, request: Request) -> Response:
        data = s.PasswordChangeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        accounts.change_password(
            user_of(request), data.validated_data["current_password"], data.validated_data["new_password"]
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
