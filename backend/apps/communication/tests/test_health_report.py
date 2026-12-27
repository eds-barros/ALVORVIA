"""Relatório de saúde lido pelos alarmes (RNF-OBS-03, DT-05)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from django.db import connection
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.communication.models import EmailDelivery
from apps.core import health_report
from apps.core.models import OutboxEvent

pytestmark = pytest.mark.postgres


@pytest.fixture(autouse=True)
def _queue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health_report, "queue_depth", lambda: 7)


def _event(status: str, minutes_ago: int) -> None:
    occurred_at = timezone.now() - timedelta(minutes=minutes_ago)
    OutboxEvent.objects.create(
        event_type="teste.evento", aggregate_id=uuid4(), payload={}, status=status, occurred_at=occurred_at
    )


def test_soma_as_escolas_e_diz_quais_foram_afetadas(tenants: list[Any]) -> None:
    clean = health_report.collect()
    assert clean["affected"] == []
    assert clean["schemas"] == 3
    assert clean["queue_depth"] == 7
    assert clean["probe_errors"] == 0

    first, second = tenants
    with schema_context(first.schema_name):
        _event(OutboxEvent.Status.PENDING, 60)
        _event(OutboxEvent.Status.PENDING, 1)  # recente: ainda no prazo
        delivery = EmailDelivery.objects.create(
            user_id=uuid4(), category="announcement", source_type="teste", source_id=uuid4(), subject="a", body="b"
        )
        EmailDelivery.objects.filter(id=delivery.id).update(created_at=timezone.now() - timedelta(hours=2))
    with schema_context(second.schema_name):
        _event(OutboxEvent.Status.FAILED, 1)
        with connection.cursor() as cursor:
            # Longe do intervalo com partição mensal: cai na partição padrão.
            cursor.execute(
                "INSERT INTO audit_entry (id, occurred_at, actor_type, active_role, action, outcome, entity_type, "
                "reason, user_agent, request_id, correlation_id) "
                "VALUES (gen_random_uuid(), '2050-01-15', 'system', '', 'x', 'ok', 'x', '', '', '', '')"
            )

    found = health_report.collect()
    assert found["outbox_stuck"] == 1
    assert found["outbox_failed"] == 1
    assert found["emails_stuck"] == 1
    assert found["audit_default_rows"] == 1
    assert found["affected"] == sorted(t.schema_name for t in tenants)


def test_erro_em_uma_sonda_nao_impede_as_outras(tenants: list[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> int:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM tabela_que_nao_existe")
        return 0

    monkeypatch.setattr(health_report, "_probes", {"quebrada": broken, "boa": lambda: 2})
    result = health_report.collect()
    assert result["probe_errors"] == 3
    assert result["boa"] == 6


def test_tarefa_do_agendador_grava_a_linha_dos_alarmes(tenants: list[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from django.conf import settings

    from apps.core.tasks import report_health

    lines: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(health_report.logger, "info", lambda event, **data: lines.append((event, data)), raising=False)
    report_health.delay()
    ((event, data),) = lines
    assert event == "system_health"
    # Nomes lidos pelos filtros de métrica em infra/terraform/modules/monitoring.
    read_by_alarms = {"outbox_failed", "outbox_stuck", "emails_stuck", "audit_default_rows", "queue_depth"}
    assert read_by_alarms | {"probe_errors"} <= set(data)
    assert "apps.core.tasks.report_health" in {e["task"] for e in settings.CELERY_BEAT_SCHEDULE.values()}
