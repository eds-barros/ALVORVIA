"""Autenticação JWT vinculada ao tenant da requisição (ADR-0023, multi-tenancy §2).

Além da validação padrão (assinatura, ``exp``, ``aud``, ``iss``), cada requisição verifica:

- ``tid``/``ctx`` compatíveis com o tenant resolvido pelo middleware (senão 401
  ``token_tenant_mismatch``) — o cabeçalho ``X-Tenant`` nunca é confiável sozinho;
- ``iat`` posterior a ``tokens_valid_after`` (logout global e troca de senha);
- vínculo ativo, autorização de suporte vigente ou equipe da plataforma (RN-IAM-007).

Após autenticar, o ator é gravado no contexto da requisição para auditoria e rastreabilidade.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, cast

from rest_framework.request import Request
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken

from apps.core.context import get_context, set_context
from apps.core.exceptions import AuthenticationFailedError
from apps.identity.models import User
from apps.identity.services.auth import assert_token_context, session_allowed
from apps.identity.tokens import CTX_SUPPORT, SessionClaims, claims_from_token, issued_before_cutoff, session_ended
from apps.platform.interfaces import tenant_info


def request_tenant_info(request: Any) -> Any:
    """DTO do tenant da requisição, ou ``None`` no schema ``public``."""
    tenant = getattr(request, "tenant", None)
    if tenant is None or getattr(tenant, "schema_name", "public") == "public":
        return None
    return tenant_info(tenant)


class TenantJWTAuthentication(JWTAuthentication):
    """``Authorization: Bearer <access>`` com as verificações de contexto do ALVORVIA."""

    def authenticate(self, request: Request) -> tuple[Any, Any] | None:
        header: bytes | None = self.get_header(request)
        if header is None:
            return None
        raw: bytes | None = self.get_raw_token(header)
        if not raw:
            return None
        try:
            token = self.get_validated_token(raw)
        except InvalidToken as exc:
            raise AuthenticationFailedError("Token inválido ou expirado.", code="token_invalid") from exc
        claims = claims_from_token(token)
        assert_token_context(claims, request_tenant_info(request))
        if session_ended(claims):
            raise AuthenticationFailedError("Sessão encerrada. Entre novamente.", code="session_revoked")
        try:
            user = cast(User, self.get_user(token))
        except (AuthenticationFailed, InvalidToken) as exc:
            raise AuthenticationFailedError("Sessão encerrada. Entre novamente.", code="session_revoked") from exc
        if issued_before_cutoff(user, token.get("iat")) or not session_allowed(user, claims):
            raise AuthenticationFailedError("Sessão encerrada. Entre novamente.", code="session_revoked")
        request.session_claims = claims  # type: ignore[attr-defined]
        set_context(
            replace(
                get_context(),
                actor_id=user.id,
                actor_type="support" if claims.ctx == CTX_SUPPORT else "user",
            )
        )
        return user, token

    def authenticate_header(self, request: Request) -> str:
        return 'Bearer realm="api"'


def session_claims(request: Any) -> SessionClaims:
    """Claims da sessão autenticada (disponível após a autenticação)."""
    claims = getattr(request, "session_claims", None)
    if claims is None:
        raise AuthenticationFailedError("Autenticação necessária.", code="not_authenticated")
    return claims  # type: ignore[no-any-return]
