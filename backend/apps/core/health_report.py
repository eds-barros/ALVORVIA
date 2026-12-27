"""Relatório periódico de saúde: o que está parado e ninguém veria até uma escola reclamar.

Cada sonda conta linhas com problema no schema corrente. Os módulos registram as suas com ``register_probe`` no
``ready()``. O resultado sai em uma linha de log por rodada (``system_health``), lida pelos alarmes. A falta dessa linha
também é um alarme: significa que o agendador ou os workers pararam.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from datetime import timedelta

import structlog
from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.core import telemetry
from apps.core.models import OutboxEvent

logger = structlog.get_logger(__name__)

Probe = Callable[[], int]
STUCK_AFTER = timedelta(minutes=15)
MAX_SCHEMAS_LISTED = 10
_probes: dict[str, Probe] = {}
_tenant_only: set[str] = set()


def register_probe(name: str, probe: Probe, *, tenant_only: bool = False) -> None:
    """``tenant_only`` para tabelas que não existem no schema public."""
    _probes[name] = probe
    if tenant_only:
        _tenant_only.add(name)


def outbox_failed() -> int:
    return OutboxEvent.objects.filter(status=OutboxEvent.Status.FAILED).count()


def outbox_stuck() -> int:
    limit = timezone.now() - STUCK_AFTER
    return OutboxEvent.objects.filter(status=OutboxEvent.Status.PENDING, occurred_at__lt=limit).count()


def queue_depth() -> int:
    """Tarefas à espera nas filas do Celery."""
    from config.celery import app

    with app.connection_for_read() as conn:
        client = conn.default_channel.client
        return sum(int(client.llen(queue)) for queue in settings.CELERY_QUEUES_WATCHED)


def collect() -> dict[str, int | list[str]]:
    """Soma as sondas de todos os schemas. Uma escola com erro não impede a leitura das outras."""
    public = get_public_schema_name()
    tenants = set(get_tenant_model().objects.exclude(schema_name=public).values_list("schema_name", flat=True))
    with connection.cursor() as cursor:
        # Uma escola recém-cadastrada ainda pode não ter schema.
        cursor.execute("SELECT nspname FROM pg_namespace WHERE nspname = ANY(%s)", [list(tenants)])
        schemas = [public, *sorted(row[0] for row in cursor.fetchall())]
    totals: Counter[str] = Counter(dict.fromkeys([*_probes, "probe_errors"], 0))
    affected: set[str] = set()
    for schema in schemas:
        with schema_context(schema):
            for name, probe in _probes.items():
                if schema == public and name in _tenant_only:
                    continue
                try:
                    # Transação por sonda: o search_path vale na conexão certa do PgBouncer (R-A03).
                    with transaction.atomic():
                        found = probe()
                except Exception:
                    logger.exception("system_health.probe_failed", check=name)
                    totals["probe_errors"] += 1
                    affected.add(schema)
                    continue
                totals[name] += found
                if found:
                    affected.add(schema)
    try:
        totals["queue_depth"] = queue_depth()
    except Exception:
        logger.exception("system_health.probe_failed", check="queue_depth")
        totals["probe_errors"] += 1
    return {**totals, "schemas": len(schemas), "affected": sorted(affected)[:MAX_SCHEMAS_LISTED]}


def report() -> dict[str, int | list[str]]:
    result = collect()
    logger.info("system_health", **result)
    telemetry.record_health({k: v for k, v in result.items() if isinstance(v, int)})
    return result
