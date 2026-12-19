"""Manutenção periódica: partições de auditoria e varredura do outbox em todos os tenants."""

from __future__ import annotations

import io
from typing import Any

import pytest
from django.core.management import call_command
from django.db import connection
from django_tenants.utils import schema_context

from apps.audit.tasks import ensure_audit_partitions_all_tenants
from apps.core.tasks import dispatch_outbox_all_tenants

pytestmark = pytest.mark.postgres


def test_beat_tasks_visit_every_tenant(tenants: list[Any]) -> None:
    # public (trilha da plataforma, DT-01) + tenants
    assert ensure_audit_partitions_all_tenants.delay().get() == len(tenants) + 1
    assert dispatch_outbox_all_tenants.delay().get() == len(tenants) + 1
    assert connection.schema_name == "public"


def test_command_creates_partitions_further_ahead(tenants: list[Any]) -> None:
    alpha, _ = tenants
    out = io.StringIO()
    call_command("ensure_audit_partitions", "--schema", alpha.schema_name, "--months-ahead", "6", stdout=out)
    assert alpha.schema_name in out.getvalue()
    with schema_context(alpha.schema_name), connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*) FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid "
            "WHERE i.inhparent = 'audit_entry'::regclass AND c.relname LIKE 'audit_entry_y%%'"
        )
        assert cursor.fetchone()[0] >= 7
