"""Métricas e rastreamento com OpenTelemetry (ADR-0026).

Só liga quando ``OTEL_EXPORTER_OTLP_ENDPOINT`` existe. Sem ele, a API do OpenTelemetry não faz nada, e o restante do
código não precisa saber. Amostragem, nome do serviço e destino vêm das variáveis padrão ``OTEL_*``.

O span da requisição é criado aqui, e não pela instrumentação pronta do Django: ela grava a URL completa, com a busca
digitada, e o IP do cliente. Aqui entram só método, padrão da rota, situação e schema.
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass

from opentelemetry import metrics, propagate, trace
from opentelemetry.trace import Span, SpanKind, Status, StatusCode

#: Limites do histograma em segundos; 0,3 e 0,8 são as metas do RNF-DES-01.
LATENCY_BUCKETS = (0.05, 0.1, 0.2, 0.3, 0.5, 0.8, 1.5, 3, 10)
SERVER_ERROR = 500

# Criados antes do ``configure``: são intermediários que passam a gravar quando o exportador é ligado.
_meter = metrics.get_meter("alvorvia")
_duration = _meter.create_histogram(
    "http.server.request.duration", unit="s", explicit_bucket_boundaries_advisory=LATENCY_BUCKETS
)
_health = _meter.create_gauge("alvorvia.health")


def enabled() -> bool:
    return bool(os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"))


def configure() -> bool:
    """Liga os exportadores. Chamar uma vez por processo, depois do ``fork`` (gunicorn e Celery)."""
    if not enabled():
        return False
    from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.celery import CeleryInstrumentor
    from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    tracer_provider = TracerProvider()
    tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(tracer_provider)
    metrics.set_meter_provider(MeterProvider(metric_readers=[PeriodicExportingMetricReader(OTLPMetricExporter())]))
    CeleryInstrumentor().instrument()  # type: ignore[no-untyped-call]
    # O SQL vai com marcadores no lugar dos valores: nenhum dado pessoal segue no span.
    PsycopgInstrumentor().instrument()
    return True


@dataclass(slots=True)
class RequestTrace:
    """Preenchido durante a requisição e lido ao encerrar o span."""

    route: str = "unmatched"
    status: int = SERVER_ERROR


@contextmanager
def http_span(method: str, headers: Mapping[str, str]) -> Iterator[RequestTrace]:
    """Span do servidor. Continua o rastreamento de quem chamou (``traceparent``)."""
    result = RequestTrace()
    parent = propagate.extract({k.lower(): v for k, v in headers.items()})
    with trace.get_tracer("alvorvia").start_as_current_span(
        method, context=parent, kind=SpanKind.SERVER, record_exception=False, set_status_on_exception=False
    ) as span:
        try:
            yield result
        finally:
            _finish(span, method, result)


def _finish(span: Span, method: str, result: RequestTrace) -> None:
    from django.db import connection

    span.update_name(f"{method} {result.route}")
    span.set_attributes(
        {
            "http.request.method": method, "http.route": result.route, "http.response.status_code": result.status,
            "alvorvia.tenant": str(getattr(connection, "schema_name", "") or ""),
        }
    )  # fmt: skip
    if result.status >= SERVER_ERROR:
        span.set_status(Status(StatusCode.ERROR))


def record_request(method: str, route: str, status: int, seconds: float) -> None:
    """Latência e situação por rota. O tenant não entra: multiplicaria as séries pelo número de escolas."""
    _duration.record(seconds, {"http.request.method": method, "http.route": route, "http.response.status_code": status})


def record_health(values: Mapping[str, int]) -> None:
    for name, value in values.items():
        _health.set(value, {"check": name})


def current_trace_id() -> str:
    """Identificador do rastreamento em andamento, para os logs; vazio quando não há."""
    context = trace.get_current_span().get_span_context()
    return trace.format_trace_id(context.trace_id) if context.is_valid else ""
