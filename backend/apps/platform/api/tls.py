"""Consulta do proxy antes de emitir um certificado sob demanda (ADR-0058).

Sem ela, qualquer pessoa que apontasse um endereço para o servidor gastaria o limite de emissões da autoridade
certificadora. Só é alcançada pela rede interna: o proxy não encaminha ``/internal/``.
"""

from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.views.decorators.http import require_GET

from apps.platform.models import Tenant
from apps.platform.selectors import tenant_by_hostname


@require_GET
def tls_check(request: HttpRequest) -> HttpResponse:
    """200 para o Console e para escolas cadastradas; 404 para o resto."""
    hostname = request.GET.get("domain", "").strip().lower()
    if hostname == settings.ALVORVIA_CONSOLE_HOST:
        return HttpResponse(status=200)
    tenant = tenant_by_hostname(hostname) if hostname else None
    allowed = tenant is not None and tenant.status != Tenant.Status.CANCELLED
    return HttpResponse(status=200 if allowed else 404)
