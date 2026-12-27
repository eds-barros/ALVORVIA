"""Teste de restauração do backup (RNF-DIS-03, docs/operacao/backup-e-restauracao.md).

    python -m ops.restore_drill drill [--bin pasta] [--keep]
        Copia o banco configurado, restaura em outro (nome terminado em ``_restore``) e compara os dois.

    DATABASE_URL=<banco restaurado> python -m ops.restore_drill check [--incident-at 2027-03-01T14:00:00-03:00]
        Confere um banco já restaurado (ex.: recuperação pontual do RDS). Só lê.

A saída traz contagens, nunca o conteúdo das linhas. A cópia fica em uma pasta temporária, apagada no fim.
Sai com código 1 se algo não conferir.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from itertools import product
from pathlib import Path
from typing import Any

import django
import psycopg
from psycopg import sql

SUFFIX = "_restore"
#: Valores lidos por campo cifrado e por escola.
SAMPLE = 20
MAX_LISTED = 20
USER_SCHEMAS = "n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema'"

#: O que precisa voltar igual além das linhas. Nomes completos: o ``search_path`` fica vazio na leitura.
STRUCTURE = {
    "restrições": f"""SELECT conrelid::regclass || ' ' || conname || ' ' || pg_get_constraintdef(c.oid)
        FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace WHERE conrelid <> 0 AND {USER_SCHEMAS}""",
    "índices": f"""SELECT pg_get_indexdef(i.indexrelid) FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace WHERE {USER_SCHEMAS}""",
    "gatilhos": f"""SELECT pg_get_triggerdef(t.oid) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace WHERE NOT tgisinternal AND {USER_SCHEMAS}""",
    "funções": f"""SELECT pg_get_functiondef(p.oid) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE p.prokind = 'f' AND {USER_SCHEMAS}
        AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')""",
}


@dataclass(slots=True)
class Report:
    values: dict[str, Any] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)

    def emit(self) -> int:
        body = {**self.values, "problemas": self.problems[:MAX_LISTED], "total_problemas": len(self.problems)}
        body["resultado"] = "FALHOU" if self.problems else "OK"
        print(json.dumps(body, ensure_ascii=False, indent=2, default=str))
        return 1 if self.problems else 0


@dataclass(slots=True)
class Fingerprint:
    tables: dict[str, tuple[int, str]]
    structure: dict[str, set[str]]
    sequences: dict[str, int]


def connect(name: str | None = None) -> psycopg.Connection[Any]:
    from django.conf import settings

    db = settings.DATABASES["default"]
    options = {k: v for k, v in db.get("OPTIONS", {}).items() if k.startswith("ssl")}
    return psycopg.connect(
        host=db["HOST"] or None, port=db["PORT"] or None, user=db["USER"] or None, password=db["PASSWORD"] or None,
        dbname=name or db["NAME"], autocommit=True, **options,
    )  # fmt: skip


def normalize(definition: str) -> str:
    """Iguala as grafias de uma mesma definição.

    Ao recriar um ``CHECK`` ou índice parcial, o PostgreSQL muda parênteses e conversões de tipo sem mudar a regra.
    Nomes, colunas, operadores e valores continuam na comparação.
    """
    return re.sub(r"\s+", " ", re.sub(r"::(character varying|text|numeric)(\[\])?|[()\[\]]", "", definition)).strip()


def fingerprint(conn: psycopg.Connection[Any]) -> Fingerprint:
    """Linhas e soma do conteúdo de cada tabela, mais a estrutura.

    A soma não depende da ordem das linhas. Os formatos de data e número são fixados para o texto sair igual.
    """
    conn.execute("SET search_path = ''")
    conn.execute("SET TimeZone = 'UTC'")
    conn.execute("SET DateStyle = 'ISO, YMD'")
    conn.execute("SET extra_float_digits = 3")
    names = conn.execute(
        f"SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        f"WHERE c.relkind = 'r' AND {USER_SCHEMAS} ORDER BY 1, 2"
    ).fetchall()
    tables = {}
    for schema, table in names:
        query = sql.SQL(
            "SELECT count(*), coalesce(sum(pg_catalog.hashtextextended(t::text, 0)::numeric), 0)::text FROM {} t"
        )
        row = conn.execute(query.format(sql.Identifier(schema, table))).fetchone()
        assert row is not None
        tables[f"{schema}.{table}"] = (int(row[0]), str(row[1]))
    structure = {kind: {normalize(str(r[0])) for r in conn.execute(query)} for kind, query in STRUCTURE.items()}
    sequences = {
        f"{r[0]}.{r[1]}": int(r[2] or 0)
        for r in conn.execute("SELECT schemaname, sequencename, last_value FROM pg_catalog.pg_sequences")
    }
    return Fingerprint(tables, structure, sequences)


def compare(source: Fingerprint, restored: Fingerprint) -> list[str]:
    problems = []
    for name in sorted(source.tables.keys() | restored.tables.keys()):
        before, after = source.tables.get(name), restored.tables.get(name)
        if before is None or after is None:
            problems.append(f"tabela {name}: {'sobra' if before is None else 'falta'} no banco restaurado")
        elif before[0] != after[0]:
            problems.append(f"tabela {name}: {before[0]} linhas na origem, {after[0]} no restaurado")
        elif before[1] != after[1]:
            problems.append(f"tabela {name}: mesmo número de linhas, conteúdo diferente")
    for kind, items in source.structure.items():
        # A definição de uma função pode ter dado sensível; só o começo identifica o objeto.
        problems += [f"{kind}: falta {item[:120]}" for item in sorted(items - restored.structure[kind])]
        problems += [f"{kind}: sobra {item[:120]}" for item in sorted(restored.structure[kind] - items)]
    # As sequências não seguem a transação: com o banco em uso, o valor copiado pode ser maior, nunca menor.
    problems += [
        f"sequência {name}: {value} na origem, {restored.sequences.get(name)} no restaurado"
        for name, value in source.sequences.items()
        if restored.sequences.get(name, -1) < value
    ]
    return problems


def _check_encryption(
    conn: psycopg.Connection[Any], report: Report, schemas: list[str], existing: set[tuple[str, str]]
) -> None:
    from apps.core import crypto
    from apps.core.fields import encrypted_columns

    read, failed = 0, 0
    for schema, (table, column) in product(schemas, encrypted_columns()):
        if (schema, table) not in existing:
            continue
        query = sql.SQL("SELECT {c} FROM {t} WHERE {c} <> '' LIMIT {n}").format(
            c=sql.Identifier(column), t=sql.Identifier(schema, table), n=sql.Literal(SAMPLE)
        )
        for (token,) in conn.execute(query).fetchall():
            read += 1
            try:
                crypto.decrypt(token)
            except crypto.DecryptionError:
                failed += 1
    report.values["campos_cifrados_lidos"] = read
    if not read:
        report.values["aviso"] = "nenhum campo cifrado gravado: as chaves não foram postas à prova"
    if failed:
        report.problems.append(f"{failed} de {read} campos cifrados não abrem com FIELD_ENCRYPTION_KEYS atual")


def check_content(conn: psycopg.Connection[Any], report: Report, incident_at: datetime | None = None) -> None:
    """O que a comparação de linhas não prova: o sistema consegue usar este banco com as chaves e o código de agora."""
    from django.db.migrations.loader import MigrationLoader

    existing = {
        (r[0], r[1])
        for r in conn.execute("SELECT schemaname, tablename FROM pg_catalog.pg_tables").fetchall()
    }  # fmt: skip
    if ("public", "platform_tenant") not in existing:
        report.problems.append("o banco não tem a tabela de escolas (public.platform_tenant)")
        return
    tenants = [
        r[0]
        for r in conn.execute(
            "SELECT schema_name FROM public.platform_tenant "
            "WHERE status NOT IN ('provisioning', 'failed') AND schema_name <> 'public' ORDER BY 1"
        ).fetchall()
    ]
    schemas = ["public", *tenants]
    report.values["escolas"] = len(tenants)

    expected = set(MigrationLoader(None).disk_migrations or {})
    pending = 0
    for schema in schemas:
        if (schema, "django_migrations") not in existing:
            report.problems.append(f"schema {schema}: ausente ou vazio")
            continue
        applied = conn.execute(
            sql.SQL("SELECT app, name FROM {}").format(sql.Identifier(schema, "django_migrations"))
        ).fetchall()
        pending += len(expected - {(r[0], r[1]) for r in applied})
    # Não é erro: uma cópia de antes do último deploy precisa rodar as migrações antes de abrir.
    report.values["migracoes_a_aplicar"] = pending

    _check_encryption(conn, report, schemas, existing)

    last: datetime | None = None
    for schema in schemas:
        if (schema, "audit_entry_default") in existing:
            query = sql.SQL("SELECT max(occurred_at) FROM {}").format(sql.Identifier(schema, "audit_entry"))
            row = conn.execute(query).fetchone()
            if row and row[0] and (last is None or row[0] > last):
                last = row[0]
    report.values["ultimo_registro_de_auditoria"] = last
    if incident_at and last:
        # Limite superior: sem uso do sistema logo antes do incidente, a perda real é menor.
        report.values["perda_maxima_minutos"] = round((incident_at - last).total_seconds() / 60, 1)


def _timed(report: Report, name: str, call: Callable[[], Any]) -> Any:
    started = time.perf_counter()
    result = call()
    report.values.setdefault("segundos", {})[name] = round(time.perf_counter() - started, 1)
    return result


def harmless(stderr: str) -> bool:
    """Só erros de um cliente mais novo que o servidor: ele ajusta um tempo limite que o servidor não conhece."""
    errors = [line for line in stderr.splitlines() if "error:" in line]
    return bool(errors) and all('unrecognized configuration parameter "transaction_timeout"' in line for line in errors)


def _pg(folder: str, tool: str, *args: str) -> None:
    from django.conf import settings

    db = settings.DATABASES["default"]
    exe = shutil.which(tool, path=folder or None)
    if exe is None:
        raise SystemExit(f"{tool} não encontrado: informe a pasta com --bin ou PG_BIN.")
    # A senha vai pelo ambiente: na linha de comando, apareceria na lista de processos.
    env = {**os.environ, "PGHOST": str(db["HOST"] or ""), "PGPORT": str(db["PORT"] or ""), "PGUSER": str(db["USER"])}
    env["LC_ALL"] = "C"  # mensagens em inglês, para ``harmless``
    if db["PASSWORD"]:
        env["PGPASSWORD"] = str(db["PASSWORD"])
    done = subprocess.run([exe, *args], env=env, capture_output=True, text=True, check=False)
    if done.returncode and not (tool == "pg_restore" and harmless(done.stderr)):
        raise SystemExit(f"{tool} falhou ({done.returncode}): {done.stderr[-1500:]}")


def drill(folder: str, jobs: int, keep: bool) -> int:
    from django.conf import settings

    source_name = str(settings.DATABASES["default"]["NAME"])
    target = f"{source_name}{SUFFIX}"
    report = Report({"origem": source_name, "restaurado": target})
    with connect() as source:
        if source.execute("SELECT 1 FROM pg_database WHERE datname = %s", [target]).fetchone():
            raise SystemExit(f"O banco {target} já existe. Confira o que é antes de apagar: este teste não apaga.")
        size = source.execute("SELECT pg_database_size(current_database())").fetchone()
        report.values["tamanho_mb"] = round(size[0] / 1024**2) if size else None
        work = Path(tempfile.mkdtemp(prefix="alv-restore-"))
        created = False
        try:
            # Uma só fotografia para a cópia e para a comparação, mesmo com o banco em uso.
            source.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
            row = source.execute("SELECT pg_export_snapshot()").fetchone()
            assert row is not None
            before = _timed(report, "leitura_origem", lambda: fingerprint(source))
            dump = str(work / "copia")
            _timed(report, "copia", lambda: _pg(
                folder, "pg_dump", "--format=directory", f"--jobs={jobs}", f"--snapshot={row[0]}",
                "--no-owner", "--no-privileges", f"--file={dump}", source_name,
            ))  # fmt: skip
            source.execute("COMMIT")
            source.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(target)))
            created = True
            # Sem ``--exit-on-error``, para passar pelo aviso de ``harmless``; a comparação abaixo pega o que faltar.
            _timed(report, "restauracao", lambda: _pg(
                folder, "pg_restore", f"--jobs={jobs}", "--no-owner", "--no-privileges",
                f"--dbname={target}", dump,
            ))  # fmt: skip
            with connect(target) as restored:
                after = _timed(report, "conferencia", lambda: fingerprint(restored))
                report.problems += compare(before, after)
                check_content(restored, report)
            report.values["tabelas"] = len(after.tables)
            report.values["linhas"] = sum(count for count, _ in after.tables.values())
        finally:
            # Falha no meio da leitura deixa a transação aberta, e ela impede o DROP.
            source.rollback()
            shutil.rmtree(work, ignore_errors=True)
            if created and not keep:
                source.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(target)))
    return report.emit()


def check(incident_at: datetime | None) -> int:
    from django.conf import settings

    report = Report({"banco": settings.DATABASES["default"]["NAME"]})
    with connect() as conn:
        conn.execute("SET default_transaction_read_only = on")
        check_content(conn, report, incident_at)
    return report.emit()


def _instant(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise argparse.ArgumentTypeError("informe o fuso, ex.: 2027-03-01T14:00:00-03:00")
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser(description="Teste de restauração do backup.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("drill", help="copia, restaura em outro banco e compara")
    run.add_argument("--bin", default=os.environ.get("PG_BIN", ""), help="pasta do pg_dump e do pg_restore")
    run.add_argument("--jobs", type=int, default=4)
    run.add_argument("--keep", action="store_true", help="não apaga o banco restaurado")
    verify = commands.add_parser("check", help="confere um banco já restaurado")
    verify.add_argument("--incident-at", type=_instant, default=None)
    args = parser.parse_args()
    django.setup()
    if args.command == "drill":
        return drill(args.bin, args.jobs, args.keep)
    return check(args.incident_at)


if __name__ == "__main__":
    sys.exit(main())
