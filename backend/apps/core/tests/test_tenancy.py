"""Isolamento entre tenants (R-A01) e ``search_path`` sob concorrência (R-A03).

Critério de saída do ciclo C1A. O teste de concorrência roda duas vezes no CI: direto no
PostgreSQL e através do PgBouncer em modo transação (``-m pgbouncer``).
"""

from __future__ import annotations

import threading
import uuid
from typing import Any

import pytest
from django.db import connection, connections, transaction
from django.test import Client
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.core.models import OutboxEvent

pytestmark = pytest.mark.postgres


def _marker(schema: str, token: str) -> OutboxEvent:
    with schema_context(schema), transaction.atomic():
        return OutboxEvent.objects.create(
            event_type=f"Marker.{token}.{schema}",
            aggregate_type="test",
            aggregate_id=uuid.uuid4(),
            payload={},
            occurred_at=timezone.now(),
            status=OutboxEvent.Status.DISPATCHED,
        )


def test_rows_are_invisible_to_other_tenants(tenants: list[Any]) -> None:
    alpha, beta = tenants
    token = uuid.uuid4().hex
    _marker(alpha.schema_name, token)

    with schema_context(beta.schema_name):
        assert not OutboxEvent.objects.filter(event_type__startswith=f"Marker.{token}").exists()
    with schema_context("public"):
        assert not OutboxEvent.objects.filter(event_type__startswith=f"Marker.{token}").exists()
    with schema_context(alpha.schema_name):
        assert OutboxEvent.objects.filter(event_type__startswith=f"Marker.{token}").count() == 1


@pytest.mark.pgbouncer
def test_search_path_isolation_under_concurrency(tenants: list[Any]) -> None:
    """Várias threads alternam tenants como requisições (set_tenant + ATOMIC_REQUESTS).

    Em cada transação, ``current_schema()`` e os dados lidos devem ser do tenant definido,
    mesmo com o PgBouncer trocando conexões de servidor entre transações.
    """
    token = uuid.uuid4().hex
    for tenant in tenants:
        _marker(tenant.schema_name, token)

    failures: list[str] = []
    threads_count, iterations = 8, 40

    def worker(index: int) -> None:
        try:
            for i in range(iterations):
                tenant = tenants[(index + i) % len(tenants)]
                connection.set_tenant(tenant)
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT current_schema()")
                        schema = cursor.fetchone()[0]
                    names = list(
                        OutboxEvent.objects.filter(event_type__startswith=f"Marker.{token}").values_list(
                            "event_type", flat=True
                        )
                    )
                if schema != tenant.schema_name or names != [f"Marker.{token}.{tenant.schema_name}"]:
                    failures.append(
                        f"thread {index} iteração {i}: esperado {tenant.schema_name}, schema={schema}, dados={names}"
                    )
        except Exception as exc:  # falhas inesperadas também reprovam o teste
            failures.append(f"thread {index}: {exc!r}")
        finally:
            connections.close_all()

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(threads_count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)

    assert failures == []


def test_request_resolves_tenant_by_domain(tenants: list[Any]) -> None:
    alpha, _ = tenants
    response = Client(HTTP_HOST=f"{alpha.slug}.alvorvia.test").get("/api/v1/schema/")
    # Sem autenticação (C1B), o schema OpenAPI exige login: 401/403 prova que o tenant foi resolvido.
    assert response.status_code in {401, 403}
    assert response["X-Request-ID"]

    unknown = Client(HTTP_HOST="desconhecido.alvorvia.test").get("/api/v1/schema/")
    assert unknown.status_code == 404


def test_readyz_checks_database(tenants: list[Any]) -> None:
    response = Client(HTTP_HOST="10.0.0.1").get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
