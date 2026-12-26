"""Contrato público do módulo access para os demais módulos."""

from apps.access.policies import (
    HasPermission,
    ModuleEnabled,
    can_access_unit,
    common_units,
    request_access,
    required_permission_for,
    scope_queryset,
)
from apps.access.selectors import EffectiveAccess, users_with_roles, visible_roles
from apps.access.services import end_portal_access

__all__ = [
    "EffectiveAccess",
    "HasPermission",
    "ModuleEnabled",
    "can_access_unit",
    "common_units",
    "end_portal_access",
    "request_access",
    "required_permission_for",
    "scope_queryset",
    "users_with_roles",
    "visible_roles",
]
