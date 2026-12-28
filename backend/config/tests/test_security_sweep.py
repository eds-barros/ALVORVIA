"""Varredura de acesso em todas as rotas da API (RNF-SEG-03, ASVS V8, docs/seguranca/verificacao-asvs.md).

Percorre as rotas registradas, e não o contrato, para alcançar também o que não foi documentado. Uma rota nova sem
proteção reprova aqui; uma exceção precisa entrar na lista correspondente, com revisão.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from django.urls import URLPattern, URLResolver, get_resolver

from conftest import DEFAULT_PASSWORD, tenant_host

pytestmark = pytest.mark.postgres

TENANT, PUBLIC = "config.urls_tenant", "config.urls_public"
METHODS = ("get", "post", "put", "patch", "delete")
A = "api/v1/"


def _routes(text: str) -> set[str]:
    """``get,put rota`` por linha, no formato ``método rota``; linhas com ``#`` explicam o grupo."""
    lines = [line.split() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
    return {f"{method} {A}{route}" for methods, route in lines for method in methods.split(",")}


#: Só respondem sem sessão: exigem o código temporário do login e recusam (401) uma sessão comum.
MFA_ENROLLMENT = _routes("""
    post auth/mfa/setup/
    post auth/mfa/confirm/
""")
#: Rotas que respondem sem login.
ANONYMOUS = MFA_ENROLLMENT | _routes("""
    # Entrada, recuperação de senha e convite: limitadas por taxa, resposta igual para conta inexistente
    post auth/login/
    post auth/mfa/verify/
    post auth/select-tenant/
    post auth/refresh/
    post auth/password/forgot/
    post auth/password/reset/
    post auth/invitations/accept/
    # Nome, cor e logotipo da escola na tela de login
    get institution/branding/
    get institution/branding/logo/
    # Pré-matrícula online: formulário público; o protocolo e o código dão acesso só à própria ficha
    get enrollment/public/offer/
    post enrollment/public/pre-enrollments/
    post enrollment/public/pre-enrollments/lookup/
    post enrollment/public/pre-enrollments/documents/
    post enrollment/public/pre-enrollments/submit/
    # Avisos dos provedores: autenticados pelo segredo do endereço e pela assinatura
    post webhooks/payments/<slug:provider>/<str:token>/
    post webhooks/<slug:provider>/<str:token>/
""")
#: Rotas que não declaram permissão: cada uma confere a autorização por dentro, com teste no próprio módulo.
SELF_CHECKED = _routes("""
    # A própria conta
    get access/me/
    get auth/session/
    post auth/logout/
    post auth/logout-all/
    post auth/password/change/
    get communication/inbox/
    get communication/inbox/summary/
    post communication/inbox/<uuid:announcement_id>/read/
    post communication/inbox/<uuid:announcement_id>/acknowledge/
    get,put communication/preferences/
    get communication/push/config/
    post,delete communication/push/subscriptions/
    # Diário: turma do professor ou permissão de acompanhamento na unidade
    get curriculum/my-sections/
    put,delete academic/assessments/<uuid:assessment_id>/
    get academic/exams/
    get,put,delete academic/lessons/<uuid:lesson_id>/
    put academic/lessons/<uuid:lesson_id>/attendance/
    get academic/sections/<uuid:section_id>/
    post academic/sections/<uuid:section_id>/assessments/
    post academic/sections/<uuid:section_id>/closing/
    get,put academic/sections/<uuid:section_id>/final-recovery/
    get,put academic/sections/<uuid:section_id>/grades/
    post academic/sections/<uuid:section_id>/lessons/
    post academic/sections/<uuid:section_id>/reopening/
    # Portal: vínculo familiar da pessoa da sessão
    get portal/context/
    get portal/students/<uuid:student_id>/
    get academic/portal/students/<uuid:student_id>/exams/
    get academic/portal/students/<uuid:student_id>/frequency/
    get academic/portal/students/<uuid:student_id>/report-cards/
    get academic/portal/students/<uuid:student_id>/report-cards/<uuid:enrollment_id>/
    get academic/portal/students/<uuid:student_id>/summary/
    get,post enrollment/portal/re-enrollments/
    post enrollment/portal/re-enrollments/<uuid:enrollment_id>/contract/
    post enrollment/portal/re-enrollments/<uuid:enrollment_id>/documents/<uuid:requirement_id>/
    get finance/portal/installments/<uuid:installment_id>/
    post finance/portal/installments/<uuid:installment_id>/charge/
    get finance/portal/students/<uuid:student_id>/installments/
    get people/portal/
    get people/portal/<uuid:person_id>/
    put people/portal/<uuid:person_id>/address/
    put people/portal/<uuid:person_id>/contacts/
    put people/portal/<uuid:person_id>/emergency-contacts/
    post people/portal/<uuid:person_id>/changes/
    post people/portal/changes/<uuid:request_id>/cancel/
    get people/portal/address-lookup/<str:postal_code>/
    get pedagogical/portal/students/<uuid:student_id>/occurrences/
    post pedagogical/portal/occurrences/<uuid:occurrence_id>/acknowledge/
    get scheduling/portal/students/<uuid:student_id>/
    get privacy/portal/
    post privacy/portal/consents/
    post privacy/portal/consents/<uuid:consent_id>/revoke/
    post privacy/portal/requests/
    post privacy/^portal/requests/(?P<request_id>[0-9a-f-]{36})/files/(?P<extension>pdf|json)/$
    # Mais de uma permissão possível: a rota escolhe conforme o tipo de dado
    get finance/discounts/
    post people/search/
    get,post imports/jobs/
    get imports/jobs/<uuid:job_id>/
    post imports/jobs/<uuid:job_id>/cancel/
    post imports/jobs/<uuid:job_id>/confirm/
    get imports/jobs/<uuid:job_id>/rejections/
    get imports/jobs/<uuid:job_id>/rows/
    get imports/template/
    # Arquivo: código assinado, da pessoa e de curta duração
    get documents/files/<str:token>/
    # Contrato da API: exige sessão fora do ambiente local
    get schema/
""")


def _walk(patterns: list[Any], prefix: str = "") -> Iterator[tuple[str, Any]]:
    for item in patterns:
        route = prefix + str(item.pattern)
        if isinstance(item, URLResolver):
            yield from _walk(item.url_patterns, route)
        elif isinstance(item, URLPattern):
            yield route, item.callback


def operations(urlconf: str) -> list[tuple[str, str, str]]:
    """Método, rota e caminho com identificadores que não existem."""
    found = []
    for route, callback in _walk(get_resolver(urlconf).url_patterns):
        actions = getattr(callback, "actions", None)
        view = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
        for method in METHODS:
            if (actions and method in actions) or (not actions and hasattr(view, method)):
                path = re.sub(r"\(\?P<\w+>\[0-9a-f-\]\{36\}\)", lambda _: str(uuid.uuid4()), route)
                path = re.sub(r"\(\?P<\w+>(\w+)\|[^)]*\)", r"\1", path).replace("^", "").replace("$", "")
                path = re.sub(r"<uuid:\w+>", lambda _: str(uuid.uuid4()), path)
                path = re.sub(r"<int:\w+>", "1", path)
                found.append((method, route, "/" + re.sub(r"<(\w+:)?\w+>", "x", path)))
    return found


def _call(api: Any, method: str, path: str, host: str) -> Any:
    body = {} if method == "get" else {"data": {}, "format": "json"}
    return getattr(api, method)(path, HTTP_HOST=host, **body)


def _login(api: Any, tenant: Any, user: Any) -> None:
    api.credentials()
    body = api.post(
        "/api/v1/auth/login/",
        {"login": user.email, "password": DEFAULT_PASSWORD},
        format="json",
        HTTP_HOST=tenant_host(tenant),
    ).json()
    assert body["status"] == "authenticated", body
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")


@pytest.fixture(autouse=True)
def _limits_off(monkeypatch: pytest.MonkeyPatch) -> None:
    from rest_framework.throttling import SimpleRateThrottle

    monkeypatch.setattr(SimpleRateThrottle, "allow_request", lambda *_: True)


@pytest.fixture
def modules_on(tenants: list[Any]) -> None:
    from apps.platform.models import Module
    from apps.platform.services.catalog import set_tenant_module

    for tenant in tenants:
        for module in Module.objects.filter(is_core=False):
            set_tenant_module(tenant, module.code, enabled=True, reason="varredura")


def _open_to(api: Any, urlconf: str, host: str, closed: tuple[int, ...]) -> set[str]:
    found = set()
    for method, route, path in operations(urlconf):
        status = _call(api, method, path, host).status_code
        if status not in closed:
            found.add(f"{method} {route}")
    return found


def test_sem_login_so_respondem_as_rotas_publicas(api: Any, tenants: list[Any], settings: Any) -> None:
    api.raise_request_exception = False
    assert len(operations(TENANT)) > 300
    opened = _open_to(api, TENANT, tenant_host(tenants[0]), (401,))
    opened |= _open_to(api, PUBLIC, settings.ALVORVIA_CONSOLE_HOST, (401,))
    assert opened == ANONYMOUS


def test_sessao_de_uma_escola_nao_vale_em_outra(
    api: Any, tenants: list[Any], modules_on: None, make_member: Any, settings: Any
) -> None:
    _login(api, tenants[0], make_member(tenants[0], roles=("director",)))
    api.raise_request_exception = False
    opened = _open_to(api, TENANT, tenant_host(tenants[1]), (401, 403))
    opened |= _open_to(api, PUBLIC, settings.ALVORVIA_CONSOLE_HOST, (401, 403))
    assert opened == ANONYMOUS - MFA_ENROLLMENT


def _declared_permission(callback: Any, method: str) -> str | None:
    """Permissão que a rota declara, ou ``None`` se ela decide por conta própria."""
    from apps.access.policies import HasPermission

    view = getattr(callback, "cls", None) or callback.view_class
    if HasPermission not in getattr(view, "permission_classes", []):
        return None
    mapping = getattr(view, "permission_map", {}) or {}
    action = (getattr(callback, "actions", None) or {}).get(method)
    return mapping.get(action) or mapping.get(method.upper()) or getattr(view, "required_permission", None)


@pytest.mark.parametrize("group", range(4))
def test_cada_perfil_so_alcanca_o_que_a_matriz_permite(
    api: Any, tenants: list[Any], modules_on: None, make_member: Any, settings: Any, group: int
) -> None:
    from django_tenants.utils import schema_context

    from apps.access.models import Role

    settings.MFA_ENFORCED = False
    tenant = tenants[0]
    with schema_context(tenant.schema_name):
        granted = {
            role.code: set(role.permissions.values_list("code", flat=True)) for role in Role.objects.order_by("code")
        }
    callbacks = dict(_walk(get_resolver(TENANT).url_patterns))
    api.raise_request_exception = False
    leaks, undeclared = [], set()
    for role in sorted(granted.keys() - {"support"})[group::4]:
        _login(api, tenant, make_member(tenant, roles=(role,)))
        for method, route, path in operations(TENANT):
            needed = _declared_permission(callbacks[route], method)
            if needed is None:
                undeclared.add(f"{method} {route}")
            elif needed not in granted[role]:
                status = _call(api, method, path, tenant_host(tenant)).status_code
                if status != 403:
                    leaks.append(f"{role}: {method} {route} respondeu {status} sem {needed}")
    assert leaks == []
    assert undeclared == ANONYMOUS | SELF_CHECKED
