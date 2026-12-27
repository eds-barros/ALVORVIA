"""Manutenção das partições mensais de ``audit_entry``."""

from __future__ import annotations

from datetime import UTC, date, datetime

import structlog
from django.db import DatabaseError, transaction
from django.db.backends.base.base import BaseDatabaseWrapper

logger = structlog.get_logger(__name__)


def _add_months(day: date, months: int) -> date:
    index = day.year * 12 + (day.month - 1) + months
    return date(index // 12, index % 12 + 1, 1)


def partition_name(month_start: date) -> str:
    """Nome da partição de um mês, ex.: ``audit_entry_y2027m03``."""
    return f"audit_entry_y{month_start.year:04d}m{month_start.month:02d}"


def ensure_partitions(connection: BaseDatabaseWrapper, months_ahead: int, today: date | None = None) -> list[str]:
    """Cria (se faltarem) as partições do mês corrente e dos ``months_ahead`` seguintes.

    Executa no schema corrente da conexão. Retorna os nomes criados agora.
    """
    base = (today or datetime.now(UTC).date()).replace(day=1)
    created: list[str] = []
    # Nomes qualificados pelo schema corrente: com ``audit`` também no public, ``to_regclass`` sem
    # qualificação acharia a partição do public pelo search_path e não criaria a do tenant.
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_schema()")
        row = cursor.fetchone()
    schema = str(row[0]) if row else "public"
    for offset in range(months_ahead + 1):
        start = _add_months(base, offset)
        end = _add_months(start, 1)
        name = partition_name(start)
        with connection.cursor() as cursor:
            cursor.execute("SELECT to_regclass(%s)", [f'"{schema}"."{name}"'])
            row = cursor.fetchone()
            if row is not None and row[0] is not None:
                continue
            try:
                with transaction.atomic(using=connection.alias):
                    cursor.execute(
                        # Nomes derivados do schema corrente e de datas: sem entrada externa.
                        f'CREATE TABLE "{schema}"."{name}" PARTITION OF "{schema}".audit_entry '
                        f"FOR VALUES FROM ('{start.isoformat()} 00:00:00+00') TO ('{end.isoformat()} 00:00:00+00')"
                    )
            except DatabaseError:
                # Ex.: linhas do intervalo já gravadas na partição padrão (manutenção atrasada).
                logger.exception("audit.partition_create_failed", partition=name)
                continue
            created.append(name)
    return created


def default_partition_rows() -> int:
    """Linhas na partição padrão: indicam que a partição do mês não foi criada a tempo (DT-05)."""
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM audit_entry_default")
        return int(cursor.fetchone()[0])
