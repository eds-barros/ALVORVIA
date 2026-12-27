"""Consulta e exportação da trilha (RF-AUD-004) e registro de autenticação (RF-AUD-003)."""

from __future__ import annotations

import csv
import io
from typing import Any

import pytest

from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres


def _admin_session(api: Any, tenant: Any, make_member: Any) -> str:
    user = make_member(tenant, roles=("admin",))
    secret = enable_mfa(user)
    host = tenant_host(tenant)
    body = api.post(
        "/api/v1/auth/login/", {"login": user.email, "password": DEFAULT_PASSWORD}, format="json", HTTP_HOST=host
    ).json()
    body = api.post(
        "/api/v1/auth/mfa/verify/",
        {"preauth_token": body["preauth_token"], "code": next_totp(secret)},
        format="json",
        HTTP_HOST=host,
    ).json()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    return host


def test_tenant_trail_lists_auth_events(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, beta = tenants
    host = _admin_session(api, alpha, make_member)
    api.post("/api/v1/auth/login/", {"login": "x@example.com", "password": "x"}, format="json", HTTP_HOST=host)
    body = api.get("/api/v1/audit/entries/", {"action": "login"}, HTTP_HOST=host).json()
    assert body["results"] and all(e["action"] == "login" for e in body["results"])
    failed = api.get("/api/v1/audit/entries/", {"action": "login_failed"}, HTTP_HOST=host).json()
    assert failed["results"]
    # Isolamento: o login no alpha não aparece na trilha do beta.
    from django_tenants.utils import schema_context

    from apps.audit.models import AuditEntry

    with schema_context(beta.schema_name):
        assert not AuditEntry.objects.filter(action="login").exists()


def test_invalid_period_is_rejected(tenants: list[Any], make_member: Any, api: Any) -> None:
    host = _admin_session(api, tenants[0], make_member)
    response = api.get("/api/v1/audit/entries/", {"from": "2020-01-01", "to": "2026-01-01"}, HTTP_HOST=host)
    assert response.status_code == 422 and response.json()["code"] == "invalid_period"


def test_csv_export_is_audited_and_neutralizes_formulas(tenants: list[Any], make_member: Any, api: Any) -> None:
    from django_tenants.utils import schema_context

    from apps.audit.interfaces import AuditAction, record
    from apps.audit.models import AuditEntry

    alpha, _ = tenants
    host = _admin_session(api, alpha, make_member)
    with schema_context(alpha.schema_name):
        record(AuditAction.UPDATE, entity_type="teste.Entidade", reason='=HYPERLINK("http://x")')
    response = api.get("/api/v1/audit/entries/export/", HTTP_HOST=host)
    assert response.status_code == 200
    content = b"".join(response.streaming_content).decode("utf-8").lstrip("﻿")
    rows = list(csv.reader(io.StringIO(content)))
    assert rows[0][0] == "occurred_at"
    assert any(cell.startswith("'=HYPERLINK") for row in rows for cell in row)
    with schema_context(alpha.schema_name):
        assert AuditEntry.objects.filter(action="export", entity_type="audit.AuditEntry").exists()


def test_teacher_cannot_read_trail(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    teacher = make_member(alpha, roles=("teacher",))
    body = api.post(
        "/api/v1/auth/login/",
        {"login": teacher.email, "password": DEFAULT_PASSWORD},
        format="json",
        HTTP_HOST=tenant_host(alpha),
    ).json()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    assert api.get("/api/v1/audit/entries/", HTTP_HOST=tenant_host(alpha)).status_code == 403


@pytest.mark.parametrize(
    "query",
    [
        "actor_id=nao-e-uuid",
        "entity_id=1",
        "from=2027-13-45",
        "to=2027-13-45",
        "to=0001-01-01",
        "from=2027-02-30T10:00:00",
    ],
)
@pytest.mark.parametrize("path", ["entries/", "entries/export/"])
def test_filtro_invalido_e_recusado(tenants: list[Any], make_member: Any, api: Any, path: str, query: str) -> None:
    host = _admin_session(api, tenants[0], make_member)
    response = api.get(f"/api/v1/audit/{path}?{query}", HTTP_HOST=host)
    assert (response.status_code, response.json()["code"]) == (422, "validation_error")
