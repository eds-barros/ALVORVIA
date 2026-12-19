"""Formato padrão de erro da API, inspirado na RFC 9457.

``{"type", "code", "detail", "errors", "request_id"}`` — ``code`` é estável e documentado.
"""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404, JsonResponse
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.core.context import get_context
from apps.core.exceptions import DomainError

PROBLEM_BASE = "https://docs.alvorvia.com.br/erros/"


def _problem(code: str, detail: str, http_status: int, errors: Any = None) -> Response:
    return Response(problem_body(code, detail, errors), status=http_status, content_type="application/problem+json")


def problem_body(code: str, detail: str, errors: Any = None) -> dict[str, Any]:
    """Corpo padrão de erro, também usado fora do DRF (middlewares)."""
    return {
        "type": f"{PROBLEM_BASE}{code}",
        "code": code,
        "detail": detail,
        "errors": errors or {},
        "request_id": get_context().request_id,
    }


def problem_json_response(code: str, detail: str, http_status: int) -> JsonResponse:
    """Erro padrão para middlewares, que executam antes do DRF."""
    return JsonResponse(problem_body(code, detail), status=http_status, content_type="application/problem+json")


def problem_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Converte exceções de domínio e do DRF para o formato padrão."""
    if isinstance(exc, DomainError):
        return _problem(exc.code, exc.detail, exc.status_code, exc.errors)
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = exception_handler(exc, context)
    if response is None:
        return None  # erro não tratado: 500 genérico, sem detalhes internos
    if isinstance(exc, exceptions.ValidationError):
        return _problem("validation_error", "Dados inválidos.", status.HTTP_400_BAD_REQUEST, response.data)
    if isinstance(exc, exceptions.Throttled):
        throttled = _problem("rate_limited", "Muitas requisições. Tente novamente em instantes.", 429)
        wait = getattr(exc, "wait", None)
        if wait:
            throttled["Retry-After"] = str(int(wait) + 1)
        return throttled
    if isinstance(exc, exceptions.APIException):
        codes = exc.get_codes()
        code = codes if isinstance(codes, str) else str(exc.default_code)
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.default_detail)
        return _problem(code, str(detail), response.status_code)
    return response
