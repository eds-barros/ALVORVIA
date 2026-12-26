"""Identificação do tenant do schema corrente."""

from __future__ import annotations

import uuid

from django.db import connection
from django_tenants.utils import get_tenant_model


def current_tenant_id() -> uuid.UUID:
    """Tenant do schema corrente (``schema_context`` usa um tenant sem ``id``: busca pelo schema)."""
    tenant = connection.tenant  # type: ignore[attr-defined]
    tenant_id = getattr(tenant, "id", None)
    if tenant_id is None:
        tenant_id = get_tenant_model().objects.values_list("id", flat=True).get(schema_name=connection.schema_name)  # type: ignore[attr-defined]
    return uuid.UUID(str(tenant_id))
