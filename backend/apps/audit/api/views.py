"""Consulta e exportação da trilha de auditoria (RF-AUD-004).

A mesma implementação atende o tenant (``/api/v1/audit/``, permissões ``audit.entry.*``) e o
Console (``/api/v1/platform/audit/``, perfis da plataforma) — cada um no próprio schema.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator
from datetime import datetime, time, timedelta
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.http import StreamingHttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.pagination import CursorPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission
from apps.audit.models import AuditEntry
from apps.audit.services import record
from apps.core.exceptions import DomainError
from apps.core.tabular import safe_cell
from apps.platform.interfaces import PlatformPermission

DEFAULT_DAYS = 30
MAX_DAYS = 366
#: Antes disso não há registro, e o cálculo do período sairia do calendário.
MIN_YEAR = 1900
EXPORT_LIMIT = 100_000
FILTERS = [
    OpenApiParameter("from", OpenApiTypes.DATETIME, description="Início (padrão: 30 dias atrás)"),
    OpenApiParameter("to", OpenApiTypes.DATETIME, description="Fim (padrão: agora). Período máximo: 366 dias"),
    OpenApiParameter("actor_id", OpenApiTypes.UUID),
    OpenApiParameter("entity_type", OpenApiTypes.STR),
    OpenApiParameter("entity_id", OpenApiTypes.UUID),
    OpenApiParameter("action", OpenApiTypes.STR, enum=AuditEntry.Action.values),
    OpenApiParameter("outcome", OpenApiTypes.STR, enum=AuditEntry.Outcome.values),
]
CSV_FIELDS = [
    "occurred_at",
    "actor_id",
    "actor_type",
    "active_role",
    "action",
    "outcome",
    "entity_type",
    "entity_id",
    "unit_id",
    "changes",
    "fields_viewed",
    "reason",
    "ip_address",
    "user_agent",
    "request_id",
    "correlation_id",
]


class AuditEntrySerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = AuditEntry
        fields = ["id", *CSV_FIELDS]


class AuditCursorPagination(CursorPagination):
    """Paginação por cursor: estável e sem ``COUNT(*)`` em tabela particionada grande."""

    ordering = "-occurred_at"
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 200


def _parse_bound(value: str | None, *, end: bool) -> datetime | None:
    if not value:
        return None
    try:
        parsed = parse_datetime(value)
        if parsed is None and (day := parse_date(value)):
            parsed = datetime.combine(day, time.max if end else time.min)
    except ValueError:  # formato certo, data impossível (2027-13-45)
        parsed = None
    if parsed is None or parsed.year < MIN_YEAR:
        raise DomainError(
            "Data inválida.", code="validation_error", errors={"to" if end else "from": ["Data inválida."]}
        )
    return parsed if timezone.is_aware(parsed) else timezone.make_aware(parsed)


def filtered_entries(params: Any) -> tuple[QuerySet[AuditEntry], dict[str, str]]:
    """Aplica filtros e o limite de período (sempre restrito por ``occurred_at``: poda de partições)."""
    end = _parse_bound(params.get("to"), end=True) or timezone.now()
    start = _parse_bound(params.get("from"), end=False) or end - timedelta(days=DEFAULT_DAYS)
    if start > end or end - start > timedelta(days=MAX_DAYS):
        raise DomainError("Período inválido (máximo de 366 dias).", code="invalid_period")
    qs = AuditEntry.objects.filter(occurred_at__gte=start, occurred_at__lte=end)
    applied = {"from": start.isoformat(), "to": end.isoformat()}
    for name in ("actor_id", "entity_type", "entity_id", "action", "outcome"):
        value = params.get(name)
        if value:
            applied[name] = value[:120]
            try:
                qs = qs.filter(**{name: value[:120]})
            except ValidationError as exc:
                raise DomainError(
                    "Filtro inválido.", code="validation_error", errors={name: ["UUID inválido."]}
                ) from exc
    return qs, applied


class _Echo:
    def write(self, value: str) -> str:
        return value


class AuditEntryListBase(APIView):
    pagination_class = AuditCursorPagination

    @extend_schema(tags=["audit"], parameters=FILTERS, responses={200: AuditEntrySerializer(many=True)})
    def get(self, request: Request) -> Response:
        qs, _ = filtered_entries(request.query_params)
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(AuditEntrySerializer(page, many=True).data)


class AuditExportBase(APIView):
    @extend_schema(tags=["audit"], parameters=FILTERS, responses={(200, "text/csv"): OpenApiTypes.BINARY})
    def get(self, request: Request) -> StreamingHttpResponse:
        qs, applied = filtered_entries(request.query_params)
        record(AuditEntry.Action.EXPORT, entity_type="audit.AuditEntry", changes={"filters": applied})
        rows = qs.order_by("-occurred_at").values_list(*CSV_FIELDS)[:EXPORT_LIMIT]
        writer = csv.writer(_Echo())

        def stream() -> Iterator[str]:
            yield "﻿" + writer.writerow(CSV_FIELDS)  # BOM: acentuação correta no Excel
            # O streaming ocorre após o fim da transação da requisição: nova transação para que
            # search_path e consultas usem a mesma conexão no PgBouncer (multi-tenancy §9.1).
            with transaction.atomic():
                for row in rows.iterator(chunk_size=2000):
                    yield writer.writerow([safe_cell(v) for v in row])

        response = StreamingHttpResponse(stream(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="auditoria-{timezone.localdate():%Y%m%d}.csv"'
        response["Cache-Control"] = "no-store"
        return response


class TenantAuditListView(AuditEntryListBase):
    permission_classes = [IsAuthenticated, HasPermission]
    required_permission = "audit.entry.view"


class TenantAuditExportView(AuditExportBase):
    permission_classes = [IsAuthenticated, HasPermission]
    required_permission = "audit.entry.export"


class PlatformAuditListView(AuditEntryListBase):
    permission_classes = [IsAuthenticated, PlatformPermission]
    required_permission = "platform.audit.view"


class PlatformAuditExportView(AuditExportBase):
    permission_classes = [IsAuthenticated, PlatformPermission]
    required_permission = "platform.audit.view"
