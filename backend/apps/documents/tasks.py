"""Varredura antimalware assíncrona dos documentos (ADR-0012)."""

from __future__ import annotations

from typing import Any

from celery import shared_task

from apps.core.tasks import TenantAtomicTask
from apps.documents.services import refresh_scan

#: GuardDuty costuma concluir em segundos; sem resultado após ~10 min, a versão fica pendente.
MAX_SCAN_RETRIES = 20


@shared_task(bind=True, base=TenantAtomicTask, name="apps.documents.tasks.scan_version", max_retries=MAX_SCAN_RETRIES)
def scan_version(self: Any, version_id: str) -> str:
    """Atualiza o resultado da varredura; tenta de novo enquanto estiver pendente."""
    import uuid

    status = refresh_scan(uuid.UUID(version_id))
    if status == "pending":
        raise self.retry(countdown=30)
    return status
