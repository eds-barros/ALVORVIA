"""Senhas, convites e vínculos (RF-IAM-003, RF-IAM-009, RN-IAM-001, RN-IAM-007)."""

from __future__ import annotations

import uuid
from functools import partial
from typing import Any

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.encoding import force_bytes
from django.utils.http import base36_to_int, urlsafe_base64_decode, urlsafe_base64_encode

from apps.audit.interfaces import AuditAction, AuditOutcome, record
from apps.core.exceptions import AuthenticationFailedError, ConflictError, DomainError, NotFoundError
from apps.identity.models import TenantMembership, User
from apps.identity.services import lockout
from apps.identity.services.auth import find_user
from apps.identity.tasks import enqueue_identity_email
from apps.identity.tokens import invalidate_sessions_now, make_invitation_token, read_invitation_token
from apps.platform.interfaces import get_tenant


def public_url(tenant_slug: str | None, path: str) -> str:
    """URL do frontend no host do tenant ou do Console."""
    host = f"{tenant_slug}.{settings.ALVORVIA_BASE_DOMAIN}" if tenant_slug else settings.ALVORVIA_CONSOLE_HOST
    port = f":{settings.ALVORVIA_PUBLIC_PORT}" if settings.ALVORVIA_PUBLIC_PORT else ""
    return f"{settings.ALVORVIA_PUBLIC_SCHEME}://{host}{port}{path}"


def _validate_new_password(password: str, user: User, field: str = "new_password") -> None:
    try:
        validate_password(password, user=user)  # RN-IAM-001 (lista de vazadas: A VALIDAR, DT-17)
    except ValidationError as exc:
        raise DomainError(
            "Senha não atende à política.", code="weak_password", errors={field: list(exc.messages)}
        ) from exc


def _set_password(user: User) -> None:
    """Persiste a senha já definida em ``user`` e encerra todas as sessões (RN-IAM-004)."""
    user.password_changed_at = timezone.now()
    user.save(update_fields=["password", "password_changed_at", "updated_at"])
    invalidate_sessions_now(user)
    lockout.clear(lockout.subject_key(user.id, ""))
    context = {"name": user.display_name, "when": timezone.localtime().strftime("%d/%m/%Y %H:%M")}
    transaction.on_commit(partial(enqueue_identity_email, "password_changed", user.email, context))


# ------------------------------------------------------------------ redefinição de senha (RF-IAM-003)


class ResetTokenGenerator(PasswordResetTokenGenerator):
    """Token de uso único (muda com a senha e o último login), distinguindo expirado de inválido."""

    key_salt = "alvorvia.identity.password_reset"

    def check_detailed(self, user: User, token: str) -> str:
        """Retorna ``ok``, ``expired`` ou ``invalid``."""
        try:
            ts_b36, _ = token.split("-")
            ts = base36_to_int(ts_b36)
        except ValueError:
            return "invalid"
        valid_signature = any(
            constant_time_compare(self._make_token_with_timestamp(user, ts, secret), token)
            for secret in [self.secret, *self.secret_fallbacks]
        )
        if not valid_signature:
            return "invalid"
        if (self._num_seconds(self._now()) - ts) > settings.PASSWORD_RESET_TIMEOUT:
            return "expired"
        return "ok"


reset_tokens = ResetTokenGenerator()


def request_password_reset(login_value: str, *, tenant_slug: str | None) -> None:
    """Envia o link de redefinição se a conta existir e estiver ativa. Sempre silencioso."""
    _, user = find_user(login_value)
    if user is None or not user.is_active:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = reset_tokens.make_token(user)
    context = {
        "name": user.display_name,
        "link": public_url(tenant_slug, f"/redefinir-senha?uid={uid}&token={token}"),
        "valid_minutes": settings.PASSWORD_RESET_TIMEOUT // 60,
    }
    transaction.on_commit(partial(enqueue_identity_email, "password_reset", user.email, context))


def reset_password(uid: str, token: str, new_password: str) -> None:
    """Define a nova senha a partir do link do e-mail."""
    try:
        user_id = uuid.UUID(urlsafe_base64_decode(uid).decode())
    except (ValueError, TypeError) as exc:
        raise DomainError("Link de redefinição inválido.", code="token_invalid") from exc
    user = User.objects.filter(id=user_id, is_active=True).first()
    if user is None:
        raise DomainError("Link de redefinição inválido.", code="token_invalid")
    status = reset_tokens.check_detailed(user, token)
    if status == "expired":
        raise DomainError("Link de redefinição expirado. Solicite um novo.", code="token_expired")
    if status != "ok":
        raise DomainError("Link de redefinição inválido ou já utilizado.", code="token_invalid")
    _validate_new_password(new_password, user)
    user.set_password(new_password)
    _set_password(user)
    with _as_actor(user):
        record(AuditAction.PASSWORD_CHANGE, entity_type="identity.User", entity_id=user.id, reason="reset")


def change_password(user: User, current_password: str, new_password: str) -> None:
    """Troca de senha pelo próprio usuário; encerra todas as sessões, inclusive a atual."""
    if not user.check_password(current_password):
        lockout.register_failure(lockout.subject_key(user.id, ""))
        record(
            AuditAction.PASSWORD_CHANGE,
            entity_type="identity.User",
            entity_id=user.id,
            reason="invalid_current_password",
            outcome=AuditOutcome.FAILURE,
        )
        raise DomainError(
            "Senha atual incorreta.",
            code="invalid_current_password",
            errors={"current_password": ["Senha atual incorreta."]},
        )
    _validate_new_password(new_password, user)
    user.set_password(new_password)
    _set_password(user)
    record(AuditAction.PASSWORD_CHANGE, entity_type="identity.User", entity_id=user.id)


def _as_actor(user: User) -> Any:
    from apps.core.context import bound_context

    return bound_context(actor_id=user.id, actor_type="user")


# ------------------------------------------------------------------ convites e vínculos (RF-IAM-009)


def invite_user(tenant_id: uuid.UUID, email: str, display_name: str, *, invited_by: uuid.UUID | None) -> uuid.UUID:
    """Cria (ou reaproveita) a identidade global e o vínculo ``invited``, e envia o convite.

    Erros: 409 ``membership_exists`` quando já há vínculo convidado ou ativo.
    """
    normalized = email.strip().lower()
    user = User.objects.filter(email=normalized).first()
    if user is None:
        user = User.objects.create_user(normalized, None, display_name=display_name.strip())
    membership = TenantMembership.objects.filter(user=user, tenant_id=tenant_id).first()
    if membership is not None and membership.status in (
        TenantMembership.Status.ACTIVE,
        TenantMembership.Status.INVITED,
    ):
        raise ConflictError("Usuário já vinculado a esta instituição.", code="membership_exists")
    now = timezone.now()
    if membership is None:
        membership = TenantMembership.objects.create(
            user=user,
            tenant_id=tenant_id,
            status=TenantMembership.Status.INVITED,
            invited_at=now,
            created_by=invited_by,
        )
    else:
        membership.status = TenantMembership.Status.INVITED
        membership.invited_at = now
        membership.updated_by = invited_by
        membership.save(update_fields=["status", "invited_at", "updated_by", "updated_at"])
    send_invitation(membership)
    return user.id


def send_invitation(membership: TenantMembership) -> None:
    """(Re)envia o e-mail do convite com um token novo."""
    tenant = get_tenant(membership.tenant_id)
    if tenant is None:  # pragma: no cover (vínculo sempre referencia um tenant)
        raise NotFoundError("Tenant não encontrado.")
    user = membership.user
    context = {
        "name": user.display_name,
        "institution": tenant.display_name,
        "link": public_url(tenant.slug, f"/convite?token={make_invitation_token(membership.id)}"),
        "valid_days": max(1, settings.IAM_INVITATION_TTL_SECONDS // 86400),
    }
    transaction.on_commit(partial(enqueue_identity_email, "invitation", user.email, context))


@transaction.atomic
def accept_invitation(token: str, password: str, display_name: str = "") -> uuid.UUID:
    """Ativa o vínculo. Usuário novo define a senha; usuário existente confirma a própria senha."""
    membership_id = read_invitation_token(token)
    membership = TenantMembership.objects.select_for_update().select_related("user").filter(id=membership_id).first()
    if membership is None or membership.status != TenantMembership.Status.INVITED:
        raise AuthenticationFailedError("Convite inválido ou já utilizado.", code="invitation_invalid")
    user = membership.user
    if not user.is_active:
        raise AuthenticationFailedError("Convite inválido ou já utilizado.", code="invitation_invalid")
    if user.has_usable_password():
        if not user.check_password(password):
            raise AuthenticationFailedError("Senha incorreta.", code="invalid_credentials")
    else:
        _validate_new_password(password, user, field="password")
        user.set_password(password)
        user.password_changed_at = timezone.now()
        if display_name.strip():
            user.display_name = display_name.strip()
    user.email_verified_at = user.email_verified_at or timezone.now()
    user.save()
    membership.status = TenantMembership.Status.ACTIVE
    membership.activated_at = timezone.now()
    membership.save(update_fields=["status", "activated_at", "updated_at"])
    return membership.tenant_id


@transaction.atomic
def set_membership_status(
    tenant_id: uuid.UUID, user_id: uuid.UUID, status: str, *, actor_id: uuid.UUID | None
) -> TenantMembership:
    """Suspende, revoga ou reativa o vínculo. Suspender/revogar encerra as sessões no tenant (RN-IAM-007)."""
    membership = TenantMembership.objects.select_for_update().filter(tenant_id=tenant_id, user_id=user_id).first()
    if membership is None:
        raise NotFoundError("Usuário não vinculado a esta instituição.")
    allowed: dict[str, set[str]] = {
        TenantMembership.Status.ACTIVE: {TenantMembership.Status.SUSPENDED, TenantMembership.Status.REVOKED},
        TenantMembership.Status.SUSPENDED: {TenantMembership.Status.ACTIVE, TenantMembership.Status.REVOKED},
        TenantMembership.Status.INVITED: {TenantMembership.Status.REVOKED},
        TenantMembership.Status.REVOKED: set(),
    }
    if status not in allowed.get(membership.status, set()):
        raise DomainError(
            f"Transição de '{membership.status}' para '{status}' não permitida.", code="invalid_status_transition"
        )
    old = membership.status
    membership.status = status
    membership.updated_by = actor_id
    membership.save(update_fields=["status", "updated_by", "updated_at"])
    record(
        AuditAction.PERMISSION_CHANGE,
        entity_type="identity.TenantMembership",
        entity_id=membership.id,
        changes={"status": {"from": old, "to": status}},
    )
    return membership
