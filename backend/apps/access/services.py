"""Regras de perfis e atribuições (RF-IAM-005, RF-IAM-006, RN-IAM-006, RN-IAM-007)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from django.db import transaction
from django.db.models import F

from apps.access.catalog import delegated_to_admin
from apps.access.models import Permission, Role, RoleAssignment, RolePermission, UserAccessState
from apps.access.selectors import EffectiveAccess, bump_epoch, effective_access
from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError
from apps.core.tenancy import current_tenant_id
from apps.identity.interfaces import MembershipStatus, get_member, set_membership_status
from apps.institution.interfaces import unit_exists

MANAGE_USERS = "access.user.manage"
ADMIN_ROLE = "admin"


def bump_roles_version(user_id: uuid.UUID) -> None:
    """Invalida o cache de permissões do usuário no tenant corrente."""
    updated = UserAccessState.objects.filter(user_id=user_id).update(roles_version=F("roles_version") + 1)
    if not updated:
        UserAccessState.objects.create(user_id=user_id, roles_version=2)


def grantable_beyond_own(actor: EffectiveAccess, roles: Iterable[Role]) -> set[str]:
    """Exceção da RN-IAM-006 aprovada em 2026-12-25: o Administrador atribui e retira perfis padrão com
    permissões que ele não tem (a Orientação, por causa dos dados de saúde).

    Vale só para perfis padrão: a mesma permissão em perfil personalizado continua recusada.
    """
    if ADMIN_ROLE not in actor.roles:
        return set()
    standard = [r.id for r in roles if r.is_system]
    return delegated_to_admin() & set(
        RolePermission.objects.filter(role_id__in=standard).values_list("permission_id", flat=True)
    )


def _assert_can_grant(actor: EffectiveAccess, permission_codes: set[str], unit_id: uuid.UUID | None) -> None:
    """RN-IAM-006: ninguém concede permissão que não possui (no mesmo escopo de unidade)."""
    missing = sorted(permission_codes - actor.permissions)
    if missing:
        raise PermissionDeniedError(
            "Você não pode conceder permissões que não possui.",
            code="cannot_grant_permission",
            errors={"permissions": missing},
        )
    for code in permission_codes:
        units = actor.units_for(code)
        if units is not None and (unit_id is None or unit_id not in units):
            raise PermissionDeniedError(
                "Você não pode conceder permissões fora das suas unidades.", code="cannot_grant_permission"
            )


# ------------------------------------------------------------------ perfis personalizados (RF-IAM-006)


@dataclass(frozen=True, slots=True)
class RoleInput:
    code: str
    name: str
    description: str
    permissions: list[str]
    requires_mfa: bool = False


def _validate_permissions(codes: list[str]) -> set[str]:
    wanted = set(codes)
    known = set(Permission.objects.filter(code__in=wanted, is_active=True).values_list("code", flat=True))
    unknown = sorted(wanted - known)
    if unknown:
        raise DomainError("Permissões inexistentes.", code="permission_not_found", errors={"permissions": unknown})
    return wanted


@transaction.atomic
def create_role(data: RoleInput, *, actor_id: uuid.UUID) -> Role:
    """Cria perfil personalizado com permissões que o ator possui."""
    if Role.objects.filter(code=data.code).exists():
        raise ConflictError("Já existe um perfil com este código.", code="role_code_conflict")
    perms = _validate_permissions(data.permissions)
    _assert_can_grant(effective_access(actor_id, use_cache=False), perms, None)
    role = Role.objects.create(
        code=data.code,
        name=data.name,
        description=data.description,
        requires_mfa=data.requires_mfa,
        created_by=actor_id,
        updated_by=actor_id,
    )
    RolePermission.objects.bulk_create([RolePermission(role=role, permission_id=c) for c in sorted(perms)])
    record(
        AuditAction.PERMISSION_CHANGE,
        entity_type="access.Role",
        entity_id=role.id,
        changes={"permissions": sorted(perms)},
    )
    return role


@transaction.atomic
def update_role(role_id: uuid.UUID, data: RoleInput, *, actor_id: uuid.UUID) -> Role:
    """Altera perfil personalizado; perfis padrão não são editáveis."""
    role = Role.objects.select_for_update().filter(id=role_id, is_hidden=False).first()
    if role is None:
        raise NotFoundError("Perfil não encontrado.")
    if role.is_system:
        raise DomainError("Perfis padrão não podem ser alterados.", code="system_role_immutable")
    actor = effective_access(actor_id, use_cache=False)
    if RoleAssignment.objects.filter(role=role, user_id=actor_id).exists():
        raise PermissionDeniedError("Você não pode alterar um perfil atribuído a você.", code="cannot_change_own_roles")
    perms = _validate_permissions(data.permissions)
    current = set(RolePermission.objects.filter(role=role).values_list("permission_id", flat=True))
    _assert_can_grant(actor, perms - current, None)
    _assert_can_grant(actor, current - perms, None)  # retirar também exige possuir a permissão
    role.name, role.description, role.requires_mfa, role.updated_by = (
        data.name,
        data.description,
        data.requires_mfa,
        actor_id,
    )
    role.save(update_fields=["name", "description", "requires_mfa", "updated_by", "updated_at"])
    RolePermission.objects.filter(role=role).exclude(permission_id__in=perms).delete()
    RolePermission.objects.bulk_create([RolePermission(role=role, permission_id=c) for c in sorted(perms - current)])
    bump_epoch()
    record(
        AuditAction.PERMISSION_CHANGE,
        entity_type="access.Role",
        entity_id=role.id,
        changes={"permissions": {"from": sorted(current), "to": sorted(perms)}},
    )
    return role


@transaction.atomic
def delete_role(role_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    """Exclui perfil personalizado sem atribuições."""
    role = Role.objects.select_for_update().filter(id=role_id, is_hidden=False).first()
    if role is None:
        raise NotFoundError("Perfil não encontrado.")
    if role.is_system:
        raise DomainError("Perfis padrão não podem ser excluídos.", code="system_role_immutable")
    if RoleAssignment.objects.filter(role=role).exists():
        raise ConflictError("Perfil atribuído a usuários.", code="role_in_use")
    role.delete()
    record(AuditAction.DELETE, entity_type="access.Role", entity_id=role_id)


# ------------------------------------------------------------------ atribuições (RF-IAM-005)


@transaction.atomic
def assign_role(
    *,
    user_id: uuid.UUID,
    role_code: str,
    unit_id: uuid.UUID | None,
    valid_from: date | None = None,
    valid_until: date | None = None,
    actor_id: uuid.UUID | None,
) -> RoleAssignment:
    """Atribui perfil (RN-IAM-006). ``actor_id=None`` apenas no provisionamento (sistema)."""
    role = Role.objects.filter(code=role_code, is_hidden=False).first()
    if role is None:
        raise NotFoundError("Perfil não encontrado.", code="role_not_found")
    if unit_id is not None and not unit_exists(unit_id):
        raise DomainError("Unidade não encontrada.", code="unit_not_found", errors={"unit_id": ["Inexistente."]})
    if actor_id is not None:
        if actor_id == user_id:
            raise PermissionDeniedError("Você não pode alterar os próprios perfis.", code="cannot_change_own_roles")
        perms = set(RolePermission.objects.filter(role=role).values_list("permission_id", flat=True))
        actor = effective_access(actor_id, use_cache=False)
        _assert_can_grant(actor, (perms - grantable_beyond_own(actor, [role])) | {MANAGE_USERS}, unit_id)
    if valid_from and valid_until and valid_until < valid_from:
        raise DomainError("Vigência inválida.", code="invalid_validity")
    if RoleAssignment.objects.filter(user_id=user_id, role=role, unit_id=unit_id).exists():
        raise ConflictError("Perfil já atribuído neste escopo.", code="assignment_exists")
    assignment = RoleAssignment.objects.create(
        user_id=user_id,
        role=role,
        unit_id=unit_id,
        valid_from=valid_from,
        valid_until=valid_until,
        granted_by=actor_id,
        created_by=actor_id,
    )
    bump_roles_version(user_id)
    record(
        AuditAction.PERMISSION_CHANGE,
        entity_type="access.RoleAssignment",
        entity_id=assignment.id,
        unit_id=unit_id,
        changes={"user_id": str(user_id), "role": role_code, "granted": True},
    )
    return assignment


@transaction.atomic
def revoke_assignment(assignment_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    """Remove a atribuição (RN-IAM-006)."""
    assignment = RoleAssignment.objects.select_for_update().select_related("role").filter(id=assignment_id).first()
    if assignment is None:
        raise NotFoundError("Atribuição não encontrada.")
    if assignment.user_id == actor_id:
        raise PermissionDeniedError("Você não pode alterar os próprios perfis.", code="cannot_change_own_roles")
    perms = set(RolePermission.objects.filter(role=assignment.role).values_list("permission_id", flat=True))
    actor = effective_access(actor_id, use_cache=False)
    allowed = grantable_beyond_own(actor, [assignment.role])
    _assert_can_grant(actor, (perms - allowed) | {MANAGE_USERS}, assignment.unit_id)
    _remove(assignment)


def _remove(assignment: RoleAssignment) -> None:
    assignment.delete()
    bump_roles_version(assignment.user_id)
    record(
        AuditAction.PERMISSION_CHANGE,
        entity_type="access.RoleAssignment",
        entity_id=assignment.id,
        unit_id=assignment.unit_id,
        changes={"user_id": str(assignment.user_id), "role": assignment.role.code, "granted": False},
    )


@transaction.atomic
def revoke_all(user_id: uuid.UUID) -> None:
    """Remove todas as atribuições do usuário (vínculo revogado)."""
    for assignment in RoleAssignment.objects.select_related("role").filter(user_id=user_id):
        _remove(assignment)


#: Perfis que só existem para o portal.
PORTAL_ROLES = frozenset({"student", "guardian"})


@transaction.atomic
def end_portal_access(user_id: uuid.UUID) -> bool:
    """Encerra o acesso de quem só usava o portal. Quem trabalha na escola continua como está."""
    codes = set(RoleAssignment.objects.filter(user_id=user_id).values_list("role__code", flat=True))
    if not codes <= PORTAL_ROLES:
        return False
    tenant_id = current_tenant_id()
    member = get_member(tenant_id, user_id)
    revoke_all(user_id)
    if member is not None and member.status != MembershipStatus.REVOKED:
        set_membership_status(tenant_id, user_id, MembershipStatus.REVOKED, actor_id=None)
    return True
