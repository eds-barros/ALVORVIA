"""Casos de uso de usuários do tenant que combinam identity (vínculo) e access (perfis)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime

from django.db import transaction

from apps.access import services
from apps.access.models import Role, RolePermission
from apps.access.selectors import active_assignments, effective_access
from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.identity.interfaces import (
    MembershipStatus,
    find_platform_staff,
    get_member,
    invite_user,
    set_membership_status,
)
from apps.platform.interfaces import SupportGrantInfo, create_support_grant, revoke_support_grant


@dataclass(frozen=True, slots=True)
class RoleGrant:
    role: str
    unit_id: uuid.UUID | None = None
    valid_from: date | None = None
    valid_until: date | None = None


def _assert_not_more_privileged(actor_id: uuid.UUID, target_id: uuid.UUID) -> None:
    """RN-IAM-006: só age sobre usuários cujas permissões o ator também possui."""
    if actor_id == target_id:
        raise PermissionDeniedError("Você não pode alterar o próprio acesso.", code="cannot_change_own_roles")
    actor = effective_access(actor_id, use_cache=False)
    missing: set[str] = set()
    for role in Role.objects.filter(assignments__in=active_assignments(target_id)).distinct():
        perms = set(RolePermission.objects.filter(role=role).values_list("permission_id", flat=True))
        missing |= perms - services.grantable_beyond_own(actor, [role])
    missing -= actor.permissions
    if missing:
        raise PermissionDeniedError("Este usuário possui permissões que você não tem.", code="cannot_grant_permission")


@transaction.atomic
def invite_member(
    *, tenant_id: uuid.UUID, email: str, display_name: str, roles: list[RoleGrant], actor_id: uuid.UUID
) -> uuid.UUID:
    """Convida o usuário e atribui os perfis iniciais (tudo ou nada)."""
    if not roles:
        raise DomainError("Informe ao menos um perfil.", code="roles_required", errors={"roles": ["Obrigatório."]})
    user_id = invite_user(tenant_id, email, display_name, invited_by=actor_id)
    for grant in roles:
        services.assign_role(
            user_id=user_id,
            role_code=grant.role,
            unit_id=grant.unit_id,
            valid_from=grant.valid_from,
            valid_until=grant.valid_until,
            actor_id=actor_id,
        )
    return user_id


@transaction.atomic
def change_member_status(*, tenant_id: uuid.UUID, user_id: uuid.UUID, status: str, actor_id: uuid.UUID) -> None:
    """Suspende, revoga ou reativa o vínculo (RN-IAM-007: efeito imediato nas sessões)."""
    if get_member(tenant_id, user_id) is None:
        raise NotFoundError("Usuário não vinculado a esta instituição.")
    _assert_not_more_privileged(actor_id, user_id)
    set_membership_status(tenant_id, user_id, status, actor_id=actor_id)
    if status == MembershipStatus.REVOKED:
        services.revoke_all(user_id)


@transaction.atomic
def grant_support(
    *, tenant_id: uuid.UUID, support_email: str, ticket_reference: str, expires_at: datetime, actor_id: uuid.UUID
) -> SupportGrantInfo:
    """Autoriza o suporte da plataforma (RF-PLT-008)."""
    support_user_id = find_platform_staff(support_email)
    if support_user_id is None:
        raise DomainError(
            "E-mail não pertence à equipe de suporte da plataforma.",
            code="support_user_not_found",
            errors={"support_email": ["Não encontrado."]},
        )
    grant = create_support_grant(
        tenant_id=tenant_id,
        support_user_id=support_user_id,
        granted_by=actor_id,
        ticket_reference=ticket_reference,
        expires_at=expires_at,
    )
    record(
        AuditAction.PERMISSION_CHANGE,
        entity_type="platform.SupportAccessGrant",
        entity_id=grant.id,
        changes={"support_user_id": str(support_user_id), "expires_at": expires_at.isoformat(), "granted": True},
        reason=ticket_reference,
    )
    return grant


@transaction.atomic
def revoke_support(*, tenant_id: uuid.UUID, grant_id: uuid.UUID) -> None:
    """Revoga a autorização de suporte."""
    revoke_support_grant(grant_id, tenant_id)
    record(
        AuditAction.PERMISSION_CHANGE,
        entity_type="platform.SupportAccessGrant",
        entity_id=grant_id,
        changes={"granted": False},
    )
