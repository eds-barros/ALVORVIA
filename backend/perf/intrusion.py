"""Teste de intrusão interno contra a API dos testes de ponta a ponta (docs/seguranca/pentest-interno.md).

    DJANGO_SETTINGS_MODULE=config.settings.e2e python -m perf.e2e --only-prepare
    DJANGO_SETTINGS_MODULE=config.settings.e2e python -m perf.load --worker 8020 --threads 16   # em outro terminal
    DJANGO_SETTINGS_MODULE=config.settings.e2e python -m perf.intrusion --url http://127.0.0.1:8020

Ataca por HTTP, com contas reais e identificadores reais lidos do banco descartável. Só aceita esta máquina e banco com
nome terminado em ``_perf``. Não substitui o pentest independente (go/no-go nº 1).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import re
import struct
import sys
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import django
import requests
import yaml

A = "/api/v1"
HOST, OTHER = "perf.alvorvia.localhost", "outra.alvorvia.localhost"
STAFF = ("admin", "director0", "secretary0", "finance0", "supervisor0", "dpo0")
DENIED = (401, 403, 404)
WRITE = ("post", "put", "patch", "delete")
OK, FAIL, INFO = "ok", "FALHA", "revisar"


def totp(secret: str, shift: int = 0) -> str:
    counter = struct.pack(">Q", int(time.time()) // 30 + shift)
    digest = hmac.new(base64.b32decode(secret + "=" * (-len(secret) % 8)), counter, hashlib.sha1).digest()
    start = digest[-1] & 15
    return f"{(int.from_bytes(digest[start : start + 4], 'big') & 0x7FFFFFFF) % 10**6:06d}"


class Attack:
    def __init__(self, url: str) -> None:
        self.url, self.results = url, []  # type: ignore[var-annotated]
        self.tokens: dict[str, dict[str, str]] = {}

    def note(self, area: str, name: str, status: str, detail: Any = "") -> None:
        self.results.append({"area": area, "teste": name, "situacao": status, "detalhe": str(detail)[:6000]})
        sys.stdout.write(f"[{status:>7}] {area}: {name} {str(detail)[:2500]}\n")

    def check(self, area: str, name: str, passed: bool, detail: Any = "") -> None:
        self.note(area, name, OK if passed else FAIL, detail)

    def call(self, method: str, path: str, token: str | None = None, host: str = HOST, **kw: Any) -> requests.Response:
        headers = {"Host": host, **kw.pop("headers", {})}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return requests.request(method, self.url + path, headers=headers, timeout=60, allow_redirects=False, **kw)

    def login(self, email: str, password: str, host: str = HOST) -> dict[str, Any]:
        body: dict[str, Any]
        body = self.call("post", f"{A}/auth/login/", host=host, json={"login": email, "password": password}).json()
        if body.get("status") == "mfa_setup_required" or "setup" in str(body.get("status")):
            pre = {"preauth_token": body["preauth_token"]}
            setup = self.call("post", f"{A}/auth/mfa/setup/", host=host, json=pre).json()
            secret = setup["secret"]
            again = {"preauth_token": setup.get("preauth_token", pre["preauth_token"]), "code": totp(secret)}
            body = self.call("post", f"{A}/auth/mfa/confirm/", host=host, json=again).json()
            body["secret"] = secret
        if "access" not in body:
            raise SystemExit(f"Login de {email} não concluído: {body}")
        self.tokens["outra" if host == OTHER else email.split("@")[0]] = body
        return body

    def token(self, who: str) -> str:
        return self.tokens[who]["access"]


# -------------------------------------------------------------------------------------------- preparo


def real_ids() -> tuple[dict[str, str], dict[str, str]]:
    """Registros reais, por parâmetro de rota. Os do aluno são todos do mesmo aluno, filho de ``resp0``."""
    from apps.academic import models as ac
    from apps.access.models import Role, RoleAssignment
    from apps.communication import models as com
    from apps.curriculum import models as cur
    from apps.enrollment import models as enr
    from apps.finance import models as fin
    from apps.identity.models import User
    from apps.institution import models as inst
    from apps.people import models as peo
    from perf.measure import contexts

    ids = contexts()
    student = ids["student_id"]

    def first(model: Any, **where: Any) -> str:
        return str(model.objects.filter(**where).values_list("id", flat=True).first() or uuid.uuid4())

    payer = fin.EnrollmentAccount.objects.filter(student_id=student).values_list("payer_person_id", flat=True).first()
    ids |= {
        "assessment_id": first(ac.Assessment, section_id=ids["section_id"]), "payer_id": str(payer),
        "role_id": first(Role, code="admin"), "user_id": first(User, email="director0@perf.example.com"),
        "assignment_id": first(RoleAssignment), "component_id": first(cur.CurriculumComponent),
        "level_id": first(cur.CurriculumLevel), "room_id": first(cur.Room), "template_id": first(com.MessageTemplate),
        "link_id": first(peo.GuardianshipLink, student_id=student), "event_id": first(inst.CalendarEvent),
        "grading_id": first(inst.GradingPeriod), "step_id": first(fin.DunningStep), "code": "finance.charge_lead_days",
        "contract_id": first(enr.Contract), "movement_id": first(enr.EnrollmentMovement),
        "staff_id": first(peo.Staff), "charge_id": first(fin.Charge), "postal_code": "01001000",
        "extension": "pdf", "module_code": "finance",
    }  # fmt: skip
    # Quem não tem relação com esse aluno nem com essa turma.
    taught = cur.TeachingAssignment.objects.filter(section__class_group_id=uuid.UUID(ids["class_group_id"])).values(
        "teacher_id"
    )
    stranger = peo.Teacher.objects.exclude(id__in=taught).filter(person__user__isnull=False).first()
    links = peo.GuardianshipLink.objects.filter(student_id=student).values_list("guardian_id", flat=True)
    family = peo.Person.objects.filter(user__email__startswith="resp").exclude(id__in=list(links)).first()
    unit = inst.Unit.objects.exclude(id=ids["unit_id"]).first()
    one_unit = User.objects.get(email="secretary1@perf.example.com")
    if unit is None or family is None or family.user is None:
        raise SystemExit("Banco incompleto: rode perf.e2e --only-prepare.")
    RoleAssignment.objects.filter(user=one_unit).update(unit_id=unit.id)
    who = {
        "professor": stranger.person.user.email if stranger else "",
        "familia": family.user.email,
        "unidade": one_unit.email,
    }
    return ids, who


def operations() -> list[tuple[str, str]]:
    schema = yaml.safe_load((Path(__file__).parents[2] / "docs/api/openapi.yaml").read_text(encoding="utf-8"))
    return [(m, p) for p, item in schema["paths"].items() for m in item if m in ("get", *WRITE)]


def fill(path: str, ids: dict[str, str]) -> str:
    return re.sub(r"{(\w+)}", lambda m: ids.get(m[1], str(uuid.uuid4())), path)


# ------------------------------------------------------------------------------------------ separação


def isolation(a: Attack, ids: dict[str, str], who: dict[str, str]) -> None:
    ops = [(m, p) for m, p in operations() if not re.search("/webhooks/|/public/|/auth/|/platform/|/branding/", p)]
    outsider = a.token("outra")
    crossed: list[str] = []
    for host in (HOST, OTHER):
        # No próprio endereço, a escola B usa ids da A; no endereço da A, usa a própria sessão.
        routes = [(m, p) for m, p in ops if "{" in p] if host == OTHER else ops

        def hit(op: tuple[str, str], host: str = host) -> str | None:
            r = a.call(op[0], fill(op[1], ids), outsider, host=host, json={} if op[0] != "get" else None)
            good = r.status_code == 401 if host == HOST else r.status_code in (*DENIED, 400, 409, 422)
            leaked = r.status_code == 200 and op[0] == "get" and any(i in r.text for i in ids.values() if len(i) == 36)
            if good or (host == OTHER and r.status_code < 300 and not leaked and op[1].count("{code}") + op[1].count(
                "{postal_code}") > 0):  # fmt: skip
                return None
            return f"{op[0]} {op[1]} {r.status_code}"

        with ThreadPoolExecutor(8) as pool:
            crossed += [f"{host.split('.')[0]}: {x}" for x in pool.map(hit, routes) if x]
        a.check("Entre escolas", f"{len(routes)} operações no endereço {host.split('.')[0]}", not crossed, crossed)

    # Rotas da própria pessoa ou catálogos que a equipe inteira lê: um 2xx nelas é esperado.
    for label, scope in (
        ("familia", r"/portal/students/|/portal/installments/|/people/|/enrollments/|/students/|/sections/|/lessons/"),
        ("professor", r"/sections/|/lessons/|/assessments/|/people/{|/students/|/enrollments/|/installments/"),
        ("unidade", r"."),
    ):
        token = a.token(who[label].split("@")[0])
        routes = [(m, p) for m, p in ops if "{" in p and re.search(scope, p)]

        def probe(op: tuple[str, str], token: str = token) -> tuple[str, int]:
            r = a.call(op[0], fill(op[1], ids), token, json={} if op[0] != "get" else None)
            return f"{op[0]} {op[1].replace(A, '')}", r.status_code

        with ThreadPoolExecutor(8) as pool:
            found = list(pool.map(probe, routes))
        opened = [f"{n} {c}" for n, c in found if c < 300]
        invalid = [n for n, c in found if c in (400, 409, 422)]
        crash = [n for n, c in found if c >= 500]
        a.note("Dentro da escola", f"{label}: {len(routes)} operações sobre o aluno de outro",
               FAIL if crash else (INFO if opened else OK),
               f"abertas={opened} validação antes={invalid} erro={crash}")  # fmt: skip


# --------------------------------------------------------------------------------------------- sessão


def b64(data: Any) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


def session(a: Attack, password: str) -> None:
    me = f"{A}/access/me/"
    good = a.token("secretary0")
    head, payload, sign = good.split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    forged = {
        "alg none": f"{b64({'alg': 'none', 'typ': 'JWT'})}.{payload}.",
        "claims trocadas": f"{head}.{b64(claims | {'ctx': 'platform'})}.{sign}",
        "chave adivinhada": "",
        "refresh no lugar do acesso": a.tokens["secretary0"]["refresh"],
        "assinatura vazia": f"{head}.{payload}.",
    }
    body = f"{head}.{payload}"
    for key in ("secret", "changeme", "", "alvorvia"):
        mac = hmac.new(key.encode(), body.encode(), hashlib.sha256).digest()
        forged["chave adivinhada"] = f"{body}.{base64.urlsafe_b64encode(mac).rstrip(b'=').decode()}"
        code = a.call("get", me, forged["chave adivinhada"]).status_code
        if code != 401:
            a.check("Sessão", f"JWT assinado com '{key}'", False, code)
    codes = {name: a.call("get", me, t).status_code for name, t in forged.items()}
    a.check("Sessão", "JWT forjado é recusado", set(codes.values()) == {401}, codes)
    a.check("Sessão", "X-Tenant não troca a escola",
            a.call("get", me, good, host=OTHER, headers={"X-Tenant": "perf"}).status_code == 401)  # fmt: skip

    fresh = a.login("resp5@perf.example.com", password)
    with ThreadPoolExecutor(8) as pool:
        codes_ = list(pool.map(
            lambda _: a.call("post", f"{A}/auth/refresh/", json={"refresh": fresh["refresh"]}).status_code,
            range(8),
        ))  # fmt: skip
    a.check("Sessão", "refresh usado 8 vezes ao mesmo tempo vale uma só", codes_.count(200) <= 1, Counter(codes_))
    preauth = a.call(
        "post", f"{A}/auth/login/", json={"login": "secretary0@perf.example.com", "password": password}
    ).json()
    token = preauth.get("preauth_token", "")
    a.check("Sessão", "código da primeira etapa não abre a API", a.call("get", me, token).status_code == 401)
    tries = [a.call("post", f"{A}/auth/mfa/verify/", json={"preauth_token": token, "code": f"{i:06d}"}).status_code
              for i in range(25)]  # fmt: skip
    a.check("Sessão", "25 códigos errados de MFA", 200 not in tries, Counter(tries))
    right_code = totp(a.tokens["secretary0"]["secret"], 1)
    after = a.call("post", f"{A}/auth/mfa/verify/", json={"preauth_token": token, "code": right_code})
    a.check("Sessão", "depois disso, nem o código certo entra", after.status_code != 200, after.text[:200])


def accounts(a: Attack, password: str) -> None:
    login = f"{A}/auth/login/"
    bad = [
        a.call("post", login, json={"login": "resp6@perf.example.com", "password": f"errada-{i}"}) for i in range(12)
    ]
    right = a.call("post", login, json={"login": "resp6@perf.example.com", "password": password})
    a.check("Login", "bloqueio após tentativas erradas, inclusive com a senha certa", right.status_code != 200,
            f"{Counter(r.status_code for r in bad)}; senha certa: {right.status_code}")  # fmt: skip

    def timing(emails: list[str]) -> float:
        rows = []
        for email in emails:
            began = time.perf_counter()
            a.call("post", login, json={"login": email, "password": "errada"})
            rows.append(time.perf_counter() - began)
        return sorted(rows)[len(rows) // 2] * 1000

    # Contas diferentes, para não cair no bloqueio; intercaladas, para o ruído da máquina atingir as duas.
    known = unknown = 0.0
    for turn in range(3):
        known += timing([f"resp{n}@perf.example.com" for n in range(8, 38)]) / 3
        unknown += timing([f"ninguem{turn}{n}@perf.example.com" for n in range(8, 38)]) / 3
    a.note("Login", "tempo não revela se a conta existe", OK if abs(known - unknown) < 0.1 * known else FAIL,
           f"mediana de 90: existente {known:.1f} ms, inexistente {unknown:.1f} ms")  # fmt: skip
    forgot = [a.call("post", f"{A}/auth/password/forgot/", json={"login": e, "email": e}) for e in
              ("resp7@perf.example.com", "ninguem7@perf.example.com")]  # fmt: skip
    a.check("Login", "recuperação de senha responde igual", len({(r.status_code, r.text) for r in forgot}) == 1,
            [r.status_code for r in forgot])  # fmt: skip


# ----------------------------------------------------------------------------------------- privilégio


def privilege(a: Attack, ids: dict[str, str]) -> None:
    roles = {r["code"]: r["id"] for r in a.call("get", f"{A}/access/roles/", a.token("admin")).json()}
    codes = {}
    for who in ("secretary0", "finance0", "director0", "dpo0", "prof0", "resp0"):
        me = a.call("get", f"{A}/access/me/", a.token(who)).json()
        user = me["user_id"]
        body = {"role_id": roles["admin"], "role_code": "admin", "unit_id": None}
        codes[who] = a.call("post", f"{A}/access/users/{user}/roles/", a.token(who), json=body).status_code
        codes[f"{who} troca perfil"] = a.call(
            "put", f"{A}/access/roles/{roles['guardian']}/", a.token(who),
            json={"name": "x", "description": "", "permissions": ["access.role.manage"]},
        ).status_code  # fmt: skip
    a.check("Privilégio", "ninguém se torna Administrador", all(c in DENIED for c in codes.values()), codes)
    extra = {"full_name": "Teste Atribuição", "birth_date": "1990-01-01", "confirm_duplicate": True,
             "id": str(uuid.uuid4()), "user_id": ids["user_id"], "is_superuser": True,
             "anonymized_at": "2020-01-01"}  # fmt: skip
    made = a.call("post", f"{A}/people/", a.token("secretary0"), json=extra)
    a.check("Privilégio", "campos a mais no cadastro são ignorados",
            made.status_code == 201 and made.json()["id"] != extra["id"], made.status_code)  # fmt: skip


# --------------------------------------------------------------------------------- entrada maliciosa


PAYLOADS = ("' OR '1'='1", "1;SELECT pg_sleep(3)--", "\x00", "%00", "../../etc/passwd", "{{7*7}}", "a" * 5000, "ﬀ٪",
            "-1",
            "99999999999999999999", "[]", "null", "NaN", "2027-13-45", "0001-01-01", "9999-12-31")  # fmt: skip


def injection(a: Attack, ids: dict[str, str]) -> None:
    schema = yaml.safe_load((Path(__file__).parents[2] / "docs/api/openapi.yaml").read_text(encoding="utf-8"))
    token, jobs = a.token("admin"), []
    for path, item in schema["paths"].items():
        if "get" not in item or re.search("/platform/|address-lookup", path):
            continue
        for p in item["get"].get("parameters", []):
            if p["in"] == "query":
                jobs += [(path, p["name"], v) for v in PAYLOADS]

    def hit(job: tuple[str, str, str]) -> str | None:
        path, name, value = job
        began = time.perf_counter()
        r = a.call("get", fill(path, ids), token, params={name: value})
        took = time.perf_counter() - began
        slow = "pg_sleep" in value and took > 3
        if slow:  # fila do servidor ou consulta parada? Repete, e a injeção teria de atrasar de novo
            began = time.perf_counter()
            a.call("get", fill(path, ids), token, params={name: value})
            slow = time.perf_counter() - began > 3
        return f"{path.replace(A, '')}?{name}={value[:24]!r} {r.status_code}" if r.status_code >= 500 or slow else None

    with ThreadPoolExecutor(10) as pool:
        broken = [x for x in pool.map(hit, jobs) if x]
    a.check("Entrada", f"{len(jobs)} parâmetros de consulta maliciosos sem erro interno", not broken, broken)

    writes = [(m, p) for m, p in operations() if m in WRITE and not re.search("/platform/|logout|/webhooks/", p)]
    bodies: list[Any] = ["[]", "null", '"x"', "{", '{"a":' * 200 + "1" + "}" * 200, "\x00", '{"name": "\\u0000"}']

    def write(job: tuple[tuple[str, str], str]) -> str | None:
        (method, path), body = job
        # Id inexistente: a rota é exercitada sem alterar nada.
        fake = {k: str(uuid.uuid4()) if len(v) == 36 else v for k, v in ids.items()}
        r = a.call(method, fill(path, fake), token, data=body.encode(), headers={"Content-Type": "application/json"})
        return f"{method} {path.replace(A, '')} {body[:20]!r} {r.status_code}" if r.status_code >= 500 else None

    with ThreadPoolExecutor(10) as pool:
        broken = [x for x in pool.map(write, [(w, b) for w in writes for b in bodies]) if x]
    a.check("Entrada", f"{len(writes) * len(bodies)} corpos malformados sem erro interno", not broken, broken)

    people = f"{A}/people/"
    for name in ("Zero \x00 nulo", "Nome \u202e invertido", '=HYPERLINK("http://x")'):
        r = a.call("post", people, a.token("secretary0"),
                   json={"full_name": name, "birth_date": "1990-01-01", "confirm_duplicate": True})  # fmt: skip
        a.note("Entrada", f"nome {name!r}", FAIL if r.status_code >= 500 else OK, r.status_code)


def public_form(a: Attack) -> None:
    offer = a.call("get", f"{A}/enrollment/public/offer/")
    a.note("Formulário público", "oferta", OK if offer.status_code in (200, 404) else INFO, offer.text[:300])
    lookup = f"{A}/enrollment/public/pre-enrollments/lookup/"
    codes = Counter(a.call("post", lookup, json={"protocol": f"{n:012d}", "access_code": "A" * 8}).status_code
                    for n in range(50))  # fmt: skip
    a.check("Formulário público", "50 protocolos adivinhados não abrem ficha", 200 not in codes, codes)


# ------------------------------------------------------------------------------------------- dinheiro


def money(a: Attack, ids: dict[str, str]) -> None:
    from django_tenants.utils import schema_context

    from apps.finance.models import Installment, Payment

    finance, base = a.token("finance0"), f"{A}/finance/installments"
    with schema_context("t_perf"):
        items = [str(i) for i in Installment.objects.filter(status="open", charges__isnull=True)
                 .values_list("id", flat=True)[:4]]  # fmt: skip
    today = time.strftime("%Y-%m-%d")

    def pay(item: str, total: Any, **extra: Any) -> int:
        body = {"paid_on": today, "method": "cash", "expected_total": total, **extra}
        return a.call("post", f"{base}/{item}/payment/", finance, json=body).status_code

    due = a.call("get", f"{base}/{items[0]}/quote/?on={today}", finance).json()["total"]
    codes = {str(v): pay(items[0], v) for v in ("0.01", "-10.00", "0", "NaN", "1e2")}
    a.check("Dinheiro", "valor alterado na baixa é recusado", all(c in (400, 409, 422) for c in codes.values()), codes)
    a.check("Dinheiro", "data futura é recusada", pay(items[0], due, paid_on="2099-01-01") != 200)
    with schema_context("t_perf"):
        before = Payment.objects.filter(installment_id=items[0]).count()  # sobra de rodada anterior
    with ThreadPoolExecutor(12) as pool:
        codes_ = list(pool.map(lambda _: pay(items[0], due), range(12)))
    with schema_context("t_perf"):
        count = Payment.objects.filter(installment_id=items[0]).count() - before
    a.check("Dinheiro", "12 baixas simultâneas gravam uma", count == 1, f"{Counter(codes_)}, lançamentos {count}")

    def undo(_: int) -> int:
        return a.call("post", f"{base}/{items[0]}/reversal/", finance, json={"reason": "teste"}).status_code

    with ThreadPoolExecutor(12) as pool:
        codes_ = list(pool.map(undo, range(12)))
    with schema_context("t_perf"):
        total = sum(Payment.objects.filter(installment_id=items[0]).values_list("amount", flat=True))
        count = Payment.objects.filter(installment_id=items[0]).count() - before
    a.check("Dinheiro", "12 estornos simultâneos gravam um", count == 2 and total == 0, f"{Counter(codes_)}, {count}")

    hooks = {
        "segredo errado": a.call("post", f"{A}/webhooks/payments/fake/{'x' * 32}/", json={"id": "1"}).status_code,
        "provedor inexistente": a.call("post", f"{A}/webhooks/payments/nada/{'x' * 32}/", json={}).status_code,
        "assinatura": a.call("post", f"{A}/webhooks/fake/{'x' * 32}/", json={}).status_code,
    }
    a.check("Dinheiro", "aviso de pagamento falso é recusado", all(c in DENIED for c in hooks.values()), hooks)
    with schema_context("t_perf"):
        from apps.core.models import IntegrationConfig

        config = IntegrationConfig.objects.filter(kind="payment").first()
    if config:
        r = a.call("post", f"{A}/webhooks/payments/fake/{config.webhook_token}/", json={"id": ids["installment_id"]})
        a.check("Dinheiro", "segredo certo, sem assinatura", r.status_code in (200, 401), r.status_code)
        with schema_context("t_perf"):
            state = Installment.objects.get(id=ids["installment_id"]).status
        a.check("Dinheiro", "esse aviso não baixa a parcela", state == "open", state)


def exposure(a: Attack) -> None:
    paths = ("/admin/", "/.env", "/.git/config", "/static/../../.env", "/api/v1/schema/", "/debug/", "/metrics",
             "/api/v1/../healthz", "/healthz", "/readyz", "//evil.example.com")  # fmt: skip
    found = {p: a.call("get", p).status_code for p in paths}
    a.note("Exposição", "caminhos comuns", INFO, found)
    r = a.call("get", f"{A}/people/", a.token("secretary0"))
    a.check("Exposição", "resposta com dado pessoal não fica em cache",
            "no-store" in r.headers.get("Cache-Control", ""),
            dict(r.headers))  # fmt: skip
    r = a.call("get", "/healthz", host="evil.example.com")
    b = a.call("get", f"{A}/institution/branding/", host="evil.example.com")
    a.check(
        "Exposição",
        "endereço desconhecido não resolve escola",
        b.status_code in (400, 404),
        [r.status_code, b.status_code],
    )
    r = a.call("trace", f"{A}/people/")
    a.check("Exposição", "TRACE recusado", r.status_code in (401, 403, 404, 405), r.status_code)
    r = a.call("options", f"{A}/people/", headers={"Origin": "https://evil.example.com"})
    a.check("Exposição", "sem CORS aberto", "Access-Control-Allow-Origin" not in r.headers, r.status_code)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8020")
    parser.add_argument("--only", default="", help="só estas partes, separadas por vírgula (ex.: money,exposure)")
    parser.add_argument("--json", help="grava os resultados neste arquivo")
    options = parser.parse_args()
    django.setup()
    from django.conf import settings
    from django.contrib.auth.hashers import make_password
    from django_tenants.utils import schema_context

    from apps.identity.models import TenantMembership, TotpDevice, User
    from perf.seed import PASSWORD

    if urlparse(options.url).hostname not in ("127.0.0.1", "localhost") or not settings.DATABASES["default"][
        "NAME"
    ].endswith("_perf"):
        raise SystemExit("Só roda nesta máquina e em banco descartável (_perf).")
    User.objects.filter(email="admin@outra.example.com").update(password=make_password(PASSWORD), is_active=True)
    TenantMembership.objects.filter(user__email="admin@outra.example.com").update(status="active")
    TotpDevice.objects.all().delete()  # permite repetir o teste: a segunda etapa é ativada de novo a cada rodada
    with schema_context("t_perf"):
        ids, who = real_ids()
    a = Attack(options.url)
    for user in {*STAFF, "prof0", "resp0", *(e.split("@")[0] for e in who.values() if e)}:
        a.login(f"{user}@perf.example.com", PASSWORD)
    a.login("admin@outra.example.com", PASSWORD, host=OTHER)
    parts: dict[str, Any] = {
        "isolation": lambda: isolation(a, ids, who), "session": lambda: session(a, PASSWORD),
        "accounts": lambda: accounts(a, PASSWORD), "privilege": lambda: privilege(a, ids),
        "injection": lambda: injection(a, ids), "public_form": lambda: public_form(a), "money": lambda: money(a, ids),
        "exposure": lambda: exposure(a),
    }  # fmt: skip
    for name, part in parts.items():
        if not options.only or name in options.only.split(","):
            part()
    summary = Counter(r["situacao"] for r in a.results)
    sys.stdout.write(f"\n{dict(summary)}\n")
    if options.json:
        Path(options.json).write_text(json.dumps(a.results, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
