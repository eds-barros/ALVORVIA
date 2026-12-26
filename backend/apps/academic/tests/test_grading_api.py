"""Avaliação, notas e fechamento: HU-ACA-002, HU-ACA-003, RF-ACA-002 (RN-ACA-003, 005, 006, 007)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import pytest
from django_tenants.utils import schema_context

from apps.academic.models import DiaryClosure, StageResult
from apps.academic.tests import test_diary_api as diary_tests
from apps.academic.tests.test_diary_api import TODAY, _entry, _lesson, _take, school, teacher  # noqa: F401
from apps.audit.models import AuditEntry
from apps.communication.models import EmailDelivery
from apps.core.models import OutboxEvent
from apps.core.tasks import run_event_handler
from apps.curriculum.models import CurriculumComponent, CurriculumLevel
from apps.enrollment.models import SectionEnrollment
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.institution.models import GradingPeriod
from apps.people.models import Person

pytestmark = pytest.mark.postgres

SCHEME: dict[str, Any] = {
    "name": "Fundamental", "kind": "numeric", "max_value": "10", "decimal_places": 1, "rounding": "half_up",
    "passing_grade": "6", "final_passing_grade": "6", "stage_formula": "weighted", "final_formula": "weighted",
    "recovery_policy": "replace_if_higher", "weights": [{"sequence": 1, "weight": "2"}],
}  # fmt: skip


def _as(api: Any, w: dict[str, Any], user: Any) -> dict[str, Any]:
    host = _session(api, w["tenant"], user)
    return {**w, "host": host, "credentials": dict(api._credentials)}


def _call(api: Any, w: dict[str, Any], method: str, path: str, body: Any = None) -> Any:
    """O cliente guarda uma sessão só: cada chamada usa a do ator."""
    api._credentials = w["credentials"]
    return diary_tests._call(api, w, method, path, body)


@pytest.fixture
def director(api: Any, teacher: dict[str, Any], make_member: Any) -> Any:  # noqa: F811
    """Usuário da Direção; as etapas do período ficam em ``teacher['stages']``."""
    tenant = teacher["tenant"]
    teacher["credentials"] = dict(api._credentials)
    with schema_context(tenant.schema_name):
        level = CurriculumLevel.objects.get(components__sections__id=teacher["math"])
        teacher["level"], teacher["curriculum"] = str(level.id), str(level.curriculum_id)
        teacher["stages"] = [str(x) for x in GradingPeriod.objects.order_by("sequence").values_list("id", flat=True)]
        teacher["members"] = {
            m.enrollment.student_id: str(m.id)
            for m in SectionEnrollment.objects.filter(section_id=teacher["math"]).select_related("enrollment")
        }
    return _member(tenant, make_member, "director")


def _create_scheme(api: Any, w: dict[str, Any], **extra: Any) -> Any:
    body = {**SCHEME, "assignments": [{"curriculum_id": w["curriculum"], "level_id": None}], **extra}
    return _call(api, w, "post", "/grading-schemes/", body)


def _assess(api: Any, w: dict[str, Any], name: str, **extra: Any) -> Any:
    body = {"stage_id": w["stages"][1], "name": name, **extra}
    return _call(api, w, "post", f"/sections/{w['math']}/assessments/", body)


def _grades(api: Any, w: dict[str, Any], *scores: tuple[str, str, str | None], **extra: Any) -> Any:
    rows = [{"assessment_id": a, "section_enrollment_id": m, "value": v} for a, m, v in scores]
    body = {"stage_id": w["stages"][1], "scores": rows, **extra}
    return _call(api, w, "put", f"/sections/{w['math']}/grades/", body)


def _action(api: Any, w: dict[str, Any], what: str, reason: str = "", stage: int = 1) -> Any:
    body = {"stage_id": w["stages"][stage], "reason": reason}
    return _call(api, w, "post", f"/sections/{w['math']}/{what}/", body)


def _corrige_e_avisa(api: Any, teacher: dict[str, Any], make_member: Any, recovery: str, lia: str) -> None:  # noqa: F811
    # Reaberto, o professor corrige mesmo depois do prazo; o novo fechamento avisa só quem mudou.
    with schema_context(teacher["tenant"].schema_name):
        GradingPeriod.objects.filter(id=teacher["stages"][1]).update(
            end_date=TODAY - timedelta(days=1), entry_deadline=TODAY - timedelta(days=1)
        )
        mother = _member(teacher["tenant"], make_member, "guardian")
        Person.objects.filter(id=teacher["mother"]).update(user_id=mother.id)
    assert _grades(api, teacher, (recovery, lia, "8")).status_code == 200
    assert _action(api, teacher, "closing").json()["status"] == "closed"
    with schema_context(teacher["tenant"].schema_name):
        event = OutboxEvent.objects.get(event_type="StageGradesChanged")
        assert event.payload["student_id"] == str(teacher["child"])
        run_event_handler.run(str(event.id), "apps.communication.handlers.stage_grades_changed")
        mail = EmailDelivery.objects.get(category="grades")
        assert mail.user_id == mother.id and "Matemática (2ª etapa)" in mail.body
        entry = AuditEntry.objects.filter(entity_type="academic.DiaryClosure").order_by("-occurred_at").first()
        assert entry.changes[lia] == ["7.00", "8.00"] and entry.reason == "Nota trocada"


def _regras_travadas(api: Any, boss: dict[str, Any]) -> None:
    # Sistema usado em diário fechado não muda de regra.
    scheme = _call(api, boss, "get", "/grading-schemes/").json()[0]
    assert scheme["is_used"]
    path = f"/grading-schemes/{scheme['id']}/"
    assert _call(api, boss, "put", path, {**scheme, "passing_grade": "7"}).json()["code"] == "grading_scheme_in_use"
    assert _call(api, boss, "put", path, {**scheme, "name": "Fundamental I"}).status_code == 200
    assert _call(api, boss, "delete", path).status_code == 409


def test_lancar_fechar_reabrir_e_avisar(
    api: Any, teacher: dict[str, Any], director: Any, make_member: Any  # noqa: F811
) -> None:  # fmt: skip
    boss = _as(api, teacher, director)
    lia, caio = (teacher["members"][teacher[k]] for k in ("child", "adult"))

    empty = _call(api, teacher, "get", f"/sections/{teacher['math']}/grades/").json()
    assert empty["stage"]["name"] == "2ª etapa"  # a 1ª já passou do prazo
    assert "Nenhum sistema de avaliação" in empty["pending"][0]
    assert _assess(api, teacher, "Prova").json()["code"] == "grading_scheme_not_numeric"
    assert _create_scheme(api, boss).status_code == 201

    _assess(api, teacher, "Prova", weight="3", max_score="5")
    body = _assess(api, teacher, "Trabalho").json()
    assert _assess(api, teacher, "prova").json()["code"] == "assessment_duplicate"
    exam, work = (a["id"] for a in body["assessments"])
    assert _grades(api, teacher, (exam, lia, "5.5")).status_code == 422
    assert _grades(api, teacher, (exam, str(uuid.uuid4()), "1")).json()["code"] == "roster_changed"
    sheet = _grades(api, teacher, (exam, lia, "2"), (work, lia, "8")).json()
    row = next(r for r in sheet["rows"] if r["section_enrollment_id"] == lia)
    assert (row["average"], row["is_below"]) == ("5.00", True)  # (4×3 + 8×1) / 4

    detail = _lesson(api, teacher).json()
    blocked = _action(api, teacher, "closing")
    assert blocked.status_code == 409
    assert blocked.json()["errors"]["pending"] == ["1 aula(s) sem chamada.", "2 nota(s) por lançar."]
    _take(api, teacher, detail, _entry(detail, "Lia Souza", "absent"))
    recovery = _assess(api, teacher, "", kind="recovery").json()["assessments"][-1]["id"]
    assert _assess(api, teacher, "", kind="recovery").status_code == 409
    exempt = {"assessment_id": work, "section_enrollment_id": caio, "is_exempt": True}
    _call(api, teacher, "put", f"/sections/{teacher['math']}/grades/", {"stage_id": teacher["stages"][1],
          "scores": [exempt]})  # fmt: skip
    sheet = _grades(api, teacher, (exam, caio, "4.5"), (recovery, lia, "7")).json()
    assert {r["section_enrollment_id"]: r["final_average"] for r in sheet["rows"]} == {lia: "7.00", caio: "9.00"}
    assert sheet["pending"] == []
    assert {r["section_enrollment_id"]: r["absent_hours"] for r in sheet["rows"]} == {lia: "1.00", caio: "0.00"}

    closed = _action(api, teacher, "closing").json()
    assert (closed["status"], closed["can_edit"], closed["can_reopen"]) == ("closed", False, False)
    with schema_context(teacher["tenant"].schema_name):
        result = StageResult.objects.get(section_enrollment_id=lia)
        assert (str(result.average), str(result.final_average), str(result.absent_hours)) == ("5.00", "7.00", "1.00")
        assert not OutboxEvent.objects.filter(event_type="StageGradesChanged").exists()

    # Fechado bloqueia notas, avaliações, aulas e chamada, inclusive para a Direção.
    for who in (teacher, boss):
        assert _grades(api, who, (work, lia, "9"), reason="x").json()["code"] == "diary_closed"
        api._credentials = who["credentials"]
        assert _lesson(api, who, reason="x").json()["code"] == "diary_closed"
    assert _action(api, teacher, "reopening", "quero mudar").status_code == 403
    assert _action(api, boss, "reopening").json()["code"] == "reason_required"
    assert _action(api, boss, "reopening", "Nota trocada").json()["status"] == "reopened"

    _corrige_e_avisa(api, teacher, make_member, recovery, lia)
    _regras_travadas(api, boss)


def test_prazo_vencido_e_acompanhamento(
    api: Any, teacher: dict[str, Any], director: Any, make_member: Any  # noqa: F811
) -> None:  # fmt: skip
    boss = _as(api, teacher, director)
    _create_scheme(api, boss)
    late = _call(
        api, teacher, "post", f"/sections/{teacher['math']}/assessments/",
        {"stage_id": teacher["stages"][0], "name": "Prova"},
    )  # fmt: skip
    assert late.json()["code"] == "entry_deadline_passed"
    assert _call(api, teacher, "get", "/closings/").status_code == 403
    assert _call(api, boss, "get", "/overview/").json()["closings_overdue"] == 2
    body = _call(api, boss, "get", "/closings/").json()
    assert (body["count"], body["closed_total"], body["sections_total"]) == (2, 0, 2)
    rows = body["results"]
    assert {(r["section"]["subject_name"], r["stage"]["sequence"], r["is_overdue"]) for r in rows} == {
        ("Matemática", 1, True), ("Português", 1, True),
    }  # fmt: skip
    rows = _call(api, boss, "get", f"/closings/?sequence=2&unit_id={teacher['unit']}").json()["results"]
    assert {(r["status"], r["is_overdue"]) for r in rows} == {("open", False)}
    # Turma em que o professor não está alocado.
    assert _call(api, teacher, "get", f"/sections/{teacher['port']}/grades/").status_code == 403
    # A Secretaria consulta, mas não lança.
    clerk = _as(api, teacher, _member(teacher["tenant"], make_member, "secretary"))
    sheet = _call(api, clerk, "get", f"/sections/{teacher['math']}/grades/?stage_id={teacher['stages'][1]}").json()
    assert (sheet["can_edit"], sheet["can_reopen"]) == (False, False)
    assert _assess(api, clerk, "Prova").status_code == 403
    assert _call(api, clerk, "get", "/grading-schemes/").status_code == 403


def test_parecer_e_conceito(api: Any, teacher: dict[str, Any], director: Any, make_member: Any) -> None:  # noqa: F811
    boss = _as(api, teacher, director)
    lia, caio = (teacher["members"][teacher[k]] for k in ("child", "adult"))
    path = f"/sections/{teacher['math']}/grades/"

    def put(*records: dict[str, str]) -> Any:
        return _call(api, teacher, "put", path, {"stage_id": teacher["stages"][1], "records": list(records)})

    with schema_context(teacher["tenant"].schema_name):
        CurriculumComponent.objects.update(assessment_type="descriptive")
    assert _create_scheme(api, boss, name="Infantil", kind="descriptive").status_code == 201
    sheet = put({"section_enrollment_id": lia, "report": "Participa das rodas de leitura."}).json()
    assert sheet["pending"] == ["1 parecer(es) por lançar."]
    clerk = _as(api, teacher, _member(teacher["tenant"], make_member, "secretary"))
    seen = _call(api, clerk, "get", f"{path}?stage_id={teacher['stages'][1]}").json()["rows"]
    assert {(r["has_report"], r["report"]) for r in seen} == {(True, ""), (False, "")}
    with schema_context(teacher["tenant"].schema_name):
        audit = AuditEntry.objects.filter(entity_type="academic.StageResult").latest("occurred_at")
        assert "leitura" not in str(audit.changes)
        CurriculumComponent.objects.update(assessment_type="concept")

    bad = _create_scheme(api, boss, name="Anos iniciais", kind="concept", concepts=[{"code": "A"}])
    assert bad.status_code == 422
    concepts = [{"code": "A", "is_passing": True}, {"code": "C", "is_passing": False}]
    assert _create_scheme(api, boss, name="Anos iniciais", kind="concept", concepts=concepts).status_code == 201
    assert put({"section_enrollment_id": lia, "concept": "Z"}).status_code == 422
    sheet = put(
        {"section_enrollment_id": lia, "concept": "C"}, {"section_enrollment_id": caio, "concept": "A"}
    ).json()  # fmt: skip
    assert {r["section_enrollment_id"]: r["is_below"] for r in sheet["rows"]} == {lia: True, caio: False}
    assert _action(api, teacher, "closing").json()["status"] == "closed"


def test_sistema_por_serie_conflito_e_simulador(api: Any, teacher: dict[str, Any], director: Any) -> None:  # noqa: F811
    boss = _as(api, teacher, director)
    options = _call(api, boss, "get", "/grading-schemes/options/").json()
    assert options[0]["id"] == teacher["curriculum"]
    _create_scheme(api, boss)
    assert _create_scheme(api, boss, name="Outro").json()["code"] == "grading_assignment_conflict"
    level = [{"curriculum_id": teacher["curriculum"], "level_id": teacher["level"]}]
    made = _create_scheme(api, boss, name="Do 1º ano", assignments=level, stage_formula="sum", max_value="100",
                          passing_grade="60", final_passing_grade="60")  # fmt: skip
    assert made.status_code == 201, made.json()
    sheet = _assess(api, teacher, "Prova", max_score="40").json()
    assert sheet["scheme"]["name"] == "Do 1º ano"  # a série prevalece sobre a matriz
    assert "somam 40 pontos; precisam somar 100" in sheet["pending"][0]
    assert _create_scheme(api, boss, name="X", passing_grade="11").status_code == 422
    assert _create_scheme(
        api, boss, name="Y", assignments=[{"curriculum_id": str(uuid.uuid4())}]
    ).status_code == 422  # fmt: skip

    stages = [{"average": a} for a in ("6", "7", "8", "9")]
    weights = [{"sequence": i, "weight": w} for i, w in enumerate((2, 2, 3, 3), start=1)]
    result = _call(
        api, boss, "post", "/grading-schemes/simulate/", {"scheme": {**SCHEME, "weights": weights}, "stages": stages}
    ).json()
    assert (result["year_average"], result["is_passing"]) == ("7.70", True)
    with schema_context(teacher["tenant"].schema_name):
        assert not DiaryClosure.objects.filter(status="closed").exists()
    assert _call(api, boss, "delete", f"/grading-schemes/{made.json()['id']}/").status_code == 204
