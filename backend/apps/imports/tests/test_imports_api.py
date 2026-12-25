"""Importação: HU-IMP-001 (staging, prévia, rejeições, confirmação, origem rastreada), RF-PLT-004."""

from __future__ import annotations

import io
import uuid
from datetime import timedelta
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django_tenants.utils import schema_context
from openpyxl import load_workbook

from apps.access.services import assign_role
from apps.imports.models import ExternalReference, ImportJob, ImportRow
from apps.imports.spreadsheet import COLUMN_NAMES, build_xlsx
from apps.institution import services as institution
from apps.people import services as people
from apps.people.models import GuardianshipLink, Person, Student
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres

BASE = "/api/v1/imports"
ACTOR = uuid.uuid4()
CPF_GUARDIAN = "52998224725"
CPF_EXISTING = "11144477735"


def _session(api: Any, tenant: Any, user: Any) -> str:
    host = tenant_host(tenant)
    token = getattr(user, "_access_token", None)
    if token is None:
        api.credentials()
        secret = enable_mfa(user)
        body = api.post(
            "/api/v1/auth/login/", {"login": user.email, "password": DEFAULT_PASSWORD}, format="json", HTTP_HOST=host
        ).json()
        if body["status"] == "mfa_required":
            body = api.post(
                "/api/v1/auth/mfa/verify/",
                {"preauth_token": body["preauth_token"], "code": next_totp(secret)},
                format="json",
                HTTP_HOST=host,
            ).json()
        assert body["status"] == "authenticated", body
        token = user._access_token = body["access"]
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return host


def _row(**values: str) -> dict[str, str]:
    base = {
        "aluno_id_legado": "A-1",
        "aluno_nome": "Lia Teste",
        "aluno_data_nascimento": "10/02/2015",
        "unidade_codigo": "SEDE",
        "responsavel1_id_legado": "R-1",
        "responsavel1_nome": "Rita Teste",
        "responsavel1_cpf": CPF_GUARDIAN,
        "responsavel1_parentesco": "mãe",
        "responsavel1_legal": "S",
        "responsavel1_financeiro": "S",
        "responsavel1_email": "rita@example.com",
        "responsavel1_telefone": "(11) 98765-4321",
    }
    base.update(values)
    return base


def _csv(rows: list[dict[str, str]]) -> bytes:
    lines = [";".join(COLUMN_NAMES)]
    lines += [";".join(r.get(c, "") for c in COLUMN_NAMES) for r in rows]
    return ("\n".join(lines) + "\n").encode("utf-8")


def _upload(api: Any, host: str, data: bytes, name: str = "alunos.csv", source: str = "Legado X") -> Any:
    return api.post(
        f"{BASE}/jobs/",
        {"file": SimpleUploadedFile(name, data), "source_system": source},
        format="multipart",
        HTTP_HOST=host,
    )


@pytest.fixture
def world(tenants: list[Any], make_member: Any) -> dict[str, Any]:
    from apps.platform.services.catalog import set_tenant_module

    tenant = tenants[0]
    set_tenant_module(tenant, "imports", enabled=True, reason="teste")
    secretary = make_member(tenant, roles=())
    teacher = make_member(tenant, roles=("teacher",))
    with schema_context(tenant.schema_name):
        assign_role(user_id=secretary.id, role_code="secretary", unit_id=None, actor_id=None)
        unit = institution.create_unit(
            institution.UnitInput(code="SEDE", name="Sede", kind="school", offers_basic=True), actor_id=ACTOR
        )
        people.create_person(people.PersonInput(full_name="Pessoa Existente", cpf=CPF_EXISTING))
    return {"tenant": tenant, "secretary": secretary, "teacher": teacher, "unit_id": unit.id}


def test_staging_preview_and_report_without_writing(api: Any, world: dict[str, Any]) -> None:
    host = _session(api, world["tenant"], world["secretary"])
    rows = [
        _row(),
        _row(aluno_id_legado="A-2", aluno_nome="Leo Teste", aluno_cpf="12345678900"),  # CPF inválido
        _row(aluno_id_legado="A-3", aluno_nome="Ivo Teste", responsavel1_legal="N"),  # menor sem resp. legal
        _row(aluno_id_legado="A-4", unidade_codigo="NAOEXISTE"),
        _row(aluno_id_legado="A-1", aluno_nome="Repetido"),  # repetido na planilha
        _row(  # irmã com o mesmo responsável e um segundo responsável já cadastrado (CPF)
            aluno_id_legado="A-5",
            aluno_nome="Bia Teste",
            responsavel2_nome="Pessoa Existente",
            responsavel2_cpf=CPF_EXISTING,
            responsavel2_parentesco="Pai",
            responsavel2_legal="s",
        ),
        _row(
            aluno_id_legado="A-6", aluno_nome="Ana Adulta", aluno_data_nascimento="1990-01-01", responsavel1_nome=""
        ),  # responsável sem nome
        {
            "aluno_id_legado": "A-7",
            "aluno_nome": "Eva Adulta",
            "aluno_data_nascimento": "01/01/1990",
            "unidade_codigo": "sede",
            "aluno_sexo": "F",
        },
    ]
    with schema_context(world["tenant"].schema_name):
        before = Person.objects.count()
    response = _upload(api, host, _csv(rows))
    assert response.status_code == 201, response.json()
    job = response.json()
    assert (job["status"], job["total_rows"]) == ("validated", 8)
    assert (job["valid_rows"], job["warning_rows"], job["invalid_rows"]) == (2, 1, 5)

    report = api.get(f"{BASE}/jobs/{job['id']}/rows/?status=invalid", HTTP_HOST=host).json()
    messages = {r["row_number"]: [i["message"] for i in r["issues"]] for r in report["results"]}
    assert report["count"] == 5
    assert messages[3] == ["CPF inválido (dígito verificador)."]
    assert messages[4] == ["Aluno menor sem responsável legal."]
    assert messages[5] == ["Unidade não encontrada ou inativa."]
    assert messages[6] == ["Aluno repetido na planilha."]
    assert "Informe o nome do responsável 1." in messages[8]
    warning = api.get(f"{BASE}/jobs/{job['id']}/rows/?status=warning", HTTP_HOST=host).json()["results"][0]
    assert warning["row_number"] == 7
    assert warning["issues"][0]["field"] == "responsavel2_cpf"
    assert warning["preview"] == {
        "student_name": "Bia Teste",
        "birth_date": "2015-02-10",
        "unit_code": "SEDE",
        "guardians": ["Rita Teste", "Pessoa Existente"],
        "description": "",
        "due_date": None,
        "amount": None,
    }
    with schema_context(world["tenant"].schema_name):
        assert Person.objects.count() == before  # nada gravado antes da confirmação


def test_confirm_imports_ready_rows_and_tracks_origin(api: Any, world: dict[str, Any]) -> None:
    host = _session(api, world["tenant"], world["secretary"])
    rows = [
        _row(),
        _row(
            aluno_id_legado="A-2",
            aluno_nome="Bia Teste",
            aluno_sexo="F",
            responsavel2_nome="Pessoa Existente",
            responsavel2_cpf=CPF_EXISTING,
            responsavel2_parentesco="pai",
            responsavel2_legal="S",
        ),
        _row(aluno_id_legado="A-3", aluno_cpf="12345678900"),
    ]
    job = _upload(api, host, _csv(rows)).json()
    confirmed = api.post(f"{BASE}/jobs/{job['id']}/confirm/", HTTP_HOST=host)
    assert confirmed.status_code == 202
    done = api.get(f"{BASE}/jobs/{job['id']}/", HTTP_HOST=host).json()
    assert (done["status"], done["imported_rows"], done["failed_rows"]) == ("completed", 2, 0)

    with schema_context(world["tenant"].schema_name):
        refs = ExternalReference.objects.filter(source_system="Legado X")
        assert sorted(refs.values_list("entity_type", "external_id")) == [
            ("person", "R-1"),
            ("student", "A-1"),
            ("student", "A-2"),
        ]
        rita = Person.objects.get(cpf=CPF_GUARDIAN)
        assert sorted(rita.contacts.values_list("kind", "value")) == [
            ("email", "rita@example.com"),
            ("mobile", "11987654321"),
        ]
        links = GuardianshipLink.objects.filter(guardian=rita)
        assert links.count() == 2  # o mesmo responsável para os dois irmãos
        assert all(link.is_legal_guardian and link.is_financial for link in links)
        existing = Person.objects.get(cpf=CPF_EXISTING)
        assert GuardianshipLink.objects.filter(guardian=existing, relationship="father").count() == 1
        bia = Student.objects.get(person__full_name="Bia Teste")
        assert (bia.person.sex, bia.status, bia.unit_id) == ("female", "prospect", world["unit_id"])
        assert ImportRow.objects.filter(job_id=job["id"], status="imported").count() == 2

    again = _upload(api, host, _csv(rows[:1])).json()
    assert again["invalid_rows"] == 1  # reimportação idempotente
    issue = api.get(f"{BASE}/jobs/{again['id']}/rows/", HTTP_HOST=host).json()["results"][0]["issues"][0]
    assert issue["message"] == "Aluno já importado deste sistema de origem."
    blocked = api.post(f"{BASE}/jobs/{again['id']}/confirm/", HTTP_HOST=host)
    assert (blocked.status_code, blocked.json()["code"]) == (422, "import_nothing_to_import")
    twice = api.post(f"{BASE}/jobs/{job['id']}/confirm/", HTTP_HOST=host)
    assert (twice.status_code, twice.json()["code"]) == (409, "import_job_not_pending")


def test_row_failure_does_not_stop_the_batch(api: Any, world: dict[str, Any]) -> None:
    host = _session(api, world["tenant"], world["secretary"])
    rows = [_row(aluno_cpf="39053344705"), _row(aluno_id_legado="A-2", aluno_nome="Bia Teste")]
    job = _upload(api, host, _csv(rows)).json()
    with schema_context(world["tenant"].schema_name):  # outro cadastro usa o CPF depois da validação
        person = people.create_person(people.PersonInput(full_name="Concorrente", cpf="39053344705"))
        people.create_student(person.id, people.StudentInput(unit_id=world["unit_id"]))
    api.post(f"{BASE}/jobs/{job['id']}/confirm/", HTTP_HOST=host)
    done = api.get(f"{BASE}/jobs/{job['id']}/", HTTP_HOST=host).json()
    assert (done["status"], done["imported_rows"], done["failed_rows"]) == ("completed", 1, 1)
    failed = api.get(f"{BASE}/jobs/{job['id']}/rows/?status=failed", HTTP_HOST=host).json()["results"][0]
    assert failed["row_number"] == 2
    assert "CPF" in failed["issues"][-1]["message"]


def test_rejections_export_template_and_cancel(api: Any, world: dict[str, Any]) -> None:
    host = _session(api, world["tenant"], world["secretary"])
    xlsx = api.get(f"{BASE}/template/", HTTP_HOST=host)
    assert xlsx.status_code == 200
    book = load_workbook(io.BytesIO(xlsx.content))
    assert [c.value for c in book["dados"][1]] == list(COLUMN_NAMES)
    assert book.sheetnames == ["dados", "instrucoes"]
    csv_template = api.get(f"{BASE}/template/?file_format=csv", HTTP_HOST=host)
    assert csv_template.content.decode("utf-8-sig").splitlines()[0] == ";".join(COLUMN_NAMES)

    header = list(COLUMN_NAMES)
    bad = _row(aluno_nome='=HYPERLINK("http://x")', aluno_cpf="12345678900")
    data = build_xlsx(header, [[bad.get(c, "") for c in header]])
    job = _upload(api, host, data, name="alunos.xlsx").json()
    assert job["invalid_rows"] == 1
    export = api.get(f"{BASE}/jobs/{job['id']}/rejections/", HTTP_HOST=host)
    sheet = load_workbook(io.BytesIO(export.content))["dados"]
    values = [c.value for c in sheet[2]]
    assert values[0] == "2"
    assert "CPF inválido" in values[1]
    assert values[2 + header.index("aluno_nome")].startswith("'=")  # fórmula neutralizada
    assert export["Content-Disposition"].endswith("rejeitadas_alunos.xlsx")
    as_csv = api.get(f"{BASE}/jobs/{job['id']}/rejections/?file_format=csv", HTTP_HOST=host)
    assert as_csv.content.decode("utf-8-sig").startswith("linha;problemas;")

    cancelled = api.post(f"{BASE}/jobs/{job['id']}/cancel/", HTTP_HOST=host).json()
    assert cancelled["status"] == "cancelled" and cancelled["purged_at"]
    with schema_context(world["tenant"].schema_name):
        assert ImportRow.objects.filter(job_id=job["id"], raw={}).count() == 1
    again = api.post(f"{BASE}/jobs/{job['id']}/cancel/", HTTP_HOST=host)
    assert again.status_code == 409
    listing = api.get(f"{BASE}/jobs/", HTTP_HOST=host).json()
    assert [j["id"] for j in listing] == [job["id"]]


def test_file_errors(api: Any, world: dict[str, Any], settings: Any) -> None:
    host = _session(api, world["tenant"], world["secretary"])
    wrong = _upload(api, host, b"x", name="alunos.pdf")
    assert (wrong.status_code, wrong.json()["code"]) == (422, "import_file_type")
    fake = _upload(api, host, b"not a zip", name="alunos.xlsx")
    assert fake.json()["code"] == "import_unreadable"
    missing = _upload(api, host, b"aluno_nome;unidade_codigo\nX;SEDE\n")
    assert missing.json()["code"] == "import_missing_columns"
    empty = _upload(api, host, _csv([]))
    assert empty.json()["code"] == "import_empty"
    no_source = _upload(api, host, _csv([_row()]), source=" ")
    assert no_source.status_code == 400
    settings.IMPORTS_MAX_ROWS = 1
    many = _upload(api, host, _csv([_row(), _row(aluno_id_legado="A-2")]))
    assert many.json()["code"] == "import_too_many_rows"
    settings.IMPORTS_MAX_BYTES = 10
    big = _upload(api, host, _csv([_row()]))
    assert big.json()["code"] == "import_file_too_large"
    assert api.get(f"{BASE}/jobs/{uuid.uuid4()}/", HTTP_HOST=host).status_code == 404


def test_permission_and_module(api: Any, world: dict[str, Any]) -> None:
    from apps.platform.services.catalog import set_tenant_module

    host = _session(api, world["tenant"], world["teacher"])
    assert api.get(f"{BASE}/jobs/", HTTP_HOST=host).status_code == 403
    set_tenant_module(world["tenant"], "imports", enabled=False, reason="teste")
    host = _session(api, world["tenant"], world["secretary"])
    blocked = api.get(f"{BASE}/jobs/", HTTP_HOST=host)
    assert (blocked.status_code, blocked.json()["code"]) == (403, "module_not_enabled")


def test_purge_expired(world: dict[str, Any], settings: Any) -> None:
    from apps.imports.tasks import purge_expired_all_tenants

    settings.IMPORTS_RETENTION_DAYS = 90
    with schema_context(world["tenant"].schema_name):
        old = timezone.now() - timedelta(days=91)
        pending = ImportJob.objects.create(source_system="X", file_name="a.csv", file_sha256="0" * 64)
        done = ImportJob.objects.create(
            source_system="X", file_name="b.csv", file_sha256="0" * 64, status=ImportJob.Status.COMPLETED
        )
        recent = ImportJob.objects.create(source_system="X", file_name="c.csv", file_sha256="0" * 64)
        for job in (pending, done, recent):
            ImportRow.objects.create(job=job, row_number=2, raw={"aluno_nome": "X"}, status="valid")
        ImportJob.objects.filter(id__in=[pending.id, done.id]).update(created_at=old)
    assert purge_expired_all_tenants() == 2
    with schema_context(world["tenant"].schema_name):
        pending.refresh_from_db()
        assert pending.status == "cancelled" and pending.purged_at
        assert ImportRow.objects.get(job=done).raw == {}
        assert ImportRow.objects.get(job=recent).raw == {"aluno_nome": "X"}
