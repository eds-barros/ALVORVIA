"""Acesso tipado aos atributos que middlewares e autenticação acrescentam à requisição."""

from __future__ import annotations

import uuid
from typing import Any

from apps.core.exceptions import AuthenticationFailedError


def tenant_of(request: Any) -> Any:
    """Tenant resolvido pelo middleware (``request.tenant``)."""
    return request.tenant


def user_of(request: Any) -> Any:
    """Usuário autenticado (as views exigem ``IsAuthenticated`` antes de chamar)."""
    return request.user


def actor_id(request: Any) -> uuid.UUID:
    """Identificador do usuário autenticado."""
    value = getattr(request.user, "id", None)
    if not isinstance(value, uuid.UUID):
        raise AuthenticationFailedError("Autenticação necessária.", code="not_authenticated")
    return value
