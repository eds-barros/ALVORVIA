"""Exportação da lista de alunos (RF-BI-002; RN-LGPD-006)."""

from __future__ import annotations

import io
from datetime import date
from typing import Any

import pytest
from django_tenants.utils import schema_context
from openpyxl import load_workbook

from apps.audit.models import AuditEntry
from apps.curriculum.models import ClassGroup
from apps.enrollment.models import Enrollment
from apps.enrollment.tests.test_enrollment_api import YEAR, _enroll, _member, _post, _session, world  # noqa: F401

pytestmark = pytest.mark.postgres
BASE = "/api/v1/enrollment/reports"


def sheet(response: Any) -> list[list[Any]]:
    """Linhas da aba de dados, com o cabeçalho."""
    assert response.status_code == 200, response.content[:300]
    book = load_workbook(io.BytesIO(response.content))
    return [[c.value for c in row] for row in book["dados"].iter_rows()]


@pytest.fixture
def enrolled(api: Any, world: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    """Lia com matrícula ativa e Caio pendente."""
    host = _session(api, world["tenant"], _member(world["tenant"], make_member, "secretary"))
    with schema_context(world["tenant"].schema_name):
        ClassGroup.objects.filter(id=world["group"]).update(capacity=5)
    created = _enroll(api, host, world, "child", "mother").json()
    assert _post(api, host, f"/enrollments/{created['id']}/confirm/").status_code == 200
    assert _enroll(api, host, world, "adult", "adult_person").status_code == 201
    world["host"] = host
    return world


def _get(api: Any, w: dict[str, Any], **params: Any) -> Any:
    return api.get(f"{BASE}/students/", {"academic_period_id": str(w["period"]), **params}, HTTP_HOST=w["host"])


def test_lista_de_alunos_e_auditoria(api: Any, enrolled: dict[str, Any]) -> None:
    response = _get(api, enrolled)
    header, lia = sheet(response)
    assert header == ["Turma", "RA", "Aluno", "Nascimento", "Série", "Turno", "Matrícula em", "Situação"]
    assert (lia[0], lia[2], lia[3].date(), lia[4], lia[7]) == (
        "1º A", "Lia Souza", date(YEAR - 7, 3, 1), "1º ano", "Ativa",
    )  # fmt: skip
    assert response["Cache-Control"] == "no-store"
    assert "lista-de-alunos-" in response["Content-Disposition"]

    everyone = sheet(_get(api, enrolled, status="all", class_group_id=str(enrolled["group"])))
    assert [(r[2], r[7]) for r in everyone[1:]] == [("Caio Adulto", "Pendente"), ("Lia Souza", "Ativa")]
    pdf = _get(api, enrolled, file_format="pdf")
    assert (pdf["Content-Type"], pdf.content[:4]) == ("application/pdf", b"%PDF")

    with schema_context(enrolled["tenant"].schema_name):
        entries = list(AuditEntry.objects.filter(action="export").order_by("occurred_at"))
        assert len(entries) == 3
        assert (entries[0].entity_type, entries[0].unit_id) == ("enrollment.Enrollment", enrolled["unit"])
        assert entries[0].changes == {
            "report": "Lista de alunos", "format": "xlsx", "rows": 1,
            "filters": {"academic_period_id": str(enrolled["period"]), "status": "active"},
        }  # fmt: skip
        Enrollment.objects.all().delete()
    empty = _get(api, enrolled)
    assert (empty.status_code, empty.json()["code"]) == (409, "report_empty")


def test_parametros_invalidos(api: Any, enrolled: dict[str, Any]) -> None:
    assert "academic_period_id" in _get(api, enrolled, academic_period_id="").json()["errors"]
    assert "status" in _get(api, enrolled, status="x").json()["errors"]
    assert "file_format" in _get(api, enrolled, file_format="csv").json()["errors"]


def test_opcoes_escopo_e_permissao(api: Any, enrolled: dict[str, Any], make_member: Any) -> None:
    tenant = enrolled["tenant"]
    (period,) = api.get(f"{BASE}/options/", HTTP_HOST=enrolled["host"]).json()
    assert (period["unit_name"], [g["name"] for g in period["class_groups"]]) == ("Sede", ["1º A"])

    # Secretaria só de outra unidade: não vê o período nem exporta.
    enrolled["host"] = _session(api, tenant, _member(tenant, make_member, "secretary", enrolled["other"]))
    assert api.get(f"{BASE}/options/", HTTP_HOST=enrolled["host"]).json() == []
    assert _get(api, enrolled).json()["code"] == "period_not_found"

    # Orientação consulta matrículas, mas não exporta.
    enrolled["host"] = _session(api, tenant, _member(tenant, make_member, "counselor"))
    assert _get(api, enrolled).status_code == 403
    assert api.get(f"{BASE}/options/", HTTP_HOST=enrolled["host"]).status_code == 403
