"""Resolução do tenant da requisição (ADR-0003, multi-tenancy §2, DT-09).

Ordem de resolução:

1. Host listado em ``TENANT_HEADER_HOSTS`` (chamadas internas do BFF): usa o cabeçalho
   ``X-Tenant`` (slug). Sem o cabeçalho, a requisição opera no schema ``public``.
2. Demais hosts: ``Domain`` cadastrado. O host do Console (``ALVORVIA_CONSOLE_HOST``) opera no
   ``public``. Qualquer outro host resulta em 404 ``tenant_not_found``.

O cabeçalho nunca é confiável sozinho: o JWT carrega a claim ``tid`` e a autenticação rejeita
divergências com 401 (``apps.identity.authentication``).

Situação do tenant (RN-PLT-004): ``provisioning``, ``failed`` e ``cancelled`` são bloqueados com
403 ``tenant_unavailable``; ``suspended`` aceita apenas leitura e os endpoints de autenticação, e a
autenticação restringe o acesso ao perfil Administrador.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any, cast

from django.conf import settings
from django.core.exceptions import DisallowedHost
from django.db import connection
from django.http import HttpRequest, HttpResponse
from django.urls import set_urlconf

from apps.core.api.exceptions import problem_json_response
from apps.platform.models import Tenant
from apps.platform.selectors import tenant_by_hostname, tenant_by_slug

SLUG_PATTERN = re.compile(r"^[a-z][a-z0-9]{2,39}$")
BLOCKED_STATUSES = frozenset({Tenant.Status.PROVISIONING, Tenant.Status.FAILED, Tenant.Status.CANCELLED})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# Endpoints de sessão liberados para escrita em tenant suspenso (o Administrador precisa entrar).
SUSPENDED_WRITE_ALLOWED_PREFIX = "/api/v1/auth/"


class TenantResolutionMiddleware:
    """Define ``request.tenant``, o ``search_path`` da conexão e o urlconf."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:  # noqa: PLR0911 (uma saída por regra de resolução)
        db = cast(Any, connection)  # métodos do backend do django-tenants
        db.set_schema_to_public()
        try:
            hostname = request.get_host().split(":")[0].lower()
        except DisallowedHost:
            return problem_json_response("invalid_host", "Host não permitido.", 400)

        if hostname in settings.TENANT_HEADER_HOSTS:
            slug = request.headers.get("X-Tenant", "").strip().lower()
            if not slug:
                return self._public(request)
            if not SLUG_PATTERN.match(slug):
                return problem_json_response("tenant_not_found", "Instituição não encontrada.", 404)
            tenant = tenant_by_slug(slug)
        elif hostname == settings.ALVORVIA_CONSOLE_HOST:
            return self._public(request)
        else:
            tenant = tenant_by_hostname(hostname)

        if tenant is None:
            return problem_json_response("tenant_not_found", "Instituição não encontrada.", 404)
        if tenant.status in BLOCKED_STATUSES:
            return problem_json_response("tenant_unavailable", "Instituição indisponível no momento.", 403)
        if (
            tenant.status == Tenant.Status.SUSPENDED
            and request.method not in SAFE_METHODS
            and not request.path.startswith(SUSPENDED_WRITE_ALLOWED_PREFIX)
        ):
            return problem_json_response("tenant_suspended", "Instituição suspensa: acesso somente para consulta.", 403)

        request.tenant = tenant  # type: ignore[attr-defined]
        db.set_tenant(tenant)
        request.urlconf = settings.ROOT_URLCONF  # type: ignore[attr-defined]
        set_urlconf(settings.ROOT_URLCONF)
        return self.get_response(request)

    def _public(self, request: HttpRequest) -> HttpResponse:
        db = cast(Any, connection)
        db.set_schema_to_public()
        request.tenant = db.tenant  # type: ignore[attr-defined]
        request.urlconf = settings.PUBLIC_SCHEMA_URLCONF  # type: ignore[attr-defined]
        set_urlconf(settings.PUBLIC_SCHEMA_URLCONF)
        return self.get_response(request)
