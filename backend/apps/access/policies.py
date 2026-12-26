"""Autorização por requisição: RBAC + escopo de unidade (ABAC) e módulo habilitado (ADR-0007).

Uso nas views::

    class StudentViewSet(...):
        permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
        required_module = "people"
        permission_map = {"list": "people.student.view", "create": "people.student.manage"}

A ausência de mapeamento para a ação nega o acesso (falha fechada). Negativas são auditadas.
"""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Q, QuerySet
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.access.selectors import EMPTY, EffectiveAccess, effective_access, support_access
from apps.audit.interfaces import AuditAction, AuditOutcome, record
from apps.core.exceptions import PermissionDeniedError
from apps.identity.interfaces import CTX_SUPPORT, CTX_TENANT, session_claims
from apps.platform.interfaces import TenantStatus, is_module_enabled


def request_access(request: Any) -> EffectiveAccess:
    """Permissões efetivas do ator da requisição (memoizadas na requisição)."""
    cached = getattr(request, "_alv_access", None)
    if cached is not None:
        return cached  # type: ignore[no-any-return]
    claims = session_claims(request)
    if claims.ctx == CTX_TENANT:
        access = effective_access(request.user.id)
    elif claims.ctx == CTX_SUPPORT:
        access = support_access()
    else:
        access = EMPTY
    request._alv_access = access
    return access


def required_permission_for(request: Any, view: Any) -> str | None:
    """Permissão exigida pela ação (``permission_map``) ou pela view (``required_permission``)."""
    mapping: dict[str, str] = getattr(view, "permission_map", {}) or {}
    action = getattr(view, "action", None)
    if action and action in mapping:
        return mapping[action]
    if request.method in mapping:
        return mapping[request.method]
    return getattr(view, "required_permission", None)


def deny(code: str, detail: str, *, permission: str = "") -> PermissionDeniedError:
    """Registra a negativa na trilha (RN-AUD-001) e devolve a exceção a lançar."""
    record(AuditAction.PERMISSION_DENIED, reason=f"{code}:{permission}"[:200], outcome=AuditOutcome.DENIED)
    return PermissionDeniedError(detail, code=code)


class HasPermission(BasePermission):
    """RBAC: exige a permissão mapeada para a ação. Suporte: somente leitura (A VALIDAR)."""

    def has_permission(self, request: Any, view: Any) -> bool:
        code = required_permission_for(request, view)
        if code is None:
            raise deny("permission_denied", "Acesso negado.")
        claims = session_claims(request)
        if claims.ctx == CTX_SUPPORT and request.method not in SAFE_METHODS:
            raise deny("support_read_only", "O acesso do suporte é somente leitura.", permission=code)
        access = request_access(request)
        tenant = getattr(request, "tenant", None)
        if (
            getattr(tenant, "status", None) == TenantStatus.SUSPENDED
            and "admin" not in access.roles
            and claims.ctx != CTX_SUPPORT
        ):
            raise deny("tenant_suspended", "Instituição suspensa.", permission=code)
        if not access.has(code):
            raise deny("permission_denied", "Você não tem permissão para esta operação.", permission=code)
        return True


class ModuleEnabled(BasePermission):
    """Exige o módulo ``view.required_module`` habilitado para o tenant (RF-PLT-004, RN-PLT-003)."""

    def has_permission(self, request: Any, view: Any) -> bool:
        module = getattr(view, "required_module", None)
        if module is None:
            return True
        if not is_module_enabled(request.tenant, module):
            raise PermissionDeniedError("Módulo não habilitado para esta instituição.", code="module_not_enabled")
        return True


def scope_queryset(
    request: Any, queryset: QuerySet[Any], permission: str, *, unit_field: str = "unit_id"
) -> QuerySet[Any]:
    """ABAC por unidade: restringe o queryset às unidades em que o ator tem a permissão."""
    access = request_access(request)
    if not access.has(permission):
        return queryset.none()
    units = access.units_for(permission)
    if units is None:
        return queryset
    return queryset.filter(Q(**{f"{unit_field}__in": list(units)}))


def can_access_unit(request: Any, permission: str, unit_id: uuid.UUID | None) -> bool:
    """O ator tem a permissão na unidade informada? (``None`` = exige escopo de todas as unidades)."""
    access = request_access(request)
    if not access.has(permission):
        return False
    units = access.units_for(permission)
    return units is None or (unit_id is not None and unit_id in units)


def common_units(request: Any, *permissions: str) -> frozenset[uuid.UUID] | None:
    """Unidades em que o ator tem **todas** as permissões (``None`` = todas). Sem alguma delas, nega."""
    access = request_access(request)
    found: frozenset[uuid.UUID] | None = None
    for code in permissions:
        if not access.has(code):
            raise deny("permission_denied", "Você não tem permissão para esta operação.", permission=code)
        units = access.units_for(code)
        if units is not None:
            found = units if found is None else found & units
    return found
