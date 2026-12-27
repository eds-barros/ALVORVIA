"""Confere a migração de uma escola antes do go-live (docs/operacao/migracao-do-legado.md)."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.imports.models import ImportJob
from apps.imports.reconciliation import Expected, Report, reconcile

COUNTS: dict[str, str] = {
    ImportJob.Kind.STUDENTS: "students",
    ImportJob.Kind.ENROLLMENTS: "enrollments",
    ImportJob.Kind.BALANCES: "balances",
}


def _amount(value: str | None) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise CommandError("--amount: use ponto como separador, por exemplo 125430.50.") from exc


def _explained(values: list[str]) -> dict[str, str]:
    result = {}
    for value in values:
        ref, _, reason = value.partition("=")
        if not reason.strip():
            raise CommandError("--explain: use LOTE:LINHA=motivo.")
        result[ref.strip()] = reason.strip()
    return result


class Command(BaseCommand):
    help = "Compara os totais do sistema anterior com o que foi importado. Só lê; sai com erro se algo não fechar."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--schema", required=True, help="Schema da escola")
        parser.add_argument("--source", required=True, help="Sistema de origem, como foi digitado na importação")
        parser.add_argument("--students", type=int, help="Alunos no sistema anterior")
        parser.add_argument("--enrollments", type=int, help="Matrículas em vigor no sistema anterior")
        parser.add_argument("--balances", type=int, help="Títulos em aberto no sistema anterior")
        parser.add_argument("--amount", help="Soma dos títulos em aberto, ex.: 125430.50")
        parser.add_argument("--explain", action="append", default=[], help="LOTE:LINHA=motivo (pode repetir)")

    def handle(self, *args: Any, **options: Any) -> None:
        schema = options["schema"]
        schools = get_tenant_model().objects.exclude(schema_name=get_public_schema_name())
        if not schools.filter(schema_name=schema).exists():
            raise CommandError("Schema não encontrado.")
        expected = Expected({kind: options[name] for kind, name in COUNTS.items()}, _amount(options["amount"]))
        explained = _explained(options["explain"] or [])
        with schema_context(schema):
            report = reconcile(options["source"], expected, explained)
        self._write(report)
        if not report.ok:
            raise CommandError(f"A migração não fecha: {len(report.problems)} problema(s).")
        self.stdout.write(self.style.SUCCESS("A migração fecha."))

    def _write(self, report: Report) -> None:
        for kind, total in report.imported.items():
            self.stdout.write(f"{ImportJob.Kind(kind).label}: {total} importado(s)")
        self.stdout.write(f"Valor em aberto importado: {report.amount}")
        for item in report.rejections:
            self.stdout.write(f"  fora {item.ref}: {item.reasons}")
            if item.explanation:
                self.stdout.write(f"    explicação: {item.explanation}")
        for note in report.notes:
            self.stdout.write(f"Atenção: {note}")
        for problem in report.problems:
            self.stdout.write(self.style.ERROR(f"Problema: {problem}"))
