"""Carga simultânea por HTTP (RNF-DES-02, go/no-go nº 2; docs/arquitetura/teste-de-carga.md).

    python -m perf.load --url http://api:8000 --tenant perf --rates 10,20,30 --seconds 120   # tarefa avulsa no staging

As requisições saem em ritmo fixo, com ou sem resposta da anterior, e o tempo conta do instante em que deveriam sair:
assim, um servidor travado aparece no resultado. Usa a escola de ``perf.seed``. Recusa a produção.
Na máquina de desenvolvimento, ``--serve 4`` sobe quatro processos que atendem uma requisição por vez, como o gunicorn.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

PASSWORD = "Volume-de-teste-2026"  # noqa: S105 — a mesma de perf.seed, só em bancos descartáveis
A = "/api/v1"
READ_MS, WRITE_MS, P99_MS = 300, 600, 800
MAX_ERRORS = 0.001
SAFE_HOST = re.compile(r"(^|[.-])(staging|perf|localhost|dev|test)([.-]|$)|^127\.0\.0\.1$")
#: Perfil, peso e telas de uma visita. Pesos: suposição até haver uso real (A VALIDAR com o piloto).
JOURNEYS: dict[str, tuple[int, tuple[str, ...]]] = {
    "resp": (60, ("/portal/context/", "/academic/portal/students/{student}/summary/",
                  "/academic/portal/students/{student}/frequency/", "/academic/portal/students/{student}/report-cards/",
                  "/finance/portal/students/{student}/installments/", "/communication/inbox/")),
    "prof": (25, ("/academic/my-sections/", "/academic/sections/{section}/", "/academic/sections/{section}/grades/",
                  "/communication/inbox/summary/", "PUT chamada")),
    "secretary": (8, ("/people/students/", "/people/students/?q=Silva", "/enrollment/enrollments/",
                      "/enrollment/enrollments/summary/")),
    "finance": (4, ("/finance/installments/", "/finance/installments/?status=overdue", "/finance/delinquency/")),
    "director": (3, ("/academic/overview/", "/academic/charts/", "/finance/monthly/",
                     "/enrollment/enrollments/summary/")),
}  # fmt: skip


class Session:
    """Uma pessoa com sessão aberta e os registros que ela usa."""

    def __init__(self, base: str, school: dict[str, str], role: str, number: int) -> None:
        self.role, self.base, self.school = role, base, school
        self.http = requests.Session()
        self.http.headers.update(school)
        body = self.http.post(
            f"{base}{A}/auth/login/",
            json={"login": f"{role}{number}@perf.example.com", "password": PASSWORD}, timeout=60,
        ).json()  # fmt: skip
        if "access" not in body:
            raise SystemExit(f"Login de {role}{number} não concluído: {body}. Use uma escola sem MFA obrigatório.")
        self.auth = {"Authorization": f"Bearer {body['access']}"}
        self.ids: dict[str, str] = {}
        self.attendance: tuple[str, dict[str, Any]] | None = None
        if role == "resp":
            self.ids["student"] = self.get("/portal/context/")["students"][0]["id"]
        if role == "prof":
            self.ids["section"] = self.get("/academic/my-sections/")[0]["id"]
            lesson = next(x for x in self.get(f"/academic/sections/{self.ids['section']}/")["lessons"]
                          if x["attendance_taken_at"])  # fmt: skip
            roster = self.get(f"/academic/lessons/{lesson['id']}/")["roster"]
            entries = [{"section_enrollment_id": r["section_enrollment_id"], "status": "present", "justification": ""}
                       for r in roster]  # fmt: skip
            self.attendance = (f"/academic/lessons/{lesson['id']}/attendance/", {"entries": entries, "reason": "carga"})

    def get(self, path: str) -> Any:
        return self.http.get(f"{self.base}{A}{path}", headers=self.auth, timeout=60).json()


class Sample:
    __slots__ = ("code", "ms", "name", "write")

    def __init__(self, name: str, ms: float, code: int, write: bool) -> None:
        self.name, self.ms, self.code, self.write = name, ms, code, write


def percentile(values: list[float], pct: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * pct))] if values else 0.0


local = threading.local()


class Balancer:
    """Entrega ao endereço com menos pedidos em andamento, como a fila comum do gunicorn entrega ao processo livre."""

    def __init__(self, bases: list[str]) -> None:
        self.busy, self.lock = dict.fromkeys(bases, 0), threading.Lock()

    def take(self) -> str:
        with self.lock:
            base = min(self.busy, key=lambda b: (self.busy[b], random.random()))
            self.busy[base] += 1
            return base

    def give(self, base: str) -> None:
        with self.lock:
            self.busy[base] -= 1


def fire(session: Session, balancer: Balancer, step: str, planned: float) -> Sample:
    """Cada linha de execução mantém as próprias conexões; a sessão é só o cabeçalho."""
    http = getattr(local, "http", None)
    if http is None:
        http = local.http = requests.Session()
    base, headers = balancer.take(), {**session.school, **session.auth}
    write = step.startswith("PUT")
    try:
        if write and session.attendance:
            path, body = session.attendance
            body = {**body, "entries": [e | {"status": random.choice(("present", "absent"))} for e in body["entries"]]}
            code = http.put(f"{base}{A}{path}", json=body, headers=headers, timeout=30).status_code
        else:
            code = http.get(f"{base}{A}{step.format(**session.ids)}", headers=headers, timeout=30).status_code
    except requests.RequestException:
        code = 0
    finally:
        balancer.give(base)
    return Sample(step, (time.perf_counter() - planned) * 1000, code, write)


def warm(people: dict[str, list[Session]], bases: list[str]) -> None:
    """Cada tela uma vez em cada processo: mede o sistema em uso, não a primeira visita depois do deploy."""
    jobs = [(people[r][0], Balancer([b]), s, 0.0) for b in bases for r in people for s in JOURNEYS[r][1]]
    with ThreadPoolExecutor(len(bases)) as pool:
        list(pool.map(lambda job: fire(*job), jobs))


def stage(people: dict[str, list[Session]], bases: list[str], rate: float, seconds: int) -> dict[str, Any]:
    roles, weights = list(people), [JOURNEYS[r][0] for r in people]
    futures, balancer, began = [], Balancer(bases), time.perf_counter()
    with ThreadPoolExecutor(min(600, int(rate * 10) + 20)) as pool:
        for i in range(int(rate * seconds)):
            planned = began + i / rate
            if (wait := planned - time.perf_counter()) > 0:
                time.sleep(wait)
            role = random.choices(roles, weights)[0]
            session, step = random.choice(people[role]), random.choice(JOURNEYS[role][1])
            futures.append(pool.submit(fire, session, balancer, step, planned))
        samples = [f.result() for f in futures]
    took = time.perf_counter() - began
    errors = [s for s in samples if s.code >= 500 or s.code in (0, 429)]
    wrong = Counter(f"{s.code} {s.name}" for s in samples if s.code != 200)
    reads, writes = [s.ms for s in samples if not s.write], [s.ms for s in samples if s.write]
    by_step: dict[str, list[float]] = defaultdict(list)
    for s in samples:
        by_step[s.name].append(s.ms)
    result: dict[str, Any] = {
        "ritmo": rate, "atendidas_por_s": round(len(samples) / took, 1), "total": len(samples),
        "erros_pct": round(100 * len(errors) / len(samples), 2),
        "leitura_p50": round(percentile(reads, 0.5)), "leitura_p95": round(percentile(reads, 0.95)),
        "leitura_p99": round(percentile(reads, 0.99)), "gravacao_p95": round(percentile(writes, 0.95)),
        "outras_respostas": dict(wrong.most_common(5)),
        "p95_por_tela": {k: round(percentile(v, 0.95)) for k, v in sorted(by_step.items())},
    }  # fmt: skip
    result["dentro_da_meta"] = (
        result["leitura_p95"] <= READ_MS and result["leitura_p99"] <= P99_MS and result["gravacao_p95"] <= WRITE_MS
        and len(errors) <= MAX_ERRORS * len(samples) and not wrong
    )  # fmt: skip
    return result


def serve_one(port: int, threads: int) -> None:
    """Um processo com ``threads`` linhas fixas (uma, como o gunicorn). O ``runserver`` abre uma conexão de banco
    por requisição simultânea e esgota o PostgreSQL."""
    import gc
    from socketserver import TCPServer
    from wsgiref.simple_server import WSGIRequestHandler, WSGIServer

    import django
    from django.core.wsgi import get_wsgi_application

    django.setup()
    application = get_wsgi_application()

    class Server(WSGIServer):
        request_queue_size = 2048

        def server_bind(self) -> None:
            TCPServer.server_bind(self)
            self.server_name, self.server_port = "127.0.0.1", port
            self.setup_environ()

        def process_request(self, request: Any, client_address: Any) -> None:
            pool.submit(self.answer, request, client_address)

        def answer(self, request: Any, client_address: Any) -> None:
            try:
                self.finish_request(request, client_address)
            finally:
                self.shutdown_request(request)

    pool = ThreadPoolExecutor(threads)

    class Handler(WSGIRequestHandler):
        def log_message(self, *args: Any) -> None:
            pass

    from importlib import import_module

    import_module("config.urls_tenant")
    gc.collect()
    gc.freeze()
    server = Server(("127.0.0.1", port), Handler)

    def buffered(environ: dict[str, Any], start_response: Any) -> Any:
        # Sem ler o corpo de um pedido recusado, o Windows derruba a conexão antes da resposta.
        environ["wsgi.input"] = io.BytesIO(environ["wsgi.input"].read(int(environ.get("CONTENT_LENGTH") or 0)))
        return application(environ, start_response)

    server.set_app(buffered)
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="", help="endereço da API; dispensado com --serve")
    parser.add_argument("--host", default="perf.alvorvia.localhost", help="endereço da escola (cabeçalho Host)")
    parser.add_argument("--tenant", default="", help="código da escola, no staging: vai no cabeçalho X-Tenant")
    parser.add_argument("--serve", type=int, default=0, help="ensaio local: quantos processos subir")
    parser.add_argument("--rates", default="10,20,40", help="requisições por segundo de cada degrau")
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--people", type=int, default=40, help="sessões de famílias; as demais são proporcionais")
    parser.add_argument("--json", help="grava os resultados neste arquivo")
    parser.add_argument("--worker", type=int, metavar="PORTA", help="só atende nesta porta (usado por --serve)")
    parser.add_argument("--threads", type=int, default=1, help="linhas de execução de --worker")
    options = parser.parse_args()
    if options.worker:
        serve_one(options.worker, options.threads)
        return
    name, stage_ = urlparse(options.url).hostname or "", os.environ.get("ALVORVIA_ENVIRONMENT", "")
    # Dentro da rede, a API se chama "api" em todo ambiente: aí quem diz se é teste é a variável do ambiente.
    if not options.serve and not (SAFE_HOST.search(name) or (name == "api" and stage_ in ("dev", "staging"))):
        raise SystemExit("O endereço precisa ser de teste (staging, perf, dev ou desta máquina).")
    school = {"X-Tenant": options.tenant} if options.tenant else {"Host": options.host}
    ports = [8040 + i for i in range(options.serve)]
    workers = [subprocess.Popen([sys.executable, "-m", "perf.load", "--worker", str(p)]) for p in ports]  # noqa: S603
    bases = [f"http://127.0.0.1:{p}" for p in ports] or [options.url.rstrip("/")]
    try:
        for base in bases:
            for _ in range(90):
                try:
                    requests.get(f"{base}/healthz", timeout=5)
                    break
                except requests.RequestException:
                    time.sleep(1)
        amounts = {"resp": options.people, "prof": min(24, max(4, options.people // 3)), "secretary": 3, "finance": 3,
                   "director": 3}  # fmt: skip
        jobs = [(role, n) for role, total in amounts.items() for n in range(total)]
        with ThreadPoolExecutor(8) as pool:
            sessions = list(pool.map(lambda j: Session(bases[j[1] % len(bases)], school, *j), jobs))
        people: dict[str, list[Session]] = defaultdict(list)
        for session in sessions:
            people[session.role].append(session)
        warm(people, bases)
        results = []
        for rate in [float(r) for r in options.rates.split(",")]:
            results.append(stage(people, bases, rate, options.seconds))
            sys.stdout.write(json.dumps(results[-1], ensure_ascii=False) + "\n")
            sys.stdout.flush()
    finally:
        for worker in workers:
            worker.terminate()
    if options.json:
        Path(options.json).write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
