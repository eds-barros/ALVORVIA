"""Logs estruturados em JSON com mascaramento de dados pessoais (RNF de observabilidade e LGPD).

Regras:
- nenhum log contém senha, token, segredo, credencial ou CPF em claro;
- todo log carrega ``request_id``/``correlation_id``, ator e schema do tenant, quando houver.
"""

from __future__ import annotations

import re
from collections.abc import MutableMapping
from typing import Any

import structlog
from structlog.typing import Processor

#: Chaves cujo valor é sempre substituído (comparação sem diferenciar maiúsculas, por substring).
REDACTED_KEY_PARTS: tuple[str, ...] = (
    "password",
    "senha",
    "secret",
    "token",
    "authorization",
    "cookie",
    "credential",
    "totp",
    "cpf",
    "api_key",
    "apikey",
    "private_key",
    "encrypted",
)
REDACTED = "[REDACTED]"
_MAX_DEPTH = 5
_CPF_PATTERN = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
_EMAIL_PATTERN = re.compile(r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
#: Parâmetros de URL que carregam credencial (convite, redefinição de senha, assinaturas).
_URL_SECRET_PATTERN = re.compile(
    r"([?&](?:token|uid|code|key|secret|signature|sig|access|refresh)=)[^&\s'\"<>)\]]+",
    re.IGNORECASE,
)


def _mask_text(text: str) -> str:
    text = _URL_SECRET_PATTERN.sub(rf"\1{REDACTED}", text)
    text = _CPF_PATTERN.sub("***.***.***-**", text)
    return _EMAIL_PATTERN.sub(r"\1***@\2", text)


def _redact(value: Any, depth: int = 0) -> Any:
    if depth > _MAX_DEPTH:
        return value
    if isinstance(value, dict):
        return {
            k: REDACTED if any(p in str(k).lower() for p in REDACTED_KEY_PARTS) else _redact(v, depth + 1)
            for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return [_redact(v, depth + 1) for v in value]
    if isinstance(value, str):
        return _mask_text(value)
    if value is None or isinstance(value, bool | int | float):
        return value
    # Outros objetos vão ao JSON pelo ``repr``: mascarar antes, ou o conteúdo deles escaparia das regras.
    return _mask_text(repr(value))


def redact_pii(_: Any, __: str, event_dict: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    """Processor do structlog que mascara chaves sensíveis, CPF e e-mail em qualquer campo."""
    return {
        key: value  # ``_record`` e afins são do structlog e saem antes do JSON
        if key.startswith("_")
        else (REDACTED if any(p in key.lower() for p in REDACTED_KEY_PARTS) else _redact(value))
        for key, value in event_dict.items()
    }


def drop_request(_: Any, __: str, event_dict: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    """Tira a requisição que o Django anexa a erros 4xx e 5xx: ela traz a URL com a busca digitada (nomes)."""
    event_dict.pop("request", None)
    return event_dict


def add_request_context(_: Any, __: str, event_dict: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    """Acrescenta request_id, correlation_id, ator e schema do tenant."""
    from apps.core.context import get_context
    from apps.core.telemetry import current_trace_id

    ctx = get_context()
    event_dict.setdefault("request_id", ctx.request_id)
    if ctx.correlation_id:
        event_dict.setdefault("correlation_id", ctx.correlation_id)
    if ctx.actor_id:
        event_dict.setdefault("actor_id", str(ctx.actor_id))
    if trace_id := current_trace_id():
        event_dict.setdefault("trace_id", trace_id)
    try:
        from django.db import connection

        event_dict.setdefault("tenant_schema", getattr(connection, "schema_name", None))
    except Exception:  # noqa: S110  (log nunca pode falhar por falta de conexão)
        pass
    return event_dict


SHARED_PROCESSORS: list[Processor] = [
    structlog.contextvars.merge_contextvars,
    structlog.stdlib.add_log_level,
    structlog.stdlib.add_logger_name,
    structlog.processors.TimeStamper(fmt="iso", utc=True),
    add_request_context,
    structlog.processors.format_exc_info,
    redact_pii,
]

#: Usado pelo ``ProcessorFormatter`` para registros do ``logging`` padrão (Django, Celery).
FOREIGN_PRE_CHAIN: list[Processor] = [structlog.stdlib.ExtraAdder(), drop_request, *SHARED_PROCESSORS]

FORMATTER_PROCESSORS: list[Processor] = [
    structlog.stdlib.ProcessorFormatter.remove_processors_meta,
    structlog.processors.JSONRenderer(ensure_ascii=False),
]


def configure_structlog() -> None:
    """Configura o structlog para entregar eventos ao ``logging`` padrão (formatação JSON única)."""
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *SHARED_PROCESSORS,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
