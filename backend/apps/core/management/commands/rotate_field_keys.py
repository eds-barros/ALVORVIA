"""Recifra os campos protegidos com a primeira chave de ``FIELD_ENCRYPTION_KEYS`` (ADR-0013).

Passo do meio da troca de chave: a nova já é a primeira da lista, e a antiga ainda está nela. Pode ser interrompido e
repetido: o que já usa a chave nova é pulado. Não altera ``updated_at`` nem gera auditoria, porque o valor não muda.
"""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context
from psycopg import sql

from apps.core import crypto
from apps.core.fields import encrypted_columns

BATCH = 500


class Command(BaseCommand):
    help = "Recifra os campos protegidos com a chave atual. Com --check, só conta o que falta."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--check", action="store_true", help="só conta; sai com erro se ainda houver chave antiga")

    def handle(self, *args: Any, **options: Any) -> None:
        public = get_public_schema_name()
        schemas = [
            public,
            *get_tenant_model().objects.exclude(schema_name=public).values_list("schema_name", flat=True),
        ]
        changed = 0
        for schema in schemas:
            with schema_context(schema):
                for table, column in encrypted_columns():
                    changed += self._column(schema, table, column, check=options["check"])
        if options["check"]:
            if changed:
                raise CommandError(f"{changed} valores ainda usam uma chave antiga.")
            self.stdout.write("Todos os valores usam a chave atual.")
        else:
            self.stdout.write(f"{changed} valores recifrados em {len(schemas)} schemas.")

    def _column(self, schema: str, table: str, column: str, *, check: bool) -> int:
        """Percorre a coluna em lotes pela chave primária, cada um em transação própria."""
        names = {"t": sql.Identifier(schema, table), "c": sql.Identifier(column)}
        select = sql.SQL("SELECT id, {c} FROM {t} WHERE {c} <> '' AND id > %s ORDER BY id LIMIT %s").format(**names)
        if not check:
            select += sql.SQL(" FOR UPDATE")
        update = sql.SQL("UPDATE {t} SET {c} = %s WHERE id = %s").format(**names)
        last, changed = "00000000-0000-0000-0000-000000000000", 0
        with connection.cursor() as cursor:
            cursor.execute("SELECT to_regclass(%s)", [f'"{schema}"."{table}"'])
            if cursor.fetchone()[0] is None:
                return 0
        while True:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(select, [last, BATCH])
                rows = cursor.fetchall()
                old = [(crypto.rotate(token), pk) for pk, token in rows if not crypto.uses_current_key(token)]
                if old and not check:
                    cursor.executemany(update, old)
                changed += len(old)
            if len(rows) < BATCH:
                return changed
            last = rows[-1][0]
