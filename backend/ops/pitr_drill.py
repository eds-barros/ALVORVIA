"""Ensaio de perda e tempo de recuperação com recuperação pontual (RNF-DIS-02, go/no-go nº 4).

    DATABASE_URL=<banco de teste> python -m ops.pitr_drill --bin <pasta-do-postgresql> [--archive-seconds 60]

Cria um PostgreSQL próprio em pasta temporária, com o WAL arquivado como no RDS, carrega nele uma cópia do banco e grava
um sinal por segundo. Depois:

1. **perda da instância:** derruba o servidor sem aviso, descarta os dados e recupera só da cópia e do arquivo de WAL.
   A diferença entre a queda e o último sinal recuperado é a perda (RPO); do início da recuperação ao banco conferido, o
   tempo (RTO);
2. **volta no tempo:** recupera um instante anterior a um "erro" e confere que nada depois dele voltou.

Mostra que o procedimento funciona e do que cada número depende. Não mede o RDS: lá valem o envio de WAL da AWS, a
criação da instância e a troca do endereço.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import django
import psycopg

EXE = ".exe" if os.name == "nt" else ""
USER = "ensaio"
#: Segundos entre o instante pedido e o último sinal recuperado: o sinal sai a cada segundo.
NEAR = 5


class Cluster:
    def __init__(self, binaries: Path, root: Path, archive: Path, port: int) -> None:
        self.bin, self.root, self.archive, self.port = binaries, root, archive, port

    def tool(self, name: str, *args: str) -> None:
        done = subprocess.run(
            [str(self.bin / f"{name}{EXE}"), *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE if name != "pg_ctl" else subprocess.DEVNULL, check=False,
        )  # fmt: skip
        if done.returncode:
            raise SystemExit(f"{name}: {(done.stderr or b'').decode(errors='replace')[-800:]}")

    def start(self) -> None:
        # Recuperar pode levar minutos: ``-w`` espera até o servidor aceitar conexões.
        self.tool("pg_ctl", "start", "-w", "-t", "1800", "-D", str(self.root), "-l", str(self.root / "servidor.log"))

    def stop(self, mode: str = "fast") -> None:
        self.tool("pg_ctl", "stop", "-w", "-m", mode, "-D", str(self.root))

    def connect(self, name: str = "postgres") -> psycopg.Connection[Any]:
        return psycopg.connect(host="127.0.0.1", port=self.port, user=USER, dbname=name, autocommit=True)

    def write_conf(self, text: str) -> None:
        with (self.root / "postgresql.auto.conf").open("a", encoding="utf-8") as conf:
            conf.write(text)


def quoted(path: Path) -> str:
    return str(path).replace("\\", "\\\\") if os.name == "nt" else str(path)


def archive_conf(cluster: Cluster, seconds: int) -> str:
    copy = 'copy "%p" "{}\\\\%f"' if os.name == "nt" else 'test ! -f "{0}/%f" && cp "%p" "{0}/%f"'
    return (
        f"port = {cluster.port}\nlisten_addresses = '127.0.0.1'\nwal_level = replica\narchive_mode = on\n"
        f"archive_command = '{copy.format(quoted(cluster.archive))}'\narchive_timeout = {seconds}\n"
        "max_wal_size = 2GB\n"
    )


class Heartbeat(threading.Thread):
    """Um registro por segundo, confirmado: o último que volta diz até onde o banco foi recuperado."""

    def __init__(self, cluster: Cluster) -> None:
        super().__init__(daemon=True)
        self.cluster, self.last, self.running = cluster, None, True

    def run(self) -> None:
        try:
            with self.cluster.connect() as conn:
                while self.running:
                    row = conn.execute("INSERT INTO sinal DEFAULT VALUES RETURNING em").fetchone()
                    self.last = row[0] if row else None
                    time.sleep(1)
        except psycopg.Error:
            return  # o servidor caiu, como esperado


def recover(source: Path, target: Cluster, archive: Path, until: datetime | None) -> float:
    """Da cópia e do arquivo de WAL até o servidor aceitar conexões. Devolve os segundos."""
    began = time.perf_counter()
    shutil.copytree(source, target.root)
    copy = 'copy "{}\\\\%f" "%p"' if os.name == "nt" else 'cp "{}/%f" "%p"'
    goal = f"recovery_target_time = '{until.isoformat()}'\nrecovery_target_action = 'promote'\n" if until else ""
    target.write_conf(
        f"port = {target.port}\narchive_mode = off\nrestore_command = '{copy.format(quoted(archive))}'\n{goal}"
    )
    (target.root / "recovery.signal").touch()
    target.start()
    with target.connect() as conn:
        while conn.execute("SELECT pg_is_in_recovery()").fetchone() == (True,):
            time.sleep(0.5)
    return time.perf_counter() - began


def check(cluster: Cluster, database: str) -> tuple[float, dict[str, Any], list[str]]:
    from ops.restore_drill import Report, check_content

    began, report = time.perf_counter(), Report()
    with cluster.connect(database) as conn:
        check_content(conn, report)
    return time.perf_counter() - began, report.values, report.problems


def last_signal(cluster: Cluster) -> datetime:
    with cluster.connect() as conn:
        row = conn.execute("SELECT max(em) FROM sinal").fetchone()
    if row is None or row[0] is None:
        raise SystemExit("Nenhum sinal recuperado.")
    return row[0]  # type: ignore[no-any-return]


def main() -> None:  # noqa: PLR0915 — um roteiro, lido de cima para baixo
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", required=True, type=Path)
    parser.add_argument("--archive-seconds", type=int, default=60, help="intervalo máximo entre envios de WAL")
    parser.add_argument("--port", type=int, default=54390)
    options = parser.parse_args()
    django.setup()
    from django.conf import settings

    db = settings.DATABASES["default"]
    source = ["-h", str(db["HOST"]), "-p", str(db["PORT"]), "-U", str(db["USER"])]
    os.environ["PGPASSWORD"] = str(db.get("PASSWORD") or "")
    out: dict[str, Any] = {"arquivamento_s": options.archive_seconds}
    work = Path(tempfile.mkdtemp(prefix="alv-pitr-"))
    main_, lost, past = (Cluster(options.bin, work / n, work / "wal", options.port + i)
                         for i, n in enumerate(("principal", "recuperado", "passado")))  # fmt: skip
    started: list[Cluster] = []
    try:
        (work / "wal").mkdir()
        main_.tool("initdb", "-D", str(main_.root), "-U", USER, "-E", "UTF8", "--locale=C", "-A", "trust")
        main_.write_conf(archive_conf(main_, options.archive_seconds))
        main_.start()
        started.append(main_)
        dump, here = work / "copia", ["-h", "127.0.0.1", "-p", str(main_.port), "-U", USER]
        main_.tool("pg_dump", *source, "-Fd", "-j", "4", "-f", str(dump), str(db["NAME"]))
        main_.tool("createdb", *here, "escola")
        main_.tool("pg_restore", *here, "-j", "4", "--no-owner", "--no-privileges", "-d", "escola", str(dump))
        with main_.connect() as conn:
            conn.execute("CREATE TABLE sinal (id bigserial, em timestamptz NOT NULL DEFAULT clock_timestamp())")
            size = conn.execute("SELECT pg_database_size('escola')").fetchone()
        out["banco_mb"] = round(size[0] / 2**20) if size else 0
        base = work / "base"
        began = time.perf_counter()
        main_.tool("pg_basebackup", *here, "-D", str(base), "-X", "none", "-c", "fast")
        out["copia_base_s"] = round(time.perf_counter() - began, 1)

        beat = Heartbeat(main_)
        beat.start()
        time.sleep(options.archive_seconds * 1.5)
        good = datetime.now(UTC)
        with main_.connect() as conn:
            time.sleep(1)
            conn.execute("CREATE TABLE erro_do_operador (id int)")
        time.sleep(options.archive_seconds * 1.1)
        crash = datetime.now(UTC)
        main_.stop("immediate")
        started.remove(main_)
        beat.running = False
        shutil.rmtree(main_.root)  # a instância não existe mais: só restam a cópia e o WAL arquivado

        took = recover(base, lost, work / "wal", None)
        started.append(lost)
        checked, values, problems = check(lost, "escola")
        out["perda_da_instancia"] = {
            "perda_s": round((crash - last_signal(lost)).total_seconds(), 1), "recuperacao_s": round(took, 1),
            "conferencia_s": round(checked, 1), "conferencia": values, "problemas": problems,
        }  # fmt: skip
        lost.stop()
        started.remove(lost)

        took = recover(base, past, work / "wal", good)
        started.append(past)
        with past.connect() as conn:
            table = conn.execute("SELECT to_regclass('erro_do_operador')").fetchone()
        behind = (good - last_signal(past)).total_seconds()
        checked, _, more = check(past, "escola")
        out["volta_no_tempo"] = {
            "recuperacao_s": round(took, 1), "conferencia_s": round(checked, 1), "erro_voltou": table != (None,),
            "distancia_do_instante_s": round(behind, 1), "problemas": more,
        }  # fmt: skip
        problems = [*problems, *more]
        passed = not problems and table == (None,) and 0 <= behind < NEAR
        out["resultado"] = "ok" if passed else "falha"
    finally:
        for cluster in started:
            cluster.stop("immediate")
        shutil.rmtree(work, ignore_errors=True)
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n")
    sys.exit(0 if out.get("resultado") == "ok" else 1)


if __name__ == "__main__":
    main()
