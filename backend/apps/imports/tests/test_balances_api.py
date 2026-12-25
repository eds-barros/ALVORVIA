"""Importação de saldos em aberto: RF-IMP-003, ADR-0043."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.communication.models import EmailDelivery
from apps.core.ports import financial_standing
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.finance import charges
from apps.finance.adapters import registry
from apps.finance.models import EnrollmentAccount, Installment
from apps.imports.balances import parse_money
from apps.imports.models import ExternalReference, ImportJob
from apps.imports.spreadsheet import BALANCE_COLUMNS
from apps.people.models import Person, Student
from apps.platform.services.catalog import set_tenant_module

BASE = "/api/v1/imports"
FINANCE = "/api/v1/finance"
CPF = "52998224725"
HEADER = [c.name for c in BALANCE_COLUMNS]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("850", "850"), ("850,5", "850.5"), ("1.234,56", "1234.56"), ("R$ 1.234", "1234"), ("1234.56", "1234.56"),
        ("1.2345", None), ("-10", None), ("abc", None), ("1,234.56", None), ("10,555", None),
    ],
)  # fmt: skip
def test_ler_dinheiro(text: str, expected: str | None) -> None:
    assert parse_money(text) == (Decimal(expected) if expected else None)


@pytest.fixture
def legacy(api: Any, world: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    tenant = world["tenant"]
    for module in ("imports", "finance"):
        set_tenant_module(tenant, module, enabled=True, reason="teste")
    guardian = make_member(tenant, roles=("guardian",))
    with schema_context(tenant.schema_name):
        Person.objects.filter(id=world["mother"]).update(cpf=CPF, user_id=guardian.id)
        world["ra"] = Student.objects.get(id=world["child"]).registration_number
    world["guardian"] = guardian
    world["host"] = _session(api, tenant, _member(tenant, make_member, "finance"))
    return world


def _line(w: dict[str, Any], **values: str) -> dict[str, str]:
    late = timezone.localdate() - timedelta(days=60)
    return {
        "titulo_id_legado": "T-1", "aluno_ra": w["ra"], "descricao": "Mensalidade 05/2026",
        "vencimento": f"{late:%d/%m/%Y}", "valor_em_aberto": "1.850,00", **values,
    }  # fmt: skip


def _upload(api: Any, w: dict[str, Any], rows: list[dict[str, str]], kind: str = "open_balances") -> Any:
    text = "\n".join([";".join(HEADER), *(";".join(r.get(c, "") for c in HEADER) for r in rows)])
    body = {"file": SimpleUploadedFile("saldos.csv", text.encode()), "source_system": "Legado X", "kind": kind}
    return api.post(f"{BASE}/jobs/", body, format="multipart", HTTP_HOST=w["host"])


def _get(api: Any, w: dict[str, Any], path: str) -> Any:
    return api.get(path, HTTP_HOST=w["host"])


def _run(api: Any, w: dict[str, Any], rows: list[dict[str, str]], capture: Any) -> dict[str, Any]:
    job = _upload(api, w, rows).json()
    with capture(execute=True):
        confirmed = api.post(f"{BASE}/jobs/{job['id']}/confirm/", HTTP_HOST=w["host"])
    assert confirmed.status_code == 202, confirmed.json()
    return dict(_get(api, w, f"{BASE}/jobs/{job['id']}/").json())


@pytest.mark.postgres
def test_importa_o_saldo_e_ele_vira_parcela(
    api: Any, legacy: dict[str, Any], django_capture_on_commit_callbacks: Any
) -> None:
    ahead = timezone.localdate() + timedelta(days=20)
    rows = [_line(legacy), _line(legacy, titulo_id_legado="T-2", vencimento=str(ahead), valor_em_aberto="100")]
    done = _run(api, legacy, rows, django_capture_on_commit_callbacks)
    assert (done["kind"], done["status"], done["imported_rows"]) == ("open_balances", "completed", 2)
    page = _get(api, legacy, f"{FINANCE}/installments/").json()
    first = page["results"][0]
    assert (first["description"], first["net_amount"], first["is_overdue"]) == ("Mensalidade 05/2026", "1850.00", True)
    assert (first["enrollment_id"], first["installments_count"], first["plan_name"]) == (None, 0, "")
    assert (first["due_today"], first["payer_name"]) == ("1850.00", "Rita Souza")  # sem novos encargos
    with schema_context(legacy["tenant"].schema_name):
        account = EnrollmentAccount.objects.get()
        assert (account.total_amount, account.unit_id) == (Decimal("1950.00"), legacy["unit"])
        assert ExternalReference.objects.filter(entity_type="receivable").count() == 2
        port = financial_standing()
        assert port is not None and port.overdue_students({legacy["child"]}) == {legacy["child"]}

    # Reenviar o mesmo arquivo não duplica a dívida.
    again = _upload(api, legacy, rows).json()
    assert (again["invalid_rows"], again["valid_rows"]) == (2, 0)

    # Baixa, aviso, estorno e portal funcionam como nas parcelas do plano.
    pay = {"paid_on": str(timezone.localdate()), "method": "pix", "expected_total": "1850.00"}
    path = f"{FINANCE}/installments/{first['id']}"
    assert api.post(f"{path}/payment/", pay, format="json", HTTP_HOST=legacy["host"]).status_code == 200
    with schema_context(legacy["tenant"].schema_name):
        assert "pagamento de um saldo anterior de Lia Souza" in EmailDelivery.objects.get().body
    undone = api.post(f"{path}/reversal/", {"reason": "Erro"}, format="json", HTTP_HOST=legacy["host"])
    assert undone.json()["status"] == "open"
    host = _session(api, legacy["tenant"], legacy["guardian"])
    shown = api.get(f"{FINANCE}/portal/students/{legacy['child']}/installments/", HTTP_HOST=host).json()
    assert [(x["description"], x["period_name"]) for x in shown] == [("Mensalidade 05/2026", "")] * 2


@pytest.mark.postgres
def test_cobranca_do_saldo_nao_cita_a_descricao(
    api: Any, legacy: dict[str, Any], django_capture_on_commit_callbacks: Any
) -> None:
    ahead = timezone.localdate() + timedelta(days=5)
    _run(api, legacy, [_line(legacy, vencimento=str(ahead))], django_capture_on_commit_callbacks)
    fake = registry.fake_gateway()
    fake.reset()
    with schema_context(legacy["tenant"].schema_name):
        registry.save_gateway(actor_id=legacy["guardian"].id, provider="fake", is_sandbox=True, api_key="")
        with django_capture_on_commit_callbacks(execute=True):
            assert charges.issue_upcoming() == 1
        issued = Installment.objects.get().charges.get()
    assert fake.requests[issued.external_id].description == "Saldo anterior"
    fake.reset()


@pytest.mark.postgres
def test_linhas_rejeitadas(api: Any, legacy: dict[str, Any]) -> None:
    cases: list[tuple[dict[str, str], str]] = [
        ({"titulo_id_legado": ""}, "titulo_id_legado"),
        ({"titulo_id_legado": "x" * 81}, "titulo_id_legado"),
        ({"aluno_ra": ""}, "aluno_id_legado"),
        ({"aluno_ra": "nada"}, "aluno_ra"),
        ({"aluno_cpf": CPF}, "aluno_cpf"),  # CPF de quem não é aluno
        ({"aluno_cpf": "123"}, "aluno_cpf"),
        ({"aluno_id_legado": "A-9"}, "aluno_id_legado"),
        ({"responsavel_cpf": "11144477735"}, "responsavel_cpf"),
        ({"responsavel_cpf": "123"}, "responsavel_cpf"),
        ({"responsavel_id_legado": "R-9"}, "responsavel_id_legado"),
        ({"responsavel_id_legado": "R-9", "responsavel_cpf": CPF}, "responsavel_id_legado"),
        ({"descricao": ""}, "descricao"),
        ({"descricao": "x" * 121}, "descricao"),
        ({"vencimento": ""}, "vencimento"),
        ({"vencimento": "31/02/2026"}, "vencimento"),
        ({"vencimento": "01/01/1999"}, "vencimento"),
        ({"valor_em_aberto": ""}, "valor_em_aberto"),
        ({"valor_em_aberto": "0"}, "valor_em_aberto"),
        ({"valor_em_aberto": "dez"}, "valor_em_aberto"),
        ({"valor_em_aberto": "99999999999999"}, "valor_em_aberto"),
    ]
    rows = [_line(legacy, **{"titulo_id_legado": f"T-{i}", **case}) for i, (case, _) in enumerate(cases, 10)]
    rows.append(_line(legacy, titulo_id_legado="T-12"))  # repetido
    rows.append(_line(legacy, titulo_id_legado="T-90", vencimento="10/01/2015", responsavel_cpf=CPF))
    job = _upload(api, legacy, rows).json()
    assert (job["invalid_rows"], job["warning_rows"], job["valid_rows"]) == (len(cases) + 1, 1, 0)
    page = _get(api, legacy, f"{BASE}/jobs/{job['id']}/rows/").json()["results"]
    for row, (_, field) in zip(page, cases, strict=False):
        assert field in {i["field"] for i in row["issues"]}, row
    good = page[-1]["preview"]
    assert (good["student_name"], good["guardians"], good["amount"]) == ("Lia Souza", ["Rita Souza"], "1850.00")
    report = _get(api, legacy, f"{BASE}/jobs/{job['id']}/rejections/?file_format=csv").content.decode("utf-8-sig")
    assert "titulo_id_legado" in report.splitlines()[0]
    model = _get(api, legacy, f"{BASE}/template/?file_format=csv&kind=open_balances").content.decode("utf-8-sig")
    assert model.splitlines()[0] == ";".join(HEADER)


@pytest.mark.postgres
def test_identificadores_da_origem_e_aluno_sem_responsavel(api: Any, legacy: dict[str, Any]) -> None:
    with schema_context(legacy["tenant"].schema_name):
        for kind, entity, external in (("student", legacy["child"], "A-1"), ("person", legacy["mother"], "R-1")):
            ExternalReference.objects.create(
                source_system="Legado X", entity_type=kind, entity_id=entity, external_id=external
            )
        orphan = Student.objects.get(id=legacy["orphan"]).registration_number
    rows = [
        _line(legacy, aluno_ra="", aluno_id_legado="A-1", responsavel_id_legado="R-1"),
        _line(legacy, titulo_id_legado="T-2", aluno_ra=orphan),
        _line(legacy, titulo_id_legado="T-3", aluno_ra=orphan, aluno_id_legado="A-1"),
    ]
    job = _upload(api, legacy, rows).json()
    assert (job["valid_rows"], job["invalid_rows"]) == (1, 2)


@pytest.mark.postgres
def test_quem_pode_importar_saldos(api: Any, legacy: dict[str, Any], make_member: Any) -> None:
    tenant = legacy["tenant"]
    job = _upload(api, legacy, [_line(legacy)]).json()
    assert _upload(api, legacy, [_line(legacy)], kind="students_guardians").status_code == 403
    assert _get(api, legacy, f"{BASE}/jobs/").status_code == 403
    assert [j["id"] for j in _get(api, legacy, f"{BASE}/jobs/?kind=open_balances").json()] == [job["id"]]
    assert _get(api, legacy, f"{BASE}/jobs/?kind=outro").status_code == 422

    # O Financeiro de outra unidade não vê o lote nem acha o aluno.
    legacy["host"] = _session(api, tenant, _member(tenant, make_member, "finance", legacy["other"]))
    assert _get(api, legacy, f"{BASE}/jobs/?kind=open_balances").json() == []
    assert _get(api, legacy, f"{BASE}/jobs/{job['id']}/").status_code == 404
    assert _upload(api, legacy, [_line(legacy)]).json()["invalid_rows"] == 1

    legacy["host"] = _session(api, tenant, _member(tenant, make_member, "secretary"))
    assert _get(api, legacy, f"{BASE}/jobs/").json() == []
    for path in ("", "rows/", "rejections/"):
        assert _get(api, legacy, f"{BASE}/jobs/{job['id']}/{path}").status_code == 403
    assert api.post(f"{BASE}/jobs/{job['id']}/confirm/", HTTP_HOST=legacy["host"]).status_code == 403
    assert api.post(f"{BASE}/jobs/{job['id']}/cancel/", HTTP_HOST=legacy["host"]).status_code == 403

    set_tenant_module(tenant, "finance", enabled=False, reason="teste")
    legacy["host"] = _session(api, tenant, _member(tenant, make_member, "admin"))
    off = _get(api, legacy, f"{BASE}/jobs/?kind=open_balances")
    assert off.json()["code"] == "module_not_enabled"
    with schema_context(tenant.schema_name):
        assert ImportJob.objects.filter(kind="open_balances").count() == 2
