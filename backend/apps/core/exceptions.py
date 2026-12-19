"""Erros de domínio com código estável (convenções de API, estrutura-apps §6)."""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Violação de regra de negócio. Mapeada para HTTP 422 pela API."""

    status_code = 422
    default_code = "domain_error"

    def __init__(self, detail: str, *, code: str | None = None, errors: dict[str, Any] | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.code = code or self.default_code
        self.errors = errors or {}


class ConflictError(DomainError):
    """Estado concorrente ou duplicidade. HTTP 409."""

    status_code = 409
    default_code = "conflict"


class NotFoundError(DomainError):
    """Recurso inexistente no escopo do tenant. HTTP 404."""

    status_code = 404
    default_code = "not_found"


class AuthenticationFailedError(DomainError):
    """Credencial ausente, inválida ou expirada. HTTP 401."""

    status_code = 401
    default_code = "authentication_failed"


class PermissionDeniedError(DomainError):
    """Ator autenticado sem permissão para a operação. HTTP 403."""

    status_code = 403
    default_code = "permission_denied"


class RateLimitedError(DomainError):
    """Limite de tentativas excedido. HTTP 429."""

    status_code = 429
    default_code = "rate_limited"
