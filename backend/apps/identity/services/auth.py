"""Fluxo de login com identidade global (RF-IAM-001, 002, 004, 008 e 010; ADR-0023).

Etapas (cada resposta indica a próxima em ``status``):

1. ``login`` (senha) → ``mfa_required`` se o usuário tem TOTP; senão segue para 3.
2. ``verify_mfa`` (TOTP ou código de recuperação) → segue para 3.
3. Escolha do contexto:
   - login iniciado no host de um tenant: o contexto é esse tenant (vínculo ativo) ou, para a
     equipe da plataforma com autorização vigente, acesso de suporte;
   - login iniciado no ``public`` (Console): ``select_tenant`` quando houver mais de uma opção.
4. Se o contexto exige MFA e o usuário ainda não o tem → ``mfa_setup_required``.
5. ``authenticated``: access e refresh com as claims ``ctx``/``tid``/``amr``.

Falhas são auditadas antes de a exceção ser lançada; o tratador de erros de domínio não desfaz a
transação da requisição, de modo que a trilha de falhas é preservada (RF-AUD-003).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from functools import partial
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django_tenants.utils import schema_context
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit.interfaces import AuditAction, AuditOutcome, record
from apps.core.context import bound_context
from apps.core.crypto import pii_hmac
from apps.core.exceptions import AuthenticationFailedError, PermissionDeniedError, RateLimitedError
from apps.core.ports import tenant_access
from apps.core.validators import is_valid_cpf, normalize_cpf
from apps.identity.models import TenantMembership, User
from apps.identity.selectors import membership_is_active
from apps.identity.services import lockout, mfa
from apps.identity.tasks import enqueue_identity_email
from apps.identity.tokens import (
    CTX_PLATFORM,
    CTX_SUPPORT,
    CTX_TENANT,
    STAGE_MFA,
    STAGE_MFA_SETUP,
    STAGE_SELECT,
    IssuedTokens,
    PreAuth,
    SessionClaims,
    claims_from_token,
    consume_preauth,
    end_session,
    issue_tokens,
    issued_before_cutoff,
    make_preauth,
    read_preauth,
    session_ended,
)
from apps.platform.interfaces import TenantInfo, TenantStatus, get_tenant, has_support_grant, tenants_by_ids

PUBLIC_ORIGIN = "public"
TARGET_PLATFORM = "platform"
ENTERABLE_STATUSES = frozenset({TenantStatus.ONBOARDING, TenantStatus.ACTIVE, TenantStatus.SUSPENDED})
INVALID_CREDENTIALS = "E-mail/CPF ou senha inválidos."


@dataclass(slots=True)
class LoginResult:
    """Resultado de uma etapa do login."""

    status: str
    tokens: IssuedTokens | None = None
    preauth_token: str = ""
    options: list[dict[str, Any]] = field(default_factory=list)
    session: dict[str, Any] | None = None
    recovery_codes: list[str] | None = None


def origin_of(tenant: TenantInfo | None) -> str:
    """Origem do login: ``public`` ou o id do tenant do host."""
    return PUBLIC_ORIGIN if tenant is None else str(tenant.id)


# ------------------------------------------------------------------ etapa 1: senha


def find_user(login: str) -> tuple[str, User | None]:
    """Normaliza o identificador (e-mail ou CPF) e localiza o usuário."""
    value = (login or "").strip()
    if "@" in value:
        normalized = value.lower()
        return normalized, User.objects.filter(email=normalized).first()
    cpf = normalize_cpf(value)
    if is_valid_cpf(cpf):
        return cpf, User.objects.filter(cpf_hmac=pii_hmac(cpf)).first()
    return value.lower(), None


def login(login_value: str, password: str, *, origin: TenantInfo | None) -> LoginResult:
    """Valida a senha com bloqueio progressivo (RN-IAM-002) e avança o fluxo."""
    normalized, user = find_user(login_value)
    subject = lockout.subject_key(user.id if user else None, normalized)
    if lockout.is_locked(subject):
        _audit_failure(user, "locked")
        raise RateLimitedError(
            "Acesso bloqueado temporariamente por excesso de tentativas. Tente mais tarde.", code="login_locked"
        )
    valid = False
    if user is None or not user.is_active or not user.has_usable_password():
        User().set_password(password)  # custo equivalente: não revela se a conta existe
    else:
        valid = user.check_password(password)
    if not valid:
        _register_failure(subject, user, "invalid_credentials")
        raise AuthenticationFailedError(INVALID_CREDENTIALS, code="invalid_credentials")
    lockout.clear(subject)
    if user is None:  # pragma: no cover (garantido por ``valid``)
        raise AuthenticationFailedError(INVALID_CREDENTIALS, code="invalid_credentials")
    if user.has_mfa:
        state = PreAuth(user_id=user.id, stage=STAGE_MFA, amr=("pwd",), origin=origin_of(origin))
        return LoginResult(status="mfa_required", preauth_token=make_preauth(state))
    return _proceed(user, ("pwd",), origin=origin, target="")


def _register_failure(subject: str, user: User | None, reason: str) -> None:
    locked_now = lockout.register_failure(subject)
    _audit_failure(user, reason)
    if locked_now and user is not None:
        _audit_failure(user, "locked")
        context = {"name": user.display_name, "minutes": settings.IAM_LOCKOUT_DURATION_SECONDS // 60}
        transaction.on_commit(partial(enqueue_identity_email, "lockout", user.email, context))


def _audit_failure(user: User | None, reason: str) -> None:
    record(
        AuditAction.LOGIN_FAILED,
        entity_type="identity.User" if user else "",
        entity_id=user.id if user else None,
        reason=reason,
        outcome=AuditOutcome.FAILURE,
    )


# ------------------------------------------------------------------ etapa 2: MFA


def verify_mfa(preauth_token: str, code: str, *, origin: TenantInfo | None) -> LoginResult:
    """Valida o segundo fator; códigos errados contam para o bloqueio."""
    state = read_preauth(preauth_token, stage=STAGE_MFA, origin=origin_of(origin), consume=False)
    user = _active_user(state.user_id)
    subject = lockout.subject_key(user.id, "")
    if lockout.is_locked(subject):
        _audit_failure(user, "locked")
        raise RateLimitedError(
            "Acesso bloqueado temporariamente por excesso de tentativas. Tente mais tarde.", code="login_locked"
        )
    method = mfa.verify(user, code)
    if method is None:
        _register_failure(subject, user, "mfa_invalid_code")
        raise AuthenticationFailedError("Código inválido.", code="mfa_invalid_code")
    consume_preauth(state)
    lockout.clear(subject)
    return _proceed(user, (*state.amr, method), origin=origin, target=state.target)


# ------------------------------------------------------------------ etapa 3: seleção


def select_context(preauth_token: str, target: str, *, origin: TenantInfo | None) -> LoginResult:
    """Escolha de instituição ou do Console após o login iniciado no ``public`` (RF-IAM-004)."""
    state = read_preauth(preauth_token, stage=STAGE_SELECT, origin=origin_of(origin), consume=True)
    user = _active_user(state.user_id)
    return _proceed(user, state.amr, origin=origin, target=target)


def context_options(user: User) -> list[dict[str, Any]]:
    """Instituições com vínculo ativo e, para a equipe da plataforma, o Console."""
    tenant_ids = list(
        TenantMembership.objects.filter(user=user, status=TenantMembership.Status.ACTIVE).values_list(
            "tenant_id", flat=True
        )
    )
    options: list[dict[str, Any]] = [
        {
            "target": f"tenant:{t.id}",
            "type": "tenant",
            "tenant": {"id": str(t.id), "slug": t.slug, "display_name": t.display_name},
        }
        for t in tenants_by_ids(tenant_ids)
        if t.status in ENTERABLE_STATUSES
    ]
    if user.is_platform_staff:
        options.append({"target": TARGET_PLATFORM, "type": "platform", "tenant": None})
    return options


def _proceed(user: User, amr: tuple[str, ...], *, origin: TenantInfo | None, target: str) -> LoginResult:
    if origin is not None:
        return _enter_tenant(user, amr, origin, origin=origin)
    options = context_options(user)
    if target:
        if target not in {o["target"] for o in options}:
            raise PermissionDeniedError("Acesso não permitido a esta opção.", code="no_tenant_access")
    elif len(options) == 1:
        target = options[0]["target"]
    elif not options:
        raise PermissionDeniedError("Sua conta não possui acesso ativo a nenhuma instituição.", code="no_tenant_access")
    else:
        state = PreAuth(user_id=user.id, stage=STAGE_SELECT, amr=amr, origin=PUBLIC_ORIGIN)
        return LoginResult(status="select_tenant", preauth_token=make_preauth(state), options=options)

    if target == TARGET_PLATFORM:
        return _enter_platform(user, amr)
    tenant = get_tenant(uuid.UUID(target.split(":", 1)[1]))
    if tenant is None:
        raise PermissionDeniedError("Acesso não permitido a esta opção.", code="no_tenant_access")
    return _enter_tenant(user, amr, tenant, origin=None)


def _has_second_factor(amr: tuple[str, ...]) -> bool:
    return "otp" in amr or "rec" in amr


def mfa_satisfied(amr: tuple[str, ...] | list[str]) -> bool:
    """Segundo fator presente, ou MFA desligado no ambiente local (``MFA_ENFORCED=False``)."""
    return not settings.MFA_ENFORCED or _has_second_factor(tuple(amr))


def _needs_mfa_setup(user: User, amr: tuple[str, ...], target: str, origin: TenantInfo | None) -> LoginResult:
    state = PreAuth(user_id=user.id, stage=STAGE_MFA_SETUP, amr=amr, origin=origin_of(origin), target=target)
    return LoginResult(status="mfa_setup_required", preauth_token=make_preauth(state))


def _enter_platform(user: User, amr: tuple[str, ...]) -> LoginResult:
    if not user.is_platform_staff:
        raise PermissionDeniedError("Acesso não permitido.", code="no_tenant_access")
    if not mfa_satisfied(amr):  # RN-IAM-003: todos os perfis da plataforma
        return _needs_mfa_setup(user, amr, TARGET_PLATFORM, None)
    claims = SessionClaims(user_id=user.id, ctx=CTX_PLATFORM, tenant_id=None, amr=amr)
    tokens = issue_tokens(user, claims)
    with bound_context(actor_id=user.id, actor_type="user"):
        record(AuditAction.LOGIN, entity_type="identity.User", entity_id=user.id, reason="platform")
    return LoginResult(status="authenticated", tokens=tokens, session=session_payload(user, claims, None))


def _enter_tenant(user: User, amr: tuple[str, ...], tenant: TenantInfo, *, origin: TenantInfo | None) -> LoginResult:
    if tenant.status not in ENTERABLE_STATUSES:
        raise PermissionDeniedError("Instituição indisponível no momento.", code="tenant_unavailable")
    target = f"tenant:{tenant.id}"
    is_member = membership_is_active(user.id, tenant.id, use_cache=False)
    support = not is_member and user.is_platform_staff and has_support_grant(tenant.id, user.id)
    if not is_member and not support:
        raise PermissionDeniedError("Sua conta não possui acesso a esta instituição.", code="no_tenant_access")

    with schema_context(tenant.schema_name):
        if support:
            mfa_required = True
        else:
            port = tenant_access()
            if not port.has_active_role(user.id):  # RN-IAM-005
                raise PermissionDeniedError(
                    "Sua conta não possui perfil ativo nesta instituição.", code="no_active_role"
                )
            if tenant.status == TenantStatus.SUSPENDED and not port.is_admin(user.id):  # RN-PLT-004
                raise PermissionDeniedError("Instituição suspensa.", code="tenant_suspended")
            mfa_required = port.requires_mfa(user.id)  # RN-IAM-003
        if mfa_required and not mfa_satisfied(amr):
            return _needs_mfa_setup(user, amr, target, origin)

        ctx = CTX_SUPPORT if support else CTX_TENANT
        claims = SessionClaims(user_id=user.id, ctx=ctx, tenant_id=tenant.id, amr=amr)
        tokens = issue_tokens(user, claims)
        with bound_context(actor_id=user.id, actor_type="support" if support else "user"):
            record(AuditAction.LOGIN, entity_type="identity.User", entity_id=user.id, reason=ctx)
    if not support:
        TenantMembership.objects.filter(user=user, tenant_id=tenant.id).update(last_access_at=timezone.now())
    return LoginResult(status="authenticated", tokens=tokens, session=session_payload(user, claims, tenant))


# ------------------------------------------------------------------ etapa 4: ativação do MFA no login


def setup_mfa_with_preauth(preauth_token: str, *, origin: TenantInfo | None) -> mfa.TotpSetup:
    """Inicia a ativação obrigatória do TOTP durante o login."""
    state = read_preauth(preauth_token, stage=STAGE_MFA_SETUP, origin=origin_of(origin), consume=False)
    return mfa.start_setup(_active_user(state.user_id))


def confirm_mfa_with_preauth(preauth_token: str, code: str, *, origin: TenantInfo | None) -> LoginResult:
    """Confirma o TOTP e conclui o login no contexto pretendido."""
    state = read_preauth(preauth_token, stage=STAGE_MFA_SETUP, origin=origin_of(origin), consume=False)
    user = _active_user(state.user_id)
    codes = mfa.confirm_setup(user, code)
    consume_preauth(state)
    notify_mfa_enabled(user)
    result = _proceed(user, (*state.amr, "otp"), origin=origin, target=state.target)
    result.recovery_codes = codes
    return result


def notify_mfa_enabled(user: User) -> None:
    """Avisa o titular da ativação do MFA."""
    context = {"name": user.display_name, "when": timezone.localtime().strftime("%d/%m/%Y %H:%M")}
    transaction.on_commit(partial(enqueue_identity_email, "mfa_enabled", user.email, context))


# ------------------------------------------------------------------ sessão: refresh e logout


def session_allowed(user: User, claims: SessionClaims, *, use_cache: bool = True) -> bool:
    """A sessão continua válida? (vínculo ativo, autorização de suporte ou equipe da plataforma)."""
    if not user.is_active:
        return False
    if claims.ctx == CTX_PLATFORM:
        return bool(user.is_platform_staff)
    if claims.tenant_id is None:  # pragma: no cover (garantido por ``claims_from_token``)
        return False
    if claims.ctx == CTX_SUPPORT:
        return bool(user.is_platform_staff) and has_support_grant(claims.tenant_id, user.id)
    return membership_is_active(user.id, claims.tenant_id, use_cache=use_cache)


def assert_token_context(claims: SessionClaims, request_tenant: TenantInfo | None) -> None:
    """O token pertence ao tenant resolvido na requisição? Divergência gera 401 (multi-tenancy §2)."""
    if request_tenant is None:
        ok = claims.ctx == CTX_PLATFORM
    else:
        ok = claims.ctx in (CTX_TENANT, CTX_SUPPORT) and claims.tenant_id == request_tenant.id
    if not ok:
        raise AuthenticationFailedError("Token não pertence a esta instituição.", code="token_tenant_mismatch")


def refresh_session(raw_refresh: str, *, request_tenant: TenantInfo | None) -> tuple[IssuedTokens, dict[str, Any]]:
    """Rotaciona o refresh (o anterior é revogado) após revalidar o acesso (RN-IAM-004, RN-IAM-007)."""
    try:
        token = RefreshToken(raw_refresh)  # type: ignore[arg-type]  # assinatura, validade e revogação
    except TokenError as exc:
        raise AuthenticationFailedError("Sessão expirada. Entre novamente.", code="token_invalid") from exc
    claims = claims_from_token(token)
    assert_token_context(claims, request_tenant)
    user = User.objects.filter(id=claims.user_id).first()
    if (
        user is None
        or session_ended(claims)
        or issued_before_cutoff(user, token.get("iat"))
        or not session_allowed(user, claims, use_cache=False)
    ):
        raise AuthenticationFailedError("Sessão encerrada. Entre novamente.", code="session_revoked")
    # Trava o registro do token: duas renovações simultâneas com o mesmo refresh não passam.
    outstanding = OutstandingToken.objects.select_for_update().filter(jti=token["jti"]).first()
    if outstanding is None or hasattr(outstanding, "blacklistedtoken"):
        raise AuthenticationFailedError("Sessão expirada. Entre novamente.", code="token_invalid")
    token.blacklist()
    tokens = issue_tokens(user, claims)
    return tokens, session_payload(user, claims, request_tenant)


def logout(user: User, raw_refresh: str, claims: SessionClaims) -> None:
    """Encerra a sessão: revoga o refresh informado (se for do usuário) e os tokens de acesso dela. Idempotente."""
    end_session(claims)
    try:
        token = RefreshToken(raw_refresh)  # type: ignore[arg-type]
    except TokenError:
        token = None
    if token is not None and str(token.get(settings.SIMPLE_JWT["USER_ID_CLAIM"])) == str(user.id):
        token.blacklist()
    record(AuditAction.LOGOUT, entity_type="identity.User", entity_id=user.id)


def logout_all(user: User) -> None:
    """Encerra todas as sessões do usuário (RF-IAM-010)."""
    from apps.identity.tokens import invalidate_sessions_now

    invalidate_sessions_now(user)
    record(AuditAction.LOGOUT, entity_type="identity.User", entity_id=user.id, reason="all_sessions")


def session_payload(user: User, claims: SessionClaims, tenant: TenantInfo | None) -> dict[str, Any]:
    """Resumo da sessão para o frontend (sem permissões; ver ``GET /api/v1/access/me``)."""
    return {
        "user": {"id": str(user.id), "display_name": user.display_name, "email": user.email, "has_mfa": user.has_mfa},
        "context": claims.ctx,
        "tenant": None
        if tenant is None
        else {"id": str(tenant.id), "slug": tenant.slug, "display_name": tenant.display_name},
        "amr": list(claims.amr),
    }


def _active_user(user_id: uuid.UUID) -> User:
    user = User.objects.filter(id=user_id, is_active=True).first()
    if user is None:
        raise AuthenticationFailedError("Etapa de login inválida.", code="preauth_invalid")
    return user
