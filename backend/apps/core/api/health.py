"""Sondas de saúde para o balanceador e o orquestrador (ADR-0008).

Respondidas por ``HealthCheckMiddleware`` antes da resolução de tenant, pois o ALB chama pelo IP.
"""

from __future__ import annotations

from django.db import connection
from django.http import HttpRequest, JsonResponse


def healthz(request: HttpRequest) -> JsonResponse:
    """Liveness: o processo está de pé. Não toca em dependências."""
    return JsonResponse({"status": "ok"})


def readyz(request: HttpRequest) -> JsonResponse:
    """Readiness: banco acessível."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        return JsonResponse({"status": "unavailable", "database": "error"}, status=503)
    return JsonResponse({"status": "ok", "database": "ok"})
