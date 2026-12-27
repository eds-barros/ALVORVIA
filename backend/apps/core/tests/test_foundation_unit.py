"""Testes unitários da fundação que não usam banco."""

from __future__ import annotations

import dataclasses
import json
import uuid
from datetime import date
from decimal import Decimal
from typing import Any, ClassVar

import pytest
from django.core.management import call_command
from django.db import models
from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory
from django.test.utils import isolate_apps
from rest_framework import exceptions

from apps.core.api.exceptions import problem_exception_handler
from apps.core.checks import check_personal_data_classification, classification_errors
from apps.core.context import bound_context, get_context
from apps.core.data_classification import DataClass
from apps.core.events import DomainEvent, publish
from apps.core.events.publisher import OutsideTransactionError
from apps.core.events.registry import clear_registry, get_handler, handler_name, handlers_for, on_event
from apps.core.exceptions import DomainError
from apps.core.logging import REDACTED, redact_pii
from apps.core.middleware import HealthCheckMiddleware, RequestContextMiddleware, RequestHardeningMiddleware
from apps.core.models import BaseModel, new_uuid

# ------------------------------------------------------------------ UUIDv7


def test_new_uuid_is_version_7_and_time_ordered() -> None:
    ids = [new_uuid() for _ in range(50)]
    assert all(i.version == 7 for i in ids)
    assert ids == sorted(ids)


# ------------------------------------------------------------------ classificação LGPD (core.E001/E002)


@isolate_apps("apps.core")
def test_classification_check_reports_missing_and_unknown_fields() -> None:
    class Sample(BaseModel):
        name = models.CharField(max_length=10)
        birth_date = models.DateField()

        PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {"name": DataClass.PERSONAL, "ghost": DataClass.PERSONAL}

        class Meta:
            app_label = "core"

    errors = classification_errors(Sample)
    ids = {e.id for e in errors}
    assert ids == {"core.E001", "core.E002"}
    assert "birth_date" in errors[0].msg


@isolate_apps("apps.core")
def test_model_without_personal_data_needs_no_classification() -> None:
    class Catalog(BaseModel):
        code = models.CharField(max_length=10)

        class Meta:
            app_label = "core"

    assert classification_errors(Catalog) == []


def test_project_models_are_fully_classified() -> None:
    assert check_personal_data_classification() == []


# ------------------------------------------------------------------ eventos de domínio


@dataclasses.dataclass(frozen=True, kw_only=True)
class SampleHappened(DomainEvent):
    event_type: ClassVar[str] = "SampleHappened"
    aggregate_type: ClassVar[str] = "core.Sample"
    amount: Decimal
    student_id: uuid.UUID
    due: date


def test_event_payload_is_json_serializable_without_aggregate_id() -> None:
    student = uuid.uuid4()
    event = SampleHappened(
        aggregate_id=uuid.uuid4(), amount=Decimal("833.33"), student_id=student, due=date(2028, 1, 10)
    )
    payload = event.payload()
    assert payload == {"amount": "833.33", "student_id": str(student), "due": "2028-01-10"}
    json.dumps(payload)


def test_publish_outside_transaction_is_rejected() -> None:
    event = SampleHappened(aggregate_id=uuid.uuid4(), amount=Decimal(1), student_id=uuid.uuid4(), due=date(2028, 1, 10))
    with pytest.raises(OutsideTransactionError):
        publish(event)


def test_handler_registry() -> None:
    clear_registry()

    @on_event("SampleHappened")
    def handle(event: Any) -> None:
        return None

    name = handler_name(handle)
    assert list(handlers_for("SampleHappened")) == [name]
    assert get_handler(name) is handle
    assert handlers_for("Other") == {}
    clear_registry()


# ------------------------------------------------------------------ logs


def test_log_redaction_masks_keys_cpf_and_email() -> None:
    event = redact_pii(
        None,
        "info",
        {
            "event": "login para maria.souza@example.com com CPF 123.456.789-09",
            "password": "hunter2",
            "payload": {"access_token": "abc", "nested": ["cpf 12345678909"]},
            "student_id": "8b3e",
        },
    )
    assert event["password"] == REDACTED
    assert event["payload"]["access_token"] == REDACTED
    assert "maria.souza" not in event["event"]
    assert "m***@example.com" in event["event"]
    assert "123.456.789-09" not in event["event"]
    assert event["payload"]["nested"] == ["cpf ***.***.***-**"]
    assert event["student_id"] == "8b3e"


# ------------------------------------------------------------------ contexto e middlewares


def _ok(request: HttpRequest) -> HttpResponse:
    return HttpResponse(get_context().request_id)


def test_request_context_middleware_propagates_safe_request_id() -> None:
    middleware = RequestContextMiddleware(_ok)
    response = middleware(RequestFactory().get("/", HTTP_X_REQUEST_ID="abc-123"))
    assert response["X-Request-ID"] == "abc-123"
    assert response.content == b"abc-123"

    response = middleware(RequestFactory().get("/", HTTP_X_REQUEST_ID="<script>"))
    assert response["X-Request-ID"] != "<script>"
    assert len(response["X-Request-ID"]) == 32


def test_bound_context_restores_previous_actor() -> None:
    actor = uuid.uuid4()
    with bound_context(actor_id=actor, actor_type="user"):
        assert get_context().actor_id == actor
    assert get_context().actor_id is None


@pytest.mark.parametrize("url", ["/api/v1/people/?q=%00", "/api/v1/people/%00/"])
def test_caractere_nulo_no_endereco_e_recusado(url: str) -> None:
    def fail(request: HttpRequest) -> HttpResponse:
        raise AssertionError("não deveria chegar à consulta")

    response = RequestHardeningMiddleware(fail)(RequestFactory().get(url))
    assert response.status_code == 400
    assert json.loads(response.content)["code"] == "validation_error"


def test_resposta_da_api_nao_fica_em_cache() -> None:
    def cached(request: HttpRequest) -> HttpResponse:
        return HttpResponse(headers={"Cache-Control": "public, max-age=60"})

    plain = RequestHardeningMiddleware(lambda _: HttpResponse())
    assert plain(RequestFactory().get("/api/v1/people/"))["Cache-Control"] == "no-store"
    assert "Cache-Control" not in plain(RequestFactory().get("/healthz"))
    own = RequestHardeningMiddleware(cached)(RequestFactory().get("/api/v1/branding/"))
    assert own["Cache-Control"] == "public, max-age=60"


def test_healthz_answers_before_tenant_resolution() -> None:
    def fail(request: HttpRequest) -> HttpResponse:
        raise AssertionError("não deveria chegar à resolução de tenant")

    response = HealthCheckMiddleware(fail)(RequestFactory().get("/healthz", HTTP_HOST="10.0.0.1"))
    assert response.status_code == 200
    assert json.loads(response.content) == {"status": "ok"}


# ------------------------------------------------------------------ formato de erro da API


def test_domain_error_becomes_problem_response() -> None:
    response = problem_exception_handler(DomainError("Turma sem vagas.", code="class_group_full"), {})
    assert response is not None
    assert response.status_code == 422
    assert response.data["code"] == "class_group_full"
    assert response.data["type"].endswith("/class_group_full")
    assert "request_id" in response.data


def test_validation_error_keeps_field_errors() -> None:
    response = problem_exception_handler(exceptions.ValidationError({"cpf": ["CPF inválido."]}), {})
    assert response is not None
    assert response.status_code == 400
    assert response.data["code"] == "validation_error"
    assert response.data["errors"] == {"cpf": ["CPF inválido."]}


def test_not_authenticated_maps_to_stable_code() -> None:
    response = problem_exception_handler(exceptions.NotAuthenticated(), {})
    assert response is not None
    assert response.status_code == 401
    assert response.data["code"] == "not_authenticated"


# ------------------------------------------------------------------ dicionário de dados (ADR-0016)


def test_data_dictionary_is_up_to_date() -> None:
    call_command("generate_data_dictionary", "--check")


class _LogSpy:
    """Substitui o logger do middleware (o structlog fixa o logger no primeiro uso)."""

    def __init__(self) -> None:
        self.entries: list[dict[str, object]] = []

    def info(self, event: str, **fields: object) -> None:
        self.entries.append({"event": event, **fields})


def test_request_context_middleware_logs_route_status_and_duration(monkeypatch: pytest.MonkeyPatch) -> None:
    spy = _LogSpy()
    monkeypatch.setattr("apps.core.middleware._access_log", spy)
    RequestContextMiddleware(_ok)(RequestFactory().get("/x/123/", HTTP_X_REQUEST_ID="req-1"))
    (entry,) = spy.entries
    assert entry["event"] == "http_request"
    assert entry["method"] == "GET"
    assert entry["route"] == "unmatched"
    assert entry["status"] == 200
    assert isinstance(entry["duration_ms"], float)
    assert entry["duration_ms"] >= 0


def test_request_context_middleware_logs_500_when_view_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    spy = _LogSpy()
    monkeypatch.setattr("apps.core.middleware._access_log", spy)

    def boom(request: HttpRequest) -> HttpResponse:
        raise RuntimeError("falha")

    with pytest.raises(RuntimeError):
        RequestContextMiddleware(boom)(RequestFactory().get("/"))
    assert spy.entries[0]["status"] == 500


def test_route_of_uses_pattern_not_concrete_path() -> None:
    from apps.core.middleware import route_of

    request = RequestFactory().get("/api/v1/access/users/abc/")
    request.resolver_match = type("M", (), {"route": "api/v1/access/users/<uuid:pk>/"})()  # type: ignore[assignment]
    assert route_of(request) == "api/v1/access/users/<uuid:pk>/"


def test_log_redaction_masks_secrets_in_urls() -> None:
    link = "http://alfa.alvorvia.localhost:3010/redefinir-senha?uid=MDFh&token=abc-123:xyz&next=/app"
    event = redact_pii(None, "info", {"event": "args", "data": {"args": f"['invitation', {{'link': '{link}'}}]"}})
    text = event["data"]["args"]
    assert "abc-123" not in text and "MDFh" not in text
    assert f"uid={REDACTED}&token={REDACTED}&next=/app" in text
