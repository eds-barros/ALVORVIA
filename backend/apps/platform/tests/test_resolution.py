"""Resolução de tenant por domínio e ``X-Tenant`` (DT-09) e situação do tenant (RN-PLT-004)."""

from __future__ import annotations

from typing import Any

import pytest
from django.conf import settings

from apps.platform.models import Tenant
from conftest import tenant_host

pytestmark = pytest.mark.postgres

SESSION = "/api/v1/auth/session/"


def test_unknown_host_returns_404_problem(tenants: list[Any], api: Any) -> None:
    response = api.get(SESSION, HTTP_HOST="desconhecido.alvorvia.test")
    assert response.status_code == 404
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["code"] == "tenant_not_found"
    assert response.json()["request_id"] == response["X-Request-ID"]


def test_x_tenant_is_ignored_on_public_hosts(tenants: list[Any], api: Any) -> None:
    # No host de um tenant, X-Tenant de outro tenant não muda a resolução.
    alpha, beta = tenants
    response = api.post(
        "/api/v1/auth/login/",
        {"login": "x@example.com", "password": "x"},
        format="json",
        HTTP_HOST=tenant_host(alpha),
        HTTP_X_TENANT=beta.slug,
    )
    assert response.status_code == 401  # rota do tenant alpha, credencial inválida


def test_internal_host_resolves_by_header_or_public(tenants: list[Any], api: Any) -> None:
    alpha, _ = tenants
    invalid = api.get(SESSION, HTTP_HOST="api", HTTP_X_TENANT="Inválido!")
    assert invalid.status_code == 404
    missing = api.get(SESSION, HTTP_HOST="api", HTTP_X_TENANT="naoexiste")
    assert missing.status_code == 404
    # Sem cabeçalho: public (rotas do Console existem; as do tenant não).
    assert api.get("/api/v1/platform/me/", HTTP_HOST="api").status_code == 401
    assert api.get("/api/v1/access/me/", HTTP_HOST="api").status_code == 404
    assert api.get("/api/v1/access/me/", HTTP_HOST="api", HTTP_X_TENANT=alpha.slug).status_code == 401


@pytest.mark.parametrize("status", ["provisioning", "failed", "cancelled"])
def test_blocked_statuses(tenants: list[Any], api: Any, status: str) -> None:
    alpha, _ = tenants
    Tenant.objects.filter(id=alpha.id).update(status=status)
    response = api.get(SESSION, HTTP_HOST=tenant_host(alpha))
    assert response.status_code == 403
    assert response.json()["code"] == "tenant_unavailable"


def test_suspended_tenant_is_read_only_except_auth(tenants: list[Any], api: Any) -> None:
    alpha, _ = tenants
    tenant = Tenant.objects.get(id=alpha.id)
    tenant.status = Tenant.Status.SUSPENDED
    tenant.save()  # save() dispara a invalidação do cache de resolução
    write = api.post("/api/v1/access/roles/", {}, format="json", HTTP_HOST=tenant_host(alpha))
    assert write.status_code == 403 and write.json()["code"] == "tenant_suspended"
    login = api.post(
        "/api/v1/auth/login/", {"login": "x@example.com", "password": "x"}, format="json", HTTP_HOST=tenant_host(alpha)
    )
    assert login.status_code == 401  # autenticação continua disponível


def test_suspended_tenant_only_admin_can_enter(tenants: list[Any], make_member: Any, api: Any) -> None:
    from conftest import DEFAULT_PASSWORD

    alpha, _ = tenants
    teacher = make_member(alpha, roles=("teacher",))
    tenant = Tenant.objects.get(id=alpha.id)
    tenant.status = Tenant.Status.SUSPENDED
    tenant.save()
    response = api.post(
        "/api/v1/auth/login/",
        {"login": teacher.email, "password": DEFAULT_PASSWORD},
        format="json",
        HTTP_HOST=tenant_host(alpha),
    )
    assert response.status_code == 403 and response.json()["code"] == "tenant_suspended"


def test_console_host_is_public(tenants: list[Any], api: Any) -> None:
    response = api.get("/api/v1/platform/me/", HTTP_HOST=settings.ALVORVIA_CONSOLE_HOST)
    assert response.status_code == 401


def test_effective_modules_follow_plan_and_overrides(tenants: list[Any]) -> None:
    from apps.core.exceptions import DomainError
    from apps.platform.interfaces import enabled_modules, is_module_enabled
    from apps.platform.services.catalog import clear_tenant_module, set_plan_modules, set_tenant_module

    alpha, _ = tenants
    tenant = Tenant.objects.select_related("plan").get(id=alpha.id)
    set_plan_modules(tenant.plan, ["finance"])
    assert is_module_enabled(tenant, "finance")
    assert is_module_enabled(tenant, "core")  # núcleo sempre habilitado
    assert not is_module_enabled(tenant, "academic")
    set_tenant_module(tenant, "academic", enabled=True, reason="cortesia")
    set_tenant_module(tenant, "finance", enabled=False, reason="inadimplência")
    assert enabled_modules(tenant) >= {"academic", "core"}
    assert not is_module_enabled(tenant, "finance")
    clear_tenant_module(tenant, "finance")
    assert is_module_enabled(tenant, "finance")
    with pytest.raises(DomainError):
        set_tenant_module(tenant, "core", enabled=False, reason="x")


def test_tls_check_only_allows_registered_hosts(tenants: list[Any], api: Any) -> None:
    alpha, beta = tenants
    Tenant.objects.filter(id=beta.id).update(status="cancelled")

    def check(domain: str) -> int:
        return int(api.get("/internal/tls-check", {"domain": domain}, HTTP_HOST="api").status_code)

    assert check(settings.ALVORVIA_CONSOLE_HOST) == 200
    assert check(tenant_host(alpha)) == 200
    assert check(tenant_host(beta)) == 404
    assert check("desconhecido.alvorvia.test") == 404
    assert check("") == 404
    # Pelo endereço de uma escola, a consulta não existe.
    assert api.get("/internal/tls-check", {"domain": "x"}, HTTP_HOST=tenant_host(alpha)).status_code == 404
