"""Autorização do Console da Plataforma."""

from __future__ import annotations

from typing import Any

from rest_framework.permissions import BasePermission

from apps.audit.interfaces import AuditAction, AuditOutcome, record
from apps.core.exceptions import PermissionDeniedError
from apps.identity.interfaces import CTX_PLATFORM, mfa_satisfied, session_claims
from apps.platform.permissions import platform_permissions


class PlatformPermission(BasePermission):
    """Exige sessão do Console com MFA e a permissão mapeada (``permission_map``/``required_permission``)."""

    def has_permission(self, request: Any, view: Any) -> bool:
        claims = session_claims(request)
        if claims.ctx != CTX_PLATFORM or not mfa_satisfied(claims.amr):
            raise PermissionDeniedError("Acesso restrito ao Console da Plataforma.", code="permission_denied")
        mapping: dict[str, str] = getattr(view, "permission_map", {}) or {}
        code = mapping.get(request.method) or getattr(view, "required_permission", None)
        if code is None or code not in platform_permissions(request.user):
            record(AuditAction.PERMISSION_DENIED, reason=f"permission_denied:{code}", outcome=AuditOutcome.DENIED)
            raise PermissionDeniedError("Você não tem permissão para esta operação.", code="permission_denied")
        return True
