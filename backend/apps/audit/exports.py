"""Entrega de relatórios exportados: toda exportação em massa fica na trilha (RN-LGPD-006)."""

from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import quote

from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify

from apps.audit.models import AuditEntry
from apps.audit.services import record
from apps.core.tabular import CONTENT_TYPES, Format, Stamp, TableReport, render
from apps.core.tenancy import current_tenant_id


def export_report(
    request: Any,
    report: TableReport,
    fmt: Format,
    *,
    entity_type: str,
    filters: dict[str, Any],
    unit_id: uuid.UUID | None = None,
) -> HttpResponse:
    """Gera o arquivo, registra a exportação e devolve a resposta, sem guardar cópia.

    ``filters`` vai para a trilha, que é imutável: não inclua nome de pessoa nem texto digitado na busca.
    """
    # Import tardio: ``platform`` depende de ``audit``.
    from apps.platform.interfaces import tenant_legal

    now = timezone.localtime()
    institution, _ = tenant_legal(current_tenant_id())
    data = render(report, fmt, Stamp(institution, getattr(request.user, "display_name", ""), now))
    record(
        AuditEntry.Action.EXPORT,
        entity_type=entity_type,
        unit_id=unit_id,
        changes={
            "report": report.title,
            "format": fmt,
            "rows": len(report.rows),
            "filters": {k: str(v) for k, v in filters.items() if v not in (None, "")},
        },
    )
    response = HttpResponse(data, content_type=CONTENT_TYPES[fmt])
    name = f"{slugify(report.title)}-{now:%Y%m%d}.{fmt}"
    response["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(name)}"
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
