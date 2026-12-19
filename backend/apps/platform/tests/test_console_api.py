"""API do Console da Plataforma (RF-PLT-001, 003, 004, 010) e trilha do public (DT-01)."""

from __future__ import annotations

from typing import Any

import pytest
from django.conf import settings
from django.contrib.auth.models import Group

from apps.identity.models import User
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres


def _console_login(api: Any, group: str | None) -> Any:
    staff = User.objects.create_user(
        f"{group or 'sem'}@alvorvia.test", DEFAULT_PASSWORD, display_name="Equipe", is_platform_staff=True
    )
    if group:
        staff.groups.add(Group.objects.get_or_create(name=group)[0])
    secret = enable_mfa(staff)
    host = settings.ALVORVIA_CONSOLE_HOST
    body = api.post(
        "/api/v1/auth/login/", {"login": staff.email, "password": DEFAULT_PASSWORD}, format="json", HTTP_HOST=host
    ).json()
    body = api.post(
        "/api/v1/auth/mfa/verify/",
        {"preauth_token": body["preauth_token"], "code": next_totp(secret)},
        format="json",
        HTTP_HOST=host,
    ).json()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    return staff


def test_superadmin_manages_tenants_modules_and_invoices(tenants: list[Any], api: Any) -> None:
    alpha, _ = tenants
    _console_login(api, "platform_superadmin")
    host = settings.ALVORVIA_CONSOLE_HOST
    me = api.get("/api/v1/platform/me/", HTTP_HOST=host).json()
    assert "platform.tenant.manage" in me["permissions"]

    listing = api.get("/api/v1/platform/tenants/", HTTP_HOST=host).json()
    assert {t["slug"] for t in listing["results"]} >= {alpha.slug}

    status = api.post(
        f"/api/v1/platform/tenants/{alpha.id}/status/",
        {"status": "suspended", "reason": "teste"},
        format="json",
        HTTP_HOST=host,
    )
    assert status.status_code == 200 and status.json()["status"] == "suspended"

    module = api.put(
        f"/api/v1/platform/tenants/{alpha.id}/modules/finance/",
        {"enabled": True, "reason": "cortesia"},
        format="json",
        HTTP_HOST=host,
    )
    assert module.status_code == 204
    modules = api.get(f"/api/v1/platform/tenants/{alpha.id}/modules/", HTTP_HOST=host).json()
    assert "finance" in modules["effective"]

    invoice = api.post(
        f"/api/v1/platform/tenants/{alpha.id}/invoices/",
        {
            "reference_month": "2026-12-15",
            "amount": "1500.00",
            "active_students_snapshot": 120,
            "due_date": "2027-01-10",
        },
        format="json",
        HTTP_HOST=host,
    )
    assert invoice.status_code == 201, invoice.content
    assert invoice.json()["reference_month"] == "2026-12-01"
    duplicate = api.post(
        f"/api/v1/platform/tenants/{alpha.id}/invoices/",
        {"reference_month": "2026-12-01", "amount": "1", "active_students_snapshot": 1, "due_date": "2027-01-10"},
        format="json",
        HTTP_HOST=host,
    )
    assert duplicate.status_code == 409
    paid = api.post(
        f"/api/v1/platform/tenants/{alpha.id}/invoices/{invoice.json()['id']}/status/",
        {"status": "paid"},
        format="json",
        HTTP_HOST=host,
    )
    assert paid.json()["status"] == "paid"

    trail = api.get("/api/v1/platform/audit/entries/", HTTP_HOST=host).json()
    assert {"update", "create"} <= {e["action"] for e in trail["results"]}


def test_support_role_cannot_manage(tenants: list[Any], api: Any) -> None:
    alpha, _ = tenants
    _console_login(api, "platform_support")
    host = settings.ALVORVIA_CONSOLE_HOST
    assert api.get("/api/v1/platform/tenants/", HTTP_HOST=host).status_code == 200
    response = api.post(
        f"/api/v1/platform/tenants/{alpha.id}/status/",
        {"status": "suspended", "reason": "x"},
        format="json",
        HTTP_HOST=host,
    )
    assert response.status_code == 403
    assert api.get("/api/v1/platform/audit/entries/", HTTP_HOST=host).status_code == 403


def test_tenant_token_cannot_reach_console(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha, roles=("teacher",))
    body = api.post(
        "/api/v1/auth/login/",
        {"login": user.email, "password": DEFAULT_PASSWORD},
        format="json",
        HTTP_HOST=tenant_host(alpha),
    ).json()
    response = api.get(
        "/api/v1/platform/tenants/",
        HTTP_HOST=settings.ALVORVIA_CONSOLE_HOST,
        HTTP_AUTHORIZATION=f"Bearer {body['access']}",
    )
    assert response.status_code == 401


def test_create_tenant_via_api_enqueues_provisioning(
    tenants: list[Any], api: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from apps.platform.services import tenants as tenant_services

    calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(tenant_services, "_enqueue_provisioning", lambda *args: calls.append(args))
    _console_login(api, "platform_superadmin")
    response = api.post(
        "/api/v1/platform/tenants/",
        {
            "slug": "epsilon",
            "display_name": "Escola Épsilon",
            "legal_name": "Mantenedora Épsilon",
            "cnpj": "11.222.333/0001-81",
            "plan": "teste",
            "contact_email": "c@e.test",
            "admin_email": "a@e.test",
            "admin_name": "Admin",
        },
        format="json",
        HTTP_HOST=settings.ALVORVIA_CONSOLE_HOST,
    )
    assert response.status_code == 202, response.content
    assert response.json()["status"] == "provisioning"
    assert response.json()["cnpj"] == "11222333000181"
