"""Mede consultas e tempo de cada leitura da API contra o banco de volume (RNF-DES-01, C9.1).

    DJANGO_SETTINGS_MODULE=config.settings.perf python -m perf.measure [--only texto] [--sql] [--json arquivo]
    DJANGO_SETTINGS_MODULE=config.settings.perf python -m perf.measure --writes

Percorre todos os GET do contrato OpenAPI, no processo, com o primeiro perfil que tenha acesso.
O tempo é de uma requisição por vez: mostra o custo de cada tela, não a capacidade do servidor.
"""

from __future__ import annotations

import argparse
import gc
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

import django

ROLES = ("admin", "director0", "secretary0", "finance0", "dpo0", "prof0", "resp0")
HOST = "perf.alvorvia.localhost"
P95_LIMIT_MS = 300
MANY_QUERIES = 30
#: Fora da medição: Console da plataforma, serviços externos e downloads por token.
SKIP = re.compile(r"/platform/|address-lookup|/documents/files/|/health")
EXTRA = (
    "/api/v1/people/?q=Silva",
    "/api/v1/people/students/?q=Silva",
    "/api/v1/enrollment/enrollments/?q=Silva",
    "/api/v1/enrollment/enrollments/?page=100",
    "/api/v1/finance/installments/?q=Silva",
    "/api/v1/finance/installments/?status=overdue",
    "/api/v1/finance/delinquency/?q=Silva",
    "/api/v1/enrollment/students/?q=Ana",
    "/api/v1/supplies/movements/?q=Item",
    "/api/v1/supplies/movements/?page=100",
    "/api/v1/supplies/requests/?status=pending",
)


def contexts() -> dict[str, str]:
    """Um registro típico para cada parâmetro de rota."""
    from apps.academic.models import GradingScheme, Lesson
    from apps.communication.models import Announcement
    from apps.curriculum.models import Section
    from apps.enrollment.models import Enrollment, ReEnrollmentCampaign
    from apps.finance.models import Installment, PaymentPlan
    from apps.people.models import GuardianshipLink, Student, Teacher

    link = GuardianshipLink.objects.filter(guardian__user__email="resp0@perf.example.com").first()
    assert link is not None  # noqa: S101
    enrollment = Enrollment.objects.get(student_id=link.student_id, status="active")
    student = Student.objects.get(id=link.student_id)
    section = Section.objects.filter(class_group_id=enrollment.class_group_id).select_related("component").first()
    lesson = Lesson.objects.filter(section_id=section.id).first() if section else None
    ids: dict[str, Any] = {
        "student_id": student.id, "person_id": student.person_id, "enrollment_id": enrollment.id,
        "class_group_id": enrollment.class_group_id, "group_id": enrollment.class_group_id,
        "unit_id": enrollment.unit_id, "academic_period_id": enrollment.academic_period_id,
        "period_id": enrollment.academic_period_id, "program_id": enrollment.program_id,
        "curriculum_id": enrollment.curriculum_id, "section_id": section and section.id,
        "subject_id": section and section.component.subject_id, "lesson_id": lesson and lesson.id,
        "scheme_id": GradingScheme.objects.values_list("id", flat=True).first(),
        "announcement_id": Announcement.objects.values_list("id", flat=True).first(),
        "campaign_id": ReEnrollmentCampaign.objects.values_list("id", flat=True).first(),
        "plan_id": PaymentPlan.objects.values_list("id", flat=True).first(),
        "installment_id": Installment.objects.filter(account__enrollment_id=enrollment.id, status="open")
        .values_list("id", flat=True).first(),
        "teacher_id": Teacher.objects.values_list("id", flat=True).first(),
        "full_name": "Ana Alves Silva", "birth_date": "2015-01-01",
    }  # fmt: skip
    return {k: str(v) for k, v in ids.items() if v}


def targets(ids: dict[str, str]) -> tuple[list[str], list[str]]:
    import yaml

    schema = yaml.safe_load((Path(__file__).parents[2] / "docs/api/openapi.yaml").read_text(encoding="utf-8"))
    found, skipped = [], []
    for path, operations in schema["paths"].items():
        if "get" not in operations or SKIP.search(path):
            continue
        required = [p["name"] for p in operations["get"].get("parameters", []) if p.get("required")]
        if missing := [name for name in required if name not in ids]:
            skipped.append(f"{path} (sem {', '.join(missing)})")
            continue
        query = "&".join(f"{name}={ids[name]}" for name in required if f"{{{name}}}" not in path)
        found.append(re.sub(r"{(\w+)}", lambda m: ids[str(m[1])], path) + (f"?{query}" if query else ""))
    return [*found, *EXTRA], skipped


def login(user: str) -> Any:
    from rest_framework.test import APIClient

    from perf.seed import PASSWORD

    client = APIClient(HTTP_HOST=HOST)
    response = client.post(
        "/api/v1/auth/login/", {"login": f"{user}@perf.example.com", "password": PASSWORD}, format="json"
    )
    body = response.json()
    if "access" not in body:
        raise SystemExit(f"Login de {user} recusado: {body}")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    return client


def shape(sql: str) -> str:
    return re.sub(r"'[^']*'|\b\d+\b", "?", sql)[:400]


def measure(clients: dict[str, Any], path: str, show_sql: bool) -> dict[str, Any]:
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    preferred = ("resp0",) if "portal" in path or "/inbox" in path else ()
    preferred = ("prof0",) if re.search(r"my-sections|/today/", path) else preferred
    status, role = 0, ""
    for candidate in (*preferred, *ROLES):
        code = clients[candidate].get(path).status_code
        if code == 200 or status in (0, 403):
            status, role = code, candidate
        if code == 200:
            break
    row: dict[str, Any] = {"path": path, "role": role, "status": status}
    if status != 200:
        return row
    with CaptureQueriesContext(connection) as captured:
        response = clients[role].get(path)
        size = len(response.content) if not response.streaming else 0
        queries = list(captured.captured_queries)  # a requisição seguinte limpa o registro
    repeated, times_repeated = Counter(shape(q["sql"]) for q in queries).most_common(1)[0]
    slowest = max(queries, key=lambda q: float(q["time"]))
    samples: list[float] = []
    began = time.perf_counter()
    while len(samples) < 20 and (len(samples) < 5 or time.perf_counter() - began < 3):
        t0 = time.perf_counter()
        clients[role].get(path)
        samples.append((time.perf_counter() - t0) * 1000)
    samples.sort()
    row |= {
        "queries": len(queries), "repeated": times_repeated, "kb": round(size / 1024),
        "p50": round(median(samples)), "p95": round(samples[min(len(samples) - 1, int(len(samples) * 0.95))]),
        "sql_ms": round(sum(float(q["time"]) for q in queries) * 1000),
    }  # fmt: skip
    if show_sql:
        row["repeated_sql"], row["slowest_sql"] = repeated, f"{slowest['time']}s {slowest['sql'][:3000]}"
    return row


def writes(client: Any) -> None:
    """Chamada e notas de uma turma inteira, com valores que mudam a cada gravação (limite: p95 de 600 ms)."""
    base = "/api/v1/academic"
    section = client.get(f"{base}/my-sections/").json()[0]["id"]
    sheet = client.get(f"{base}/sections/{section}/grades/").json()
    lessons = client.get(f"{base}/sections/{section}/").json()["lessons"]
    first, last = sheet["stage"]["start_date"], sheet["stage"]["end_date"]
    lesson = next(x["id"] for x in lessons if first <= x["date"] <= last and x["attendance_taken_at"])
    roster = [r["section_enrollment_id"] for r in client.get(f"{base}/lessons/{lesson}/").json()["roster"]]
    column = sheet["assessments"][0]["id"]

    def attendance(turn: int) -> Any:
        status = ("present", "absent")[turn % 2]
        entries = [{"section_enrollment_id": x, "status": status, "justification": ""} for x in roster]
        return client.put(f"{base}/lessons/{lesson}/attendance/", {"entries": entries, "reason": ""}, format="json")

    def grades(turn: int) -> Any:
        scores = [
            {"assessment_id": column, "section_enrollment_id": x, "value": str(5 + turn % 5), "is_exempt": False}
            for x in roster
        ]
        body = {"stage_id": sheet["stage"]["id"], "scores": scores, "records": [], "reason": ""}
        return client.put(f"{base}/sections/{section}/grades/", body, format="json")

    for name, call in (("chamada", attendance), ("notas", grades)):
        samples = []
        for turn in range(30):
            t0 = time.perf_counter()
            response = call(turn)
            samples.append((time.perf_counter() - t0) * 1000)
            if response.status_code != 200:
                raise SystemExit(f"{name}: HTTP {response.status_code} {response.content.decode()[:500]}")
        samples.sort()
        sys.stdout.write(f"{name} de {len(roster)} alunos: p50 {median(samples):.0f} ms, p95 {samples[28]:.0f} ms\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", default="", help="só os caminhos que contêm este texto (regex)")
    parser.add_argument("--sql", action="store_true", help="mostra a consulta mais repetida e a mais lenta")
    parser.add_argument("--json", help="grava o resultado neste arquivo")
    parser.add_argument("--writes", action="store_true", help="mede a gravação da chamada e das notas")
    options = parser.parse_args()
    django.setup()
    from django.conf import settings
    from django_tenants.utils import schema_context

    if not settings.DATABASES["default"]["NAME"].endswith("_perf"):
        raise SystemExit("Use DJANGO_SETTINGS_MODULE=config.settings.perf.")
    if options.writes:
        writes(login("prof0"))
        return
    with schema_context("t_perf"):
        ids = contexts()
    paths, skipped = targets(ids)
    clients = {role: login(role) for role in ROLES}
    # Como o servidor de produção faz ao subir (gunicorn.conf.py): a coleta de lixo não entra na medida.
    gc.collect()
    gc.freeze()
    rows = [measure(clients, p, options.sql) for p in paths if re.search(options.only, p)]
    names = {value: f"{{{key}}}" for key, value in ids.items() if len(value) == 36}
    for row in rows:
        row["path"] = re.sub(r"[0-9a-f-]{36}", lambda m: names.get(m[0], m[0]), row["path"])
    out = sys.stdout.write
    out(f"{'p95':>6} {'p50':>6} {'sql':>5} {'cons':>5} {'rep':>4} {'KB':>5}  perfil     caminho\n")
    for r in sorted((r for r in rows if "p95" in r), key=lambda r: -r["p95"]):
        mark = "!" if r["p95"] > P95_LIMIT_MS or r["queries"] > MANY_QUERIES else " "
        out(f"{r['p95']:>6} {r['p50']:>6} {r['sql_ms']:>5} {r['queries']:>5} {r['repeated']:>4} {r['kb']:>5} {mark}"
            f"{r['role']:<10} {r['path']}\n")  # fmt: skip
        if options.sql:
            out(f"         repetida: {r['repeated_sql']}\n         mais lenta: {r['slowest_sql']}\n")
    for r in rows:
        if "p95" not in r:
            out(f"   sem medida: HTTP {r['status']} {r['path']}\n")
    out("".join(f"   sem medida: {text}\n" for text in skipped))
    if options.json:
        Path(options.json).write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
