"""Matrículas em vigor importadas e conferência da migração: RF-IMP-006, RF-IMP-007, ADR-0050."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.core.models import OutboxEvent
from apps.curriculum.models import ClassGroup
from apps.enrollment import re_enrollments
from apps.enrollment.models import Enrollment, SectionEnrollment
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.finance import installments
from apps.finance.interfaces import OpenBalance, import_balance
from apps.imports.models import ImportJob, ImportRow
from apps.imports.reconciliation import job_ref
from apps.institution.models import AcademicPeriod
from apps.people.models import Student
from apps.platform.services.catalog import set_tenant_module

BASE = "/api/v1/imports"
SOURCE = "Legado X"
KIND = "current_enrollments"


@pytest.fixture
def school(api: Any, world: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    tenant = world["tenant"]
    for module in ("imports", "finance"):
        set_tenant_module(tenant, module, enabled=True, reason="teste")
    with schema_context(tenant.schema_name):
        world["ra"] = Student.objects.get(id=world["child"]).registration_number
        world["orphan_ra"] = Student.objects.get(id=world["orphan"]).registration_number
        world["adult_ra"] = Student.objects.get(id=world["adult"]).registration_number
        world["period_name"] = AcademicPeriod.objects.get(id=world["period"]).name
    world["host"] = _session(api, tenant, _member(tenant, make_member, "admin"))
    return world


def _upload(api: Any, w: dict[str, Any], rows: list[tuple[str, str, str]], host: str | None = None) -> Any:
    text = "\n".join(["aluno_ra;periodo;turma", *(";".join(r) for r in rows)])
    body = {"file": SimpleUploadedFile("turmas.csv", text.encode()), "source_system": SOURCE, "kind": KIND}
    return api.post(f"{BASE}/jobs/", body, format="multipart", HTTP_HOST=host or w["host"])


def _confirm(api: Any, w: dict[str, Any], job: dict[str, Any], capture: Any) -> None:
    with capture(execute=True):
        response = api.post(f"{BASE}/jobs/{job['id']}/confirm/", HTTP_HOST=w["host"])
    assert response.status_code == 202, response.json()


def _problems(api: Any, w: dict[str, Any], job: dict[str, Any]) -> dict[int, list[str]]:
    rows = api.get(f"{BASE}/jobs/{job['id']}/rows/", HTTP_HOST=w["host"]).json()["results"]
    return {r["row_number"]: [i["field"] for i in r["issues"]] for r in rows}


def test_matricula_importada_entra_ativa_sem_parcelas_e_chega_a_rematricula(
    api: Any, school: dict[str, Any], django_capture_on_commit_callbacks: Any
) -> None:
    w = school
    job = _upload(api, w, [(w["ra"], w["period_name"].upper(), " 1º  a ")]).json()
    assert (job["valid_rows"], job["invalid_rows"]) == (1, 0), _problems(api, w, job)
    preview = api.get(f"{BASE}/jobs/{job['id']}/rows/", HTTP_HOST=w["host"]).json()["results"][0]["preview"]
    assert (preview["description"], preview["guardians"]) == ("1º A", ["Rita Souza"])
    _confirm(api, w, job, django_capture_on_commit_callbacks)

    with schema_context(w["tenant"].schema_name):
        enrollment = Enrollment.objects.get(student_id=w["child"])
        assert (enrollment.status, enrollment.imported) == ("active", True)
        assert SOURCE in enrollment.notes
        assert enrollment.confirmed_by is not None
        assert Student.objects.get(id=w["child"]).status == "active"
        starts = SectionEnrollment.objects.filter(enrollment=enrollment).values_list("start_date", flat=True)
        assert set(starts) <= {timezone.localdate()}
        # A dívida vem pelos saldos: nem o evento nem a geração manual criam parcelas.
        assert not OutboxEvent.objects.filter(event_type="EnrollmentConfirmed").exists()
        assert installments.generate(enrollment.id) is None

        # O motivo de existir: o aluno aparece na campanha de rematrícula do ano seguinte.
        origin = AcademicPeriod.objects.get(id=w["period"])
        target = AcademicPeriod.objects.create(
            unit_id=w["unit"], education_level="basic", kind="annual", name="Seguinte", year=origin.year + 1,
            start_date=date(origin.year + 1, 1, 1), end_date=date(origin.year + 1, 12, 31),
        )  # fmt: skip
        today = timezone.localdate()
        campaign = re_enrollments.create_campaign(
            re_enrollments.CampaignInput(w["unit"], origin.id, target.id, today, today + timedelta(days=5))
        )
        assert [c.origin.student_id for c in re_enrollments.candidates(campaign)] == [w["child"]]

    # Reenviar o mesmo arquivo não duplica.
    again = _upload(api, w, [(w["ra"], w["period_name"], "1º A")]).json()
    assert _problems(api, w, again) == {2: ["periodo"]}
    pending = api.get("/api/v1/finance/pending/", HTTP_HOST=w["host"])
    assert pending.status_code == 200
    assert pending.json()["total"] == 0


def test_rejeita_turma_lotada_periodo_e_cadastro_incompleto(api: Any, school: dict[str, Any]) -> None:
    w, period = school, school["period_name"]
    job = _upload(
        api, w,
        [
            (w["ra"], period, "1º A"), (w["adult_ra"], period, "1º A"), (w["orphan_ra"], period, "1º A"),
            (w["ra"], "Outro ano", "1º A"), (w["ra"], period, "9º Z"), ("", period, "1º A"), (w["ra"], "", ""),
        ],
    ).json()  # fmt: skip
    problems = _problems(api, w, job)
    assert problems[2] == []
    assert problems[3] == ["turma"]  # a única vaga já foi usada pela linha anterior
    assert "" in problems[4]
    assert (problems[5], problems[6], problems[7]) == (["periodo"], ["turma"], ["aluno_id_legado"])
    assert problems[8] == ["periodo", "turma"]


def test_so_o_administrador_importa_matriculas(api: Any, school: dict[str, Any], make_member: Any) -> None:
    """A matrícula importada dispensa documentos e contrato: a Secretaria não pode usar este atalho."""
    host = _session(api, school["tenant"], _member(school["tenant"], make_member, "secretary"))
    assert _upload(api, school, [(school["ra"], school["period_name"], "1º A")], host).status_code == 403
    assert api.get(f"{BASE}/jobs/?kind={KIND}", HTTP_HOST=host).status_code == 403


def _report(w: dict[str, Any], *args: str) -> str:
    out = StringIO()
    call_command("migration_report", "--schema", w["tenant"].schema_name, "--source", SOURCE, *args, stdout=out)
    return out.getvalue()


def test_conferencia_so_fecha_com_totais_iguais_e_rejeicoes_explicadas(
    api: Any, school: dict[str, Any], django_capture_on_commit_callbacks: Any
) -> None:
    w = school
    with pytest.raises(CommandError, match="não fecha"):
        _report(w)  # nenhum lote
    first = _upload(api, w, [(w["ra"], w["period_name"], "9º Z"), (w["adult_ra"], w["period_name"], "9º Z")]).json()
    api.post(f"{BASE}/jobs/{first['id']}/cancel/", HTTP_HOST=w["host"])
    second = _upload(api, w, [(w["ra"], w["period_name"], "1º A"), (w["adult_ra"], w["period_name"], "1º A")]).json()
    with pytest.raises(CommandError):
        _report(w)  # lote sem confirmação
    _confirm(api, w, second, django_capture_on_commit_callbacks)

    with pytest.raises(CommandError, match="não fecha"):
        _report(w, "--enrollments", "2")  # a linha 3 foi rejeitada e ninguém explicou
    with schema_context(w["tenant"].schema_name):
        ref = f"{job_ref(ImportJob.objects.get(id=second['id']).id)}:3"
    text = _report(w, "--enrollments", "2", "--explain", f"{ref}=Vai para outra escola")
    assert "A migração fecha" in text
    assert "Vai para outra escola" in text
    assert "Caio" not in text
    with pytest.raises(CommandError):
        _report(w, "--enrollments", "3", "--explain", f"{ref}=ok")
    with pytest.raises(CommandError, match="LOTE:LINHA"):
        _report(w, "--explain", "sem motivo")

    # Depois de aumentar a turma e reenviar, a rejeição antiga deixa de contar.
    with schema_context(w["tenant"].schema_name):
        ClassGroup.objects.filter(id=w["group"]).update(capacity=5)
    third = _upload(api, w, [(w["adult_ra"], w["period_name"], "1º A")]).json()
    _confirm(api, w, third, django_capture_on_commit_callbacks)
    assert "A migração fecha" in _report(w, "--enrollments", "2")


def test_conferencia_soma_os_saldos_e_percebe_registro_perdido(school: dict[str, Any]) -> None:
    w = school
    today = timezone.localdate()
    with schema_context(w["tenant"].schema_name):
        job = ImportJob.objects.create(
            kind="open_balances", source_system=SOURCE, file_name="s.csv", file_sha256="0", status="completed"
        )
        for number, amount in ((2, "100.10"), (3, "50.00")):
            item = import_balance(
                OpenBalance(w["child"], w["mother"], w["unit"], "Mensalidade", today, Decimal(amount))
            )
            ImportRow.objects.create(
                job=job, row_number=number, status="imported", raw={"titulo_id_legado": str(number)},
                result={"installment_id": str(item)},
            )  # fmt: skip
        ImportRow.objects.create(
            job=job, row_number=4, status="invalid", raw={"titulo_id_legado": "4", "valor_em_aberto": "9,90"},
            issues=[{"field": "descricao", "severity": "error", "message": "Informe a descrição."}],
        )  # fmt: skip
        ref = f"{job_ref(job.id)}:4"
    explain = ("--explain", f"{ref}=perdoada")
    assert "150.10" in _report(w, "--balances", "3", "--amount", "160.00", *explain)
    with pytest.raises(CommandError):
        _report(w, "--balances", "3", "--amount", "160.01", *explain)
    with pytest.raises(CommandError, match="ponto"):
        _report(w, "--amount", "160,00")
    with schema_context(w["tenant"].schema_name):
        row = ImportRow.objects.get(job=job, row_number=2)
        row.result = {"installment_id": "01a2b5de-0000-7000-8000-000000000000"}
        row.save()
    with pytest.raises(CommandError):
        _report(w, *explain)
