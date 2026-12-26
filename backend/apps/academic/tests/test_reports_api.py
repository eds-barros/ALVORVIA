"""Exportação de frequência e de atas de notas (RF-BI-002; RN-LGPD-006)."""

from __future__ import annotations

from typing import Any

import pytest
from django_tenants.utils import schema_context

from apps.academic.models import StageResult
from apps.academic.tests.test_diary_api import school, teacher  # noqa: F401
from apps.academic.tests.test_grading_api import _as, _call, director  # noqa: F401
from apps.academic.tests.test_results_api import _path, closed  # noqa: F401
from apps.audit.models import AuditEntry
from apps.enrollment.models import Enrollment
from apps.enrollment.tests.test_enrollment_api import _member, world  # noqa: F401
from apps.enrollment.tests.test_reports_api import sheet

pytestmark = pytest.mark.postgres


def _report(api: Any, w: dict[str, Any], name: str, **params: str) -> Any:
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return _call(api, w, "get", f"/reports/classes/{w['group']}/{name}/?{query}")


def test_frequencia_por_turma(api: Any, closed: dict[str, Any]) -> None:  # noqa: F811
    boss = closed["boss"]
    with schema_context(closed["tenant"].schema_name):
        Enrollment.objects.filter(id=closed["child_enrollment"]).update(status="transferred")
    header, caio, lia = sheet(_report(api, boss, "frequency"))
    assert header[1:] == [
        "Aluno", "Matrícula", "Aulas dadas", "Faltas", "Justificadas", "Frequência", "Limite de faltas", "Situação",
    ]  # fmt: skip
    # Duas disciplinas de 80 h e mínimo de 75%: até 40 h de falta.
    assert caio[1:] == ["Caio Adulto", "Ativa", 10, 3, 0, 70, 40, "Dentro do limite"]
    # Quem saiu continua na lista, com a situação da matrícula.
    assert lia[1:7] == ["Lia Souza", "Transferida", 10, 0, 0, 100]
    assert _report(api, boss, "frequency", file_format="pdf").content.startswith(b"%PDF")


def test_ata_da_etapa_e_do_resultado_final(api: Any, closed: dict[str, Any]) -> None:  # noqa: F811
    boss = closed["boss"]
    header, caio, lia = sheet(_report(api, boss, "grades", stage_id=closed["stages"][0]))
    assert header == ["RA", "Aluno", "Matemática", "Português", "Faltas"]
    assert (caio[1:], lia[1:]) == (["Caio Adulto", 9, 9, 3], ["Lia Souza", 4, 8, 0])

    early = _report(api, boss, "grades")
    assert (early.status_code, early.json()["code"]) == (409, "report_empty")
    assert _call(api, boss, "post", _path(closed, "compute/")).status_code == 200
    header, caio, lia = sheet(_report(api, boss, "grades"))
    assert header == ["RA", "Aluno", "Matemática", "Português", "Frequência", "Resultado"]
    assert caio[1:] == ["Caio Adulto", 9, 9, 70, "Reprovado por frequência"]
    assert lia[1:] == ["Lia Souza", 4.5, 7.5, 100, "Em recuperação final"]
    assert _report(api, boss, "grades", file_format="pdf").content.startswith(b"%PDF")

    missing = _report(api, boss, "grades", stage_id=str(closed["group"]))
    assert missing.json()["code"] == "stage_not_found"
    with schema_context(closed["tenant"].schema_name):
        titles = [e.changes["report"] for e in AuditEntry.objects.filter(action="export").order_by("occurred_at")]
        assert titles == ["Ata de notas", "Ata de resultados finais", "Ata de resultados finais"]
        StageResult.objects.filter(grading_period_id=closed["stages"][0]).update(closed_at=None)
    unclosed = _report(api, boss, "grades", stage_id=closed["stages"][0])
    assert (unclosed.status_code, unclosed.json()["code"]) == (409, "report_empty")


def test_parecer_nao_e_exportado(api: Any, closed: dict[str, Any]) -> None:  # noqa: F811
    with schema_context(closed["tenant"].schema_name):
        StageResult.objects.filter(grading_period_id=closed["stages"][0]).update(
            final_average=None, closed_report="Texto com dado de saúde"
        )
    rows = sheet(_report(api, closed["boss"], "grades", stage_id=closed["stages"][0]))
    assert rows[1][2:4] == ["Parecer", "Parecer"]


def test_opcoes_escopo_e_permissao(api: Any, closed: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    tenant = closed["tenant"]
    (period,) = _call(api, closed["boss"], "get", "/reports/options/").json()
    # A recuperação final não é etapa de nota.
    assert [s["name"] for s in period["stages"]] == ["1ª etapa", "2ª etapa"]
    assert period["class_groups"] == [{"id": str(closed["group"]), "name": "1º A"}]

    away = _as(api, closed, _member(tenant, make_member, "director", closed["other"]))
    assert _call(api, away, "get", "/reports/options/").json() == []
    assert _report(api, away, "frequency").json()["code"] == "class_group_out_of_scope"
    counselor = _as(api, closed, _member(tenant, make_member, "counselor"))
    assert _report(api, counselor, "frequency").status_code == 403
    assert _report(api, closed, "grades").status_code == 403  # professor
