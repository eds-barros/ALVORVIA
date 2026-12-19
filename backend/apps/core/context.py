"""Contexto da requisição ou tarefa corrente (ator, correlação, origem).

Usa ``contextvars`` para funcionar igualmente em threads, tarefas Celery e código assíncrono.
Os services leem o ator daqui para preencher ``created_by``/``updated_by`` e a auditoria.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass, field, replace


@dataclass(frozen=True, slots=True)
class RequestContext:
    """Dados de rastreabilidade da operação corrente."""

    request_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    correlation_id: str = ""
    actor_id: uuid.UUID | None = None
    actor_type: str = "system"
    active_role: str = ""
    ip_address: str | None = None
    user_agent: str = ""


_current: ContextVar[RequestContext | None] = ContextVar("alvorvia_request_context", default=None)


def get_context() -> RequestContext:
    """Retorna o contexto corrente; fora de requisição, um contexto de sistema."""
    ctx = _current.get()
    return ctx if ctx is not None else RequestContext()


def set_context(ctx: RequestContext) -> Token[RequestContext | None]:
    """Define o contexto corrente e devolve o token para restauração."""
    return _current.set(ctx)


def reset_context(token: Token[RequestContext | None]) -> None:
    """Restaura o contexto anterior."""
    _current.reset(token)


@contextmanager
def bound_context(**changes: object) -> Iterator[RequestContext]:
    """Executa um bloco com campos do contexto alterados (ex.: ator de uma tarefa)."""
    ctx = replace(get_context(), **changes)  # type: ignore[arg-type]
    token = set_context(ctx)
    try:
        yield ctx
    finally:
        reset_context(token)


def current_actor_id() -> uuid.UUID | None:
    """Identificador do usuário que executa a operação, se houver."""
    return get_context().actor_id
