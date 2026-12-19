"""Implementação da porta ``TenantAccessPort`` (ADR-0024) usada por identity e platform."""

from __future__ import annotations

import uuid

from apps.access import services
from apps.access.catalog import sync_catalog
from apps.access.selectors import active_assignments, effective_access


class AccessPort:
    """Consultas de autorização no schema do tenant corrente."""

    def seed_tenant(self) -> None:
        sync_catalog()

    def grant_admin_role(self, user_id: uuid.UUID) -> None:
        if not active_assignments(user_id).filter(role__code="admin", unit_id__isnull=True).exists():
            services.assign_role(user_id=user_id, role_code="admin", unit_id=None, actor_id=None)

    def requires_mfa(self, user_id: uuid.UUID) -> bool:
        return effective_access(user_id, use_cache=False).requires_mfa

    def has_active_role(self, user_id: uuid.UUID) -> bool:
        return active_assignments(user_id).filter(role__is_hidden=False).exists()

    def is_admin(self, user_id: uuid.UUID) -> bool:
        return active_assignments(user_id).filter(role__code="admin").exists()

    def revoke_all_roles(self, user_id: uuid.UUID) -> None:
        services.revoke_all(user_id)
