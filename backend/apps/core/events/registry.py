"""Registro de handlers de eventos de domínio."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apps.core.models import OutboxEvent

EventHandler = Callable[["OutboxEvent"], None]

_registry: dict[str, dict[str, EventHandler]] = defaultdict(dict)


def handler_name(func: EventHandler) -> str:
    """Nome estável do handler, gravado no inbox para idempotência."""
    return f"{func.__module__}.{func.__qualname__}"


def on_event(event_type: str) -> Callable[[EventHandler], EventHandler]:
    """Registra a função decorada como handler de ``event_type``.

    O handler deve ser idempotente em relação ao seu próprio efeito; a infraestrutura garante
    que ele seja executado no máximo uma vez com sucesso por evento (inbox).
    """

    def decorator(func: EventHandler) -> EventHandler:
        _registry[event_type][handler_name(func)] = func
        return func

    return decorator


def handlers_for(event_type: str) -> dict[str, EventHandler]:
    """Handlers registrados para um tipo de evento, por nome."""
    return dict(_registry.get(event_type, {}))


def get_handler(name: str) -> EventHandler | None:
    """Localiza um handler pelo nome em qualquer tipo de evento."""
    for handlers in _registry.values():
        if name in handlers:
            return handlers[name]
    return None


def clear_registry() -> None:
    """Remove todos os handlers (uso exclusivo em testes)."""
    _registry.clear()
