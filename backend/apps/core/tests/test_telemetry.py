"""Rastreamento e métricas (RNF-OBS-01/02, ADR-0026)."""

from __future__ import annotations

from typing import Any

import pytest
from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from apps.core import telemetry
from apps.core.logging import add_request_context
from apps.core.middleware import RequestContextMiddleware

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"


@pytest.fixture
def spans(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(telemetry.trace, "get_tracer", provider.get_tracer)
    return exporter


def test_desligado_sem_destino_configurado(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    assert telemetry.configure() is False
    assert telemetry.current_trace_id() == ""


def test_span_da_requisicao_nao_leva_dados_pessoais(spans: InMemorySpanExporter) -> None:
    seen: dict[str, Any] = {}

    def view(request: HttpRequest) -> HttpResponse:
        seen.update(add_request_context(None, "info", {}))
        return HttpResponse(status=201)

    request = RequestFactory().get(
        "/api/v1/people/",
        {"q": "Maria Silva"},
        HTTP_TRACEPARENT=f"00-{TRACE_ID}-00f067aa0ba902b7-01",
        HTTP_USER_AGENT="Navegador",
        REMOTE_ADDR="203.0.113.7",
    )
    request.resolver_match = type("M", (), {"route": "api/v1/people/"})()  # type: ignore[assignment]
    RequestContextMiddleware(view)(request)

    (span,) = spans.get_finished_spans()
    assert span.name == "GET api/v1/people/"
    assert set(span.attributes or {}) == {
        "http.request.method",
        "http.route",
        "http.response.status_code",
        "alvorvia.tenant",
    }
    assert (span.attributes or {})["http.response.status_code"] == 201
    for private in ("Maria", "Navegador", "203.0.113.7"):
        assert private not in span.to_json()
    # O rastreamento de quem chamou continua, e o log da requisição aponta para ele.
    assert format(span.context.trace_id, "032x") == TRACE_ID
    assert seen["trace_id"] == TRACE_ID


def test_excecao_marca_erro_sem_copiar_a_mensagem(spans: InMemorySpanExporter) -> None:
    def view(request: HttpRequest) -> HttpResponse:
        raise RuntimeError("CPF 123.456.789-09")

    with pytest.raises(RuntimeError):
        RequestContextMiddleware(view)(RequestFactory().get("/"))
    (span,) = spans.get_finished_spans()
    assert not span.status.is_ok
    assert "123.456" not in span.to_json()


def test_celery_nao_troca_os_logs_json_pelo_formato_dele() -> None:
    """Sem ouvinte neste sinal, o worker perde o JSON e a máscara de dados pessoais."""
    from celery.signals import setup_logging

    import config.celery  # noqa: F401

    assert setup_logging.has_listeners()


def test_log_de_erro_do_django_nao_leva_a_busca_digitada() -> None:
    import logging

    from django.conf import settings
    from structlog.stdlib import ProcessorFormatter

    from apps.core import logging as core_logging

    assert settings.LOGGING["formatters"]["json"]["foreign_pre_chain"].endswith("FOREIGN_PRE_CHAIN")
    formatter = ProcessorFormatter(
        processors=core_logging.FORMATTER_PROCESSORS, foreign_pre_chain=core_logging.FOREIGN_PRE_CHAIN
    )
    record = logging.LogRecord("django.request", logging.WARNING, "", 0, "Unauthorized: /api/", None, None)
    record.request = RequestFactory().get("/api/", {"q": "MariaSilva"})
    record.other = ValueError("CPF 123.456.789-09")
    line = formatter.format(record)
    assert "Unauthorized: /api/" in line
    assert "MariaSilva" not in line
    assert "123.456" not in line
