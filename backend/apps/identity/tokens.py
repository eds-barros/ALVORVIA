"""Tokens da sessão (JWT) e tokens assinados de uso único (ADR-0023).

JWT de acesso e de refresh carregam:

- ``sub``: identificador do usuário;
- ``ctx``: contexto da sessão — ``tenant`` (vínculo), ``support`` (acesso autorizado do suporte)
  ou ``platform`` (Console da Plataforma);
- ``tid``: tenant da sessão (ausente em ``platform``);
- ``amr``: métodos de autenticação usados (``pwd``, ``otp``, ``rec``);
- ``sid``: a sessão, igual em todas as renovações, para encerrar os tokens de acesso ainda válidos na saída.

Os tokens de pré-autenticação (etapas do login) e de convite usam ``django.core.signing`` com
``salt`` próprio, validade curta e consumo único registrado no cache global.
"""

from __future__ import annotations

import math
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core import signing
from django.core.cache import caches
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import datetime_from_epoch

from apps.core.exceptions import AuthenticationFailedError

CTX_TENANT = "tenant"
CTX_SUPPORT = "support"
CTX_PLATFORM = "platform"
SESSION_CONTEXTS = frozenset({CTX_TENANT, CTX_SUPPORT, CTX_PLATFORM})

PREAUTH_SALT = "alvorvia.identity.preauth"
INVITATION_SALT = "alvorvia.identity.invitation"


@dataclass(frozen=True, slots=True)
class SessionClaims:
    """Claims de contexto da sessão."""

    user_id: uuid.UUID
    ctx: str
    tenant_id: uuid.UUID | None
    amr: tuple[str, ...]
    sid: str = field(default_factory=lambda: secrets.token_urlsafe(12))

    def as_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"ctx": self.ctx, "amr": list(self.amr), "sid": self.sid}
        if self.tenant_id is not None:
            payload["tid"] = str(self.tenant_id)
        return payload


@dataclass(frozen=True, slots=True)
class IssuedTokens:
    """Par de tokens emitido."""

    access: str
    refresh: str
    access_expires_in: int


def issue_tokens(user: Any, claims: SessionClaims) -> IssuedTokens:
    """Emite access e refresh com as claims de contexto e registra o refresh como pendente.

    O texto do refresh não é guardado no banco (``OutstandingToken.token`` vazio): só o ``jti``
    é necessário para a revogação, e assim o banco não guarda credenciais utilizáveis.
    """
    refresh = RefreshToken()
    refresh[settings.SIMPLE_JWT["USER_ID_CLAIM"]] = str(user.id)
    for key, value in claims.as_payload().items():
        refresh[key] = value
    OutstandingToken.objects.create(
        user=user,
        jti=refresh["jti"],
        token="",
        created_at=refresh.current_time,
        expires_at=datetime_from_epoch(refresh["exp"]),
    )
    access = refresh.access_token
    lifetime = settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"]
    return IssuedTokens(access=str(access), refresh=str(refresh), access_expires_in=int(lifetime.total_seconds()))


def claims_from_token(token: Any) -> SessionClaims:
    """Lê as claims de contexto de um JWT validado (access ou refresh)."""
    ctx = token.get("ctx")
    if ctx not in SESSION_CONTEXTS:
        raise AuthenticationFailedError("Token inválido.", code="token_invalid")
    tid = token.get("tid")
    try:
        user_id = uuid.UUID(str(token.get(settings.SIMPLE_JWT["USER_ID_CLAIM"])))
        tenant_id = uuid.UUID(tid) if tid else None
    except ValueError as exc:
        raise AuthenticationFailedError("Token inválido.", code="token_invalid") from exc
    if (ctx == CTX_PLATFORM) != (tenant_id is None):
        raise AuthenticationFailedError("Token inválido.", code="token_invalid")
    # Token emitido antes de existir ``sid``: o próprio ``jti`` identifica o que será encerrado.
    sid = str(token.get("sid") or token.get("jti") or "")
    return SessionClaims(user_id=user_id, ctx=ctx, tenant_id=tenant_id, amr=tuple(token.get("amr") or ()), sid=sid)


def _ended_key(sid: str) -> str:
    return f"iam:session:ended:{sid}"


def end_session(claims: SessionClaims) -> None:
    """Recusa os tokens de acesso desta sessão até o último deles vencer (o refresh vai para a lista de revogados)."""
    lifetime = settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"]
    caches["global"].set(_ended_key(claims.sid), 1, int(lifetime.total_seconds()) + 60)


def session_ended(claims: SessionClaims) -> bool:
    return caches["global"].get(_ended_key(claims.sid)) is not None


def revoke_all_refresh_tokens(user: Any) -> int:
    """Revoga todos os refresh tokens pendentes do usuário (logout global, troca de senha)."""
    pending = OutstandingToken.objects.filter(user=user, expires_at__gt=timezone.now()).exclude(
        blacklistedtoken__isnull=False
    )
    count = 0
    for token in pending:
        BlacklistedToken.objects.get_or_create(token=token)
        count += 1
    return count


def invalidate_sessions_now(user: Any) -> None:
    """Marca ``tokens_valid_after`` no próximo segundo inteiro e revoga os refresh tokens.

    A claim ``iat`` tem resolução de segundos; arredondar para cima garante que todo token
    emitido até este instante seja rejeitado.
    """
    now = timezone.now()
    user.tokens_valid_after = now.replace(microsecond=0) + timedelta(seconds=1 if now.microsecond else 0)
    user.save(update_fields=["tokens_valid_after", "updated_at"])
    revoke_all_refresh_tokens(user)


def issued_before_cutoff(user: Any, iat: Any) -> bool:
    """Indica se um token com o ``iat`` informado foi invalidado por ``tokens_valid_after``."""
    cutoff = getattr(user, "tokens_valid_after", None)
    if cutoff is None:
        return False
    try:
        issued = int(iat)
    except (TypeError, ValueError):
        return True
    return bool(issued < math.floor(cutoff.timestamp()))


# ------------------------------------------------------------------ tokens assinados de uso único


@dataclass(frozen=True, slots=True)
class PreAuth:
    """Estado do login entre etapas (senha → MFA → seleção → ativação do MFA)."""

    user_id: uuid.UUID
    stage: str
    amr: tuple[str, ...]
    origin: str  # "public" ou id do tenant em que o login começou
    target: str = ""  # "platform", "tenant:<id>" ou "support:<id>"
    nonce: str = field(default_factory=lambda: secrets.token_urlsafe(12))


STAGE_MFA = "mfa"
STAGE_SELECT = "select"
STAGE_MFA_SETUP = "mfa_setup"


def make_preauth(state: PreAuth) -> str:
    """Assina o estado da etapa de login."""
    return signing.dumps(
        {
            "u": str(state.user_id),
            "s": state.stage,
            "a": list(state.amr),
            "o": state.origin,
            "t": state.target,
            "n": state.nonce,
        },
        salt=PREAUTH_SALT,
        compress=True,
    )


def read_preauth(token: str, *, stage: str | tuple[str, ...], origin: str, consume: bool) -> PreAuth:
    """Valida o token de pré-autenticação (assinatura, validade, etapa, origem e uso único)."""
    try:
        data = signing.loads(token, salt=PREAUTH_SALT, max_age=settings.IAM_PREAUTH_TTL_SECONDS)
    except signing.SignatureExpired as exc:
        raise AuthenticationFailedError("Etapa de login expirada. Entre novamente.", code="preauth_expired") from exc
    except signing.BadSignature as exc:
        raise AuthenticationFailedError("Etapa de login inválida.", code="preauth_invalid") from exc
    stages = (stage,) if isinstance(stage, str) else stage
    if data.get("s") not in stages or data.get("o") != origin:
        raise AuthenticationFailedError("Etapa de login inválida.", code="preauth_invalid")
    state = PreAuth(
        user_id=uuid.UUID(data["u"]),
        stage=data["s"],
        amr=tuple(data["a"]),
        origin=data["o"],
        target=data["t"],
        nonce=data["n"],
    )
    if caches["global"].get(_used_key(state)) is not None:
        raise AuthenticationFailedError("Etapa de login já utilizada. Entre novamente.", code="preauth_invalid")
    if consume:
        consume_preauth(state)
    return state


def _used_key(state: PreAuth) -> str:
    return f"iam:preauth:used:{state.nonce}"


def consume_preauth(state: PreAuth) -> None:
    """Marca o token de pré-autenticação como usado (falha se já tiver sido)."""
    if not caches["global"].add(_used_key(state), 1, settings.IAM_PREAUTH_TTL_SECONDS + 60):
        raise AuthenticationFailedError("Etapa de login já utilizada. Entre novamente.", code="preauth_invalid")


def make_invitation_token(membership_id: uuid.UUID) -> str:
    """Token do convite (RF-IAM-009); validade em ``IAM_INVITATION_TTL_SECONDS`` (A VALIDAR)."""
    return signing.dumps({"m": str(membership_id)}, salt=INVITATION_SALT)


def read_invitation_token(token: str) -> uuid.UUID:
    """Identificador do vínculo convidado; o uso único decorre da mudança de situação do vínculo."""
    try:
        data = signing.loads(token, salt=INVITATION_SALT, max_age=settings.IAM_INVITATION_TTL_SECONDS)
    except signing.SignatureExpired as exc:
        raise AuthenticationFailedError("Convite expirado.", code="invitation_expired") from exc
    except signing.BadSignature as exc:
        raise AuthenticationFailedError("Convite inválido.", code="invitation_invalid") from exc
    return uuid.UUID(data["m"])
