"""Cria as partições mensais futuras de ``audit_entry`` em todos os tenants (ou em um)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandParser
from django.db import connection, transaction
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.audit.partitions import ensure_partitions


class Command(BaseCommand):
    help = "Garante as partições mensais da auditoria."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--schema", help="Apenas este schema (public ou de tenant).")
        parser.add_argument("--months-ahead", type=int, default=settings.AUDIT_PARTITION_MONTHS_AHEAD)

    def handle(self, *args: Any, **options: Any) -> None:
        schemas = (
            [options["schema"]]
            if options["schema"]
            else [
                get_public_schema_name(),
                *get_tenant_model()
                .objects.exclude(schema_name=get_public_schema_name())
                .values_list("schema_name", flat=True),
            ]
        )
        for schema in schemas:
            with schema_context(schema), transaction.atomic():
                created = ensure_partitions(connection, options["months_ahead"])
            self.stdout.write(f"{schema}: {len(created)} partição(ões) criada(s).")
