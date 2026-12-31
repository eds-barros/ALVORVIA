"""Contrato público do módulo identity para os demais módulos."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from apps.core.api.pagination import MappedQuery
from apps.identity.authentication import session_claims
from apps.identity.models import TenantMembership, User
from apps.identity.services.accounts import invite_user, public_url, send_invitation, set_membership_status
from apps.identity.services.auth import mfa_satisfied
from apps.identity.tokens import CTX_PLATFORM, CTX_SUPPORT, CTX_TENANT, SessionClaims

MembershipStatus = TenantMembership.Status


@dataclass(frozen=True, slots=True)
class MemberInfo:
    """Usuário vinculado a um tenant (dados mínimos de identidade)."""

    user_id: uuid.UUID
    email: str
    display_name: str
    status: str
    has_mfa: bool
    invited_at: object
    activated_at: object
    last_access_at: object


def list_members(
    tenant_id: uuid.UUID, *, status: str | None = None, search: str = ""
) -> MappedQuery[TenantMembership, MemberInfo]:
    """Usuários vinculados ao tenant, ordenados pelo nome; a consulta é feita por página."""
    qs = TenantMembership.objects.filter(tenant_id=tenant_id).select_related("user", "user__totp_device")
    if status:
        qs = qs.filter(status=status)
    if search:
        qs = qs.filter(user__display_name__icontains=search) | qs.filter(user__email__icontains=search.lower())
    return MappedQuery(qs.order_by("user__display_name", "id"), _member)


def get_member(tenant_id: uuid.UUID, user_id: uuid.UUID) -> MemberInfo | None:
    """Vínculo de um usuário com o tenant."""
    m = TenantMembership.objects.filter(tenant_id=tenant_id, user_id=user_id).select_related("user").first()
    return _member(m) if m else None


def _member(m: TenantMembership) -> MemberInfo:
    device = getattr(m.user, "totp_device", None)
    return MemberInfo(
        user_id=m.user_id,
        email=m.user.email,
        display_name=m.user.display_name,
        status=m.status,
        has_mfa=bool(device and device.confirmed_at),
        invited_at=m.invited_at,
        activated_at=m.activated_at,
        last_access_at=m.last_access_at,
    )


def resend_invitation(tenant_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    """Reenvia o convite pendente. Retorna ``False`` se não houver convite pendente."""
    m = (
        TenantMembership.objects.filter(tenant_id=tenant_id, user_id=user_id, status=TenantMembership.Status.INVITED)
        .select_related("user")
        .first()
    )
    if m is None:
        return False
    send_invitation(m)
    return True


def find_platform_staff(email: str) -> uuid.UUID | None:
    """Identificador de um membro ativo da equipe da plataforma (para autorizações de suporte)."""
    user = User.objects.filter(email=email.strip().lower(), is_active=True, is_platform_staff=True).first()
    return user.id if user else None


def user_display(user_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    """Nomes de exibição por usuário (para listagens e trilhas)."""
    return dict(User.objects.filter(id__in=user_ids).values_list("id", "display_name"))


@dataclass(frozen=True, slots=True)
class Contact:
    """Destinatário de notificação: membro ativo do tenant."""

    user_id: uuid.UUID
    email: str
    display_name: str


def active_member_contacts(tenant_id: uuid.UUID, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, Contact]:
    """E-mail e nome dos usuários informados que são membros ativos do tenant."""
    rows = TenantMembership.objects.filter(
        tenant_id=tenant_id, user_id__in=user_ids, status=TenantMembership.Status.ACTIVE, user__is_active=True
    ).values_list("user_id", "user__email", "user__display_name")
    return {uid: Contact(uid, email, name) for uid, email, name in rows}


def active_tenant_ids(user_id: uuid.UUID) -> list[uuid.UUID]:
    """Tenants em que o usuário tem vínculo ativo (seletor de instituição do portal)."""
    return list(
        TenantMembership.objects.filter(user_id=user_id, status=TenantMembership.Status.ACTIVE).values_list(
            "tenant_id", flat=True
        )
    )


__all__ = [
    "CTX_PLATFORM",
    "CTX_SUPPORT",
    "CTX_TENANT",
    "Contact",
    "MemberInfo",
    "MembershipStatus",
    "SessionClaims",
    "active_member_contacts",
    "active_tenant_ids",
    "find_platform_staff",
    "get_member",
    "invite_user",
    "list_members",
    "mfa_satisfied",
    "public_url",
    "resend_invitation",
    "session_claims",
    "set_membership_status",
    "user_display",
]
