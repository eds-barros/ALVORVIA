"""Middlewares da fundação."""

from __future__ import annotations

import re
import time
import uuid
from collections.abc import Callable

import structlog
from django.conf import settings
from django.http import HttpRequest, HttpResponse

from apps.core import telemetry
from apps.core.api.exceptions import problem_json_response
from apps.core.api.health import healthz, readyz
from apps.core.context import RequestContext, reset_context, set_context

_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_access_log = structlog.get_logger("alvorvia.http")


def route_of(request: HttpRequest) -> str:
    """Padrão da rota (``api/v1/access/users/<uuid:pk>/``), nunca o caminho concreto.

    O padrão não carrega identificadores nem dados pessoais e tem cardinalidade baixa, o que
    permite agregar latência e erros por rota nos logs (DT-03).
    """
    match = getattr(request, "resolver_match", None)
    return str(match.route) if match is not None and match.route else "unmatched"


def client_ip(request: HttpRequest) -> str | None:
    """IP do cliente considerando apenas os proxies confiáveis (``TRUSTED_PROXY_COUNT``).

    Cada proxy confiável (ALB, BFF) acrescenta um endereço ao **fim** do ``X-Forwarded-For``;
    os primeiros itens vêm do cliente e podem ser forjados. Com N proxies confiáveis, o IP do
    cliente é o N-ésimo a partir do fim — a mesma regra do ``NUM_PROXIES`` do DRF, usada no
    rate limiting. Sem proxy confiável, vale ``REMOTE_ADDR``.
    """
    trusted: int = settings.TRUSTED_PROXY_COUNT
    forwarded: str = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if trusted > 0 and forwarded:
        addresses = [a.strip() for a in forwarded.split(",") if a.strip()]
        if addresses:
            return addresses[-min(trusted, len(addresses))]
    remote: str | None = request.META.get("REMOTE_ADDR")
    return remote or None


class RequestContextMiddleware:
    """Cria o contexto de rastreabilidade da requisição e devolve ``X-Request-ID``.

    O ator autenticado é preenchido pela autenticação (C1B). Ao final, registra uma linha de
    log por requisição (``http_request``: método, rota, status e duração), lida pelos alarmes, e as
    mesmas medidas no OpenTelemetry, quando ligado (ADR-0026).
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex
        correlation = request.headers.get("X-Correlation-ID", "")
        ctx = RequestContext(
            request_id=request_id,
            correlation_id=correlation if _SAFE_ID.match(correlation) else request_id,
            actor_type="anonymous",
            ip_address=client_ip(request),
            user_agent=request.headers.get("User-Agent", "")[:300],
        )
        token = set_context(ctx)
        started = time.perf_counter()
        method = request.method or ""
        try:
            with telemetry.http_span(method, request.headers) as trace:
                try:
                    response = self.get_response(request)
                    trace.status = response.status_code
                finally:
                    trace.route = route_of(request)
                    elapsed = time.perf_counter() - started
                    _access_log.info(
                        "http_request",
                        method=method,
                        route=trace.route,
                        status=trace.status,
                        duration_ms=round(elapsed * 1000, 1),
                    )
                    telemetry.record_request(method, trace.route, trace.status, elapsed)
        finally:
            reset_context(token)
        response["X-Request-ID"] = request_id
        return response


class RequestHardeningMiddleware:
    """Recusa o caractere nulo no endereço e impede que respostas da API fiquem em cache.

    O PostgreSQL não aceita o caractere nulo em texto: sem esta recusa, um filtro com ``%00`` viraria erro 500. O BFF
    já manda ``no-store`` ao navegador; aqui vale para quem falar direto com a API.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if "\x00" in request.path or "%00" in request.META.get("QUERY_STRING", ""):
            return problem_json_response("validation_error", "Endereço inválido.", 400)
        response = self.get_response(request)
        if request.path.startswith("/api/") and "Cache-Control" not in response:
            response["Cache-Control"] = "no-store"
        return response


class HealthCheckMiddleware:
    """Atende ``/healthz`` e ``/readyz`` antes da resolução de tenant (o ALB chama pelo IP)."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.path == "/healthz":
            return healthz(request)
        if request.path == "/readyz":
            return readyz(request)
        return self.get_response(request)
