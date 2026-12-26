"""Resultado final, conselho, boletim e histórico: HU-ACA-004, HU-ACA-005, RF-ACA-006 a RF-ACA-010."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.academic.models import (
    Attendance,
    ClassCouncil,
    DiaryClosure,
    EnrollmentResult,
    FinalResult,
    GradingScheme,
    Lesson,
    StageResult,
)
from apps.academic.results import AcademicOutcome
from apps.academic.tests.test_diary_api import TODAY, school, teacher  # noqa: F401
from apps.academic.tests.test_grading_api import _action, _as, _call, _create_scheme, director  # noqa: F401
from apps.audit.models import AuditEntry
from apps.communication.models import EmailDelivery
from apps.core.models import OutboxEvent
from apps.core.tasks import run_event_handler
from apps.curriculum.models import CurriculumComponent, Program, Section
from apps.documents.models import Document
from apps.enrollment.models import SectionEnrollment
from apps.enrollment.tests.test_enrollment_api import _member, world  # noqa: F401
from apps.institution.models import AcademicPeriod, GradingPeriod, ParameterValue
from apps.people.models import Person

pytestmark = pytest.mark.postgres

FINAL = {"final_recovery_policy": "replace_if_higher", "final_recovery_passing_grade": "5"}


def _year(w: dict[str, Any], grades: dict[tuple[str, str], list[str]], absences: dict[str, int]) -> None:
    """Fecha as duas etapas de todas as disciplinas com as notas dadas: (aluno, disciplina) → por etapa.

    ``absences``: faltas de cada aluno em 10 aulas de Matemática.
    """
    period = GradingPeriod.objects.get(id=w["stages"][0]).academic_period_id
    yesterday = TODAY - timedelta(days=1)
    GradingPeriod.objects.filter(id=w["stages"][1]).update(end_date=yesterday, entry_deadline=yesterday)
    GradingPeriod.objects.create(
        academic_period_id=period, sequence=3, name="Recuperação final", start_date=TODAY,
        end_date=TODAY + timedelta(days=10), entry_deadline=TODAY + timedelta(days=10), is_final_assessment=True,
    )  # fmt: skip
    scheme = GradingScheme.objects.first()
    members = {
        (m.enrollment.student_id, m.section_id): m for m in SectionEnrollment.objects.select_related("enrollment")
    }
    now = timezone.now()
    for section in ("math", "port"):
        for i, stage in enumerate(w["stages"]):
            DiaryClosure.objects.create(
                section_id=w[section], grading_period_id=stage, unit_id=w["unit"], academic_period_id=period,
                status="closed", closed_at=now, scheme=scheme,
            )  # fmt: skip
            for student in ("child", "adult"):
                if (student, section) not in grades or i >= len(grades[student, section]):
                    continue
                StageResult.objects.create(
                    section_enrollment_id=members[w[student], w[section]].id, grading_period_id=stage, closed_at=now,
                    average=grades[student, section][i], final_average=grades[student, section][i],
                    given_hours=5, absent_hours=absences.get(student, 0) if i == 0 and section == "math" else 0,
                )  # fmt: skip
    for n in range(10):
        lesson = Lesson.objects.create(
            section_id=w["math"], unit_id=w["unit"], academic_period_id=period, date=TODAY - timedelta(days=40 + n),
            class_hours=1, attendance_taken_at=now,
        )  # fmt: skip
        for student in ("child", "adult"):
            absent = n < absences.get(student, 0)
            Attendance.objects.create(
                lesson=lesson, section_enrollment_id=members[w[student], w["math"]].id,
                status="absent" if absent else "present", absent_hours=int(absent),
            )  # fmt: skip


@pytest.fixture
def closed(api: Any, teacher: dict[str, Any], director: Any) -> dict[str, Any]:  # noqa: F811
    """Ano fechado: Lia fica em recuperação final em Matemática; Caio tem média 9 e 70% de frequência."""
    boss = _as(api, teacher, director)
    assert _create_scheme(api, boss, weights=[], **FINAL).status_code == 201
    with schema_context(teacher["tenant"].schema_name):
        _year(
            teacher,
            {
                ("child", "math"): ["4", "5"], ("child", "port"): ["8", "7"],
                ("adult", "math"): ["9", "9"], ("adult", "port"): ["9", "9"],
            },
            {"adult": 3},
        )  # fmt: skip
    teacher["boss"] = boss
    return teacher


def _path(w: dict[str, Any], suffix: str = "") -> str:
    return f"/results/{w['group']}/{suffix}"


def _status(body: dict[str, Any]) -> dict[str, str]:
    return {x["student_name"]: x["status"] for x in body["students"]}


def _exam(api: Any, w: dict[str, Any], value: str | None, **extra: Any) -> Any:
    path = f"/sections/{w['math']}/final-recovery/"
    rows = _call(api, w, "get", path).json()["rows"]
    return _call(api, w, "put", path, {"scores": [{"id": r["id"], "value": value} for r in rows], **extra})


def _council(w: dict[str, Any], *decisions: tuple[str, str, str], held_on: date = TODAY) -> dict[str, Any]:
    return {
        "held_on": str(held_on), "participants": "Direção e professores do 1º A", "notes": "Reunião ordinária.",
        "decisions": [
            {"enrollment_id": w[f"{student}_enrollment"], "choice": choice, "reason": reason}
            for student, choice, reason in decisions
        ],
    }  # fmt: skip


def test_apurar_recuperar_deliberar_e_publicar(api: Any, closed: dict[str, Any], make_member: Any) -> None:
    clerk = _as(api, closed, _member(closed["tenant"], make_member, "secretary"))
    body = _call(api, clerk, "get", _path(closed)).json()
    assert (body["status"], body["pending"], body["can_council"]) == ("open", [], False)
    assert _call(api, clerk, "get", "/overview/").json()["results_to_compute"] == 1
    assert _call(api, clerk, "post", _path(closed, "publish/")).json()["code"] == "result_not_computed"

    # HU-ACA-004: 70% de frequência reprova mesmo com média 9,0.
    body = _call(api, clerk, "post", _path(closed, "compute/")).json()
    assert _status(body) == {"Caio Adulto": "failed_attendance", "Lia Souza": "in_recovery"}
    overview = _call(api, clerk, "get", "/overview/").json()
    assert (overview["results_to_compute"], overview["results_to_publish"]) == (0, 1)
    closings = _call(api, clerk, "get", "/closings/?only_open=true").json()
    assert (closings["count"], closings["closed_total"], closings["sections_total"]) == (0, 2, 2)
    lia = next(x for x in body["students"] if x["student_name"] == "Lia Souza")
    assert [(x["subject_name"], x["year_average"], x["status"]) for x in lia["subjects"]] == [
        ("Matemática", "4.50", "in_recovery"), ("Português", "7.50", "approved"),
    ]  # fmt: skip
    assert _call(api, clerk, "post", _path(closed, "publish/")).json()["code"] == "results_undefined"

    # O professor lança a recuperação final só de quem ficou abaixo da média.
    sheet = _call(api, closed, "get", f"/sections/{closed['math']}/final-recovery/").json()
    assert [r["student_name"] for r in sheet["rows"]] == ["Lia Souza"]
    assert (sheet["can_edit"], sheet["max_value"], sheet["passing_grade"]) == (True, "10.00", "5.00")
    assert _exam(api, closed, "11").status_code == 422
    assert _exam(api, clerk, "9").status_code == 403
    row = _exam(api, closed, "4.8").json()["rows"][0]
    assert (row["final_average"], row["status"]) == ("4.80", "failed_grade")
    assert _call(api, clerk, "post", _path(closed, "compute/")).json()["students"][1]["status"] == "failed_grade"

    # Conselho: frequência fica de fora por padrão; aprovar exige motivo.
    boss = closed["boss"]
    path = _path(closed, "council/")
    assert _call(api, clerk, "put", path, _council(closed)).status_code == 403
    refused = _call(api, boss, "put", path, _council(closed, ("adult", "approve", "x")))
    assert refused.json()["code"] == "not_deliberable"
    assert _call(api, boss, "put", path, _council(closed, ("child", "approve", ""))).json()["code"] == "reason_required"
    future = _council(closed, held_on=TODAY + timedelta(days=1))
    assert _call(api, boss, "put", path, future).status_code == 422
    done = _call(api, boss, "put", path, _council(closed, ("child", "approve", "Evolução no 2º semestre")))
    assert done.status_code == 200, done.json()
    assert _status(done.json())["Lia Souza"] == "approved_by_council"
    assert done.json()["council"]["has_document"]
    assert _call(api, boss, "get", _path(closed, "council/document/")).json()["filename"].startswith("ata-conselho")
    view = _call(api, clerk, "get", _path(closed)).json()
    assert (view["council"], view["has_council"]) == (None, True)
    _call(api, boss, "put", path, _council(closed, ("child", "approve", "Evolução no 2º semestre")))
    with schema_context(closed["tenant"].schema_name):
        council = ClassCouncil.objects.get()
        assert Document.objects.get(id=council.document_id).versions.count() == 2
        assert "Evolução" not in str(list(AuditEntry.objects.values_list("changes", flat=True)))

    with schema_context(closed["tenant"].schema_name):
        mother = _member(closed["tenant"], make_member, "guardian")
        Person.objects.filter(id=closed["mother"]).update(user_id=mother.id)
    published = _call(api, clerk, "post", _path(closed, "publish/")).json()
    assert (published["status"], _status(published)["Lia Souza"]) == ("published", "approved_by_council")
    _publicado_trava_e_avisa(api, closed, clerk)


def _publicado_trava_e_avisa(api: Any, w: dict[str, Any], clerk: dict[str, Any]) -> None:
    boss = w["boss"]
    assert _call(api, clerk, "post", _path(w, "compute/")).json()["code"] == "result_published"
    assert _exam(api, w, "9").json()["code"] == "result_published"
    assert _action(api, boss, "reopening", "Nota trocada").json()["code"] == "result_published"
    assert _call(api, clerk, "post", _path(w, "reopen/"), {"reason": "x"}).status_code == 403
    assert _call(api, boss, "post", _path(w, "reopen/"), {}).json()["code"] == "reason_required"
    with schema_context(w["tenant"].schema_name):
        assert AcademicOutcome().retained_enrollments(
            {uuid.UUID(w["child_enrollment"]), uuid.UUID(w["adult_enrollment"])}
        ) == {uuid.UUID(w["adult_enrollment"])}
        assert OutboxEvent.objects.filter(event_type="FinalResultPublished").count() == 2
        event = OutboxEvent.objects.get(event_type="FinalResultPublished", aggregate_id=w["child_enrollment"])
        run_event_handler.run(str(event.id), "apps.communication.handlers.final_result_published")
        mail = EmailDelivery.objects.get(category="grades")
        assert "Lia Souza foi publicado" in mail.body
        assert "conselho" not in mail.body
    # Reaberto e publicado sem mudança: ninguém é avisado de novo.
    assert _call(api, boss, "post", _path(w, "reopen/"), {"reason": "Conferência"}).json()["status"] == "computed"
    assert _call(api, clerk, "post", _path(w, "publish/")).status_code == 200
    with schema_context(w["tenant"].schema_name):
        assert OutboxEvent.objects.filter(event_type="FinalResultPublished").count() == 2


def test_pendencias_e_acompanhamento(
    api: Any, teacher: dict[str, Any], director: Any, make_member: Any  # noqa: F811
) -> None:  # fmt: skip
    boss = _as(api, teacher, director)
    _create_scheme(api, boss, **FINAL)
    refused = _call(api, boss, "post", _path(teacher, "compute/"))
    assert refused.json()["code"] == "results_pending"
    assert refused.json()["errors"]["pending"][:2] == [
        "Matemática: falta fechar 1ª etapa, 2ª etapa.", "Português: falta fechar 1ª etapa, 2ª etapa.",
    ]  # fmt: skip
    assert "prevê recuperação final" in refused.json()["errors"]["pending"][2]
    row = _call(api, boss, "get", "/results/").json()["results"][0]
    assert (row["class_group_name"], row["status"], row["pending_total"], row["students_total"]) == (
        "1º A",
        "open",
        3,
        2,
    )
    assert _call(api, teacher, "get", "/results/").status_code == 403
    other = _as(api, teacher, _member(teacher["tenant"], make_member, "secretary", unit_id=teacher["other"]))
    assert _call(api, other, "get", "/results/").json()["results"] == []
    assert _call(api, other, "get", _path(teacher)).status_code == 403


def test_quem_entrou_depois_infantil_e_conselho_por_frequencia(api: Any, closed: dict[str, Any]) -> None:
    boss = closed["boss"]
    with schema_context(closed["tenant"].schema_name):
        lia = SectionEnrollment.objects.filter(enrollment_id=closed["child_enrollment"])
        # Lia só cursou a 2ª etapa de Matemática e não tem nota de Português.
        StageResult.objects.filter(
            section_enrollment_id=lia.get(section_id=closed["math"]).id, grading_period_id=closed["stages"][0]
        ).delete()
        StageResult.objects.filter(section_enrollment_id=lia.get(section_id=closed["port"]).id).delete()
    body = _call(api, boss, "post", _path(closed, "compute/")).json()
    student = next(x for x in body["students"] if x["student_name"] == "Lia Souza")
    assert (student["status"], student["can_deliberate"]) == ("missing", True)
    assert [(x["year_average"], x["stages_count"]) for x in student["subjects"]] == [("5.00", 1), (None, 0)]

    with schema_context(closed["tenant"].schema_name):
        ParameterValue.objects.create(code="academic.council_overrides_attendance", value=True)
    path = _path(closed, "council/")
    done = _call(api, boss, "put", path, _council(closed, ("child", "keep", ""), ("adult", "approve", "Laudo")))
    assert _status(done.json()) == {"Caio Adulto": "approved_by_council", "Lia Souza": "failed_grade"}

    # Educação Infantil não reprova (RN-ACA-002), e a deliberação antiga deixa de valer.
    with schema_context(closed["tenant"].schema_name):
        Program.objects.update(stage="early_childhood")
    body = _call(api, boss, "post", _path(closed, "compute/")).json()
    assert set(_status(body).values()) == {"completed"}


def test_conceito_sem_avaliacao_e_regra_travada(api: Any, closed: dict[str, Any]) -> None:
    boss = closed["boss"]
    with schema_context(closed["tenant"].schema_name):
        CurriculumComponent.objects.filter(sections__id=closed["math"]).update(assessment_type="concept")
        CurriculumComponent.objects.filter(sections__id=closed["port"]).update(assessment_type="none")
    scales = [{"code": "A", "label": "Atingiu", "is_passing": True}, {"code": "N", "label": "", "is_passing": False}]
    concept = {"name": "Conceitos", "kind": "concept", "concepts": scales, "weights": []}
    assert _create_scheme(api, boss, **concept).status_code == 201
    assert set(_status(_call(api, boss, "post", _path(closed, "compute/")).json()).values()) == {
        "missing", "failed_attendance",
    }  # fmt: skip
    with schema_context(closed["tenant"].schema_name):
        for stage, code in zip(closed["stages"], ("A", "N"), strict=True):
            StageResult.objects.filter(grading_period_id=stage).update(closed_concept=code)
    body = _call(api, boss, "post", _path(closed, "compute/")).json()
    lia = next(x for x in body["students"] if x["student_name"] == "Lia Souza")
    assert [(x["concept"], x["status"]) for x in lia["subjects"]] == [("N", "failed_grade"), ("", "completed")]


def test_recuperacao_final_muda_ate_a_primeira_apuracao(api: Any, closed: dict[str, Any]) -> None:
    boss = closed["boss"]
    scheme = _call(api, boss, "get", "/grading-schemes/").json()[0]
    path = f"/grading-schemes/{scheme['id']}/"
    changed = _call(api, boss, "put", path, {**scheme, "final_recovery_passing_grade": "5.5"})
    assert changed.status_code == 200, changed.json()
    _call(api, boss, "post", _path(closed, "compute/"))
    refused = _call(api, boss, "put", path, {**scheme, "final_recovery_passing_grade": "4"})
    assert refused.json()["code"] == "grading_scheme_in_use"
    # Fora do período da recuperação, só a Direção corrige, com justificativa.
    with schema_context(closed["tenant"].schema_name):
        yesterday = TODAY - timedelta(days=1)
        GradingPeriod.objects.filter(id=closed["stages"][1]).update(end_date=TODAY - timedelta(days=3))
        GradingPeriod.objects.filter(is_final_assessment=True).update(
            start_date=TODAY - timedelta(days=2), end_date=yesterday, entry_deadline=yesterday
        )
    assert _exam(api, closed, "7").json()["code"] == "entry_deadline_passed"
    assert _exam(api, boss, "7").json()["code"] == "reason_required"
    assert _exam(api, boss, "7", reason="Entrega atrasada").json()["rows"][0]["status"] == "approved"
    assert _exam(api, boss, None, reason="Aluno trocado").json()["rows"][0]["status"] == "in_recovery"
    with schema_context(closed["tenant"].schema_name):
        entry = AuditEntry.objects.filter(entity_type="academic.ClassResult").order_by("-occurred_at").first()
        assert entry.changes["final_recovery"] == {closed["child_enrollment"]: ["7.00", None]}
        assert FinalResult.objects.filter(exam_score__isnull=False).count() == 0
        AcademicPeriod.objects.filter(id=closed["period"]).update(status="closed")
    assert _call(api, boss, "post", _path(closed, "compute/")).json()["code"] == "period_closed"


def test_resumo_no_inicio_do_portal(api: Any, closed: dict[str, Any], make_member: Any) -> None:
    """RF-POR-002: frequência e a última nota fechada; o texto do parecer nunca vai para o resumo."""
    guardian = _member(closed["tenant"], make_member, "guardian")
    now = timezone.now()
    with schema_context(closed["tenant"].schema_name):
        Person.objects.filter(id=closed["mother"]).update(user_id=guardian.id)
        first, second = (StageResult.objects.filter(grading_period_id=x) for x in closed["stages"])
        second.update(closed_at=None)
        first.update(closed_at=now - timedelta(days=5))
        member = SectionEnrollment.objects.get(enrollment__student_id=closed["child"], section_id=closed["port"])
        first.filter(section_enrollment_id=member.id).update(closed_at=now)
    mother = _as(api, closed, guardian)
    path = f"/portal/students/{closed['child']}/summary/"
    current = _call(api, mother, "get", path).json()["current"]
    assert (current["attendance_pct"], current["absent_hours"]) == ("100.0", "0.00")
    assert current["class_group_name"] == "1º A"
    latest = current["latest_grade"]
    assert (latest["subject_name"], latest["grade"], latest["concept"]) == ("Português", "8.00", "")
    assert latest["closed_on"] == str(timezone.localdate(now))
    assert _call(api, mother, "get", f"/portal/students/{closed['adult']}/summary/").status_code == 404

    with schema_context(closed["tenant"].schema_name):
        StageResult.objects.filter(section_enrollment_id=member.id).update(final_average=None, closed_report="Texto")
    response = _call(api, mother, "get", path)
    assert response.json()["current"]["latest_grade"]["grade"] is None
    assert "Texto" not in response.content.decode()
    with schema_context(closed["tenant"].schema_name):
        StageResult.objects.update(closed_at=None)
    assert _call(api, mother, "get", path).json()["current"]["latest_grade"] is None
    with schema_context(closed["tenant"].schema_name):
        AcademicPeriod.objects.filter(id=closed["period"]).update(status="closed")
    assert _call(api, mother, "get", path).json() == {"current": None}


def test_boletim_no_portal_e_na_secretaria(api: Any, closed: dict[str, Any], make_member: Any) -> None:
    guardian = _member(closed["tenant"], make_member, "guardian")
    with schema_context(closed["tenant"].schema_name):
        Person.objects.filter(id=closed["mother"]).update(user_id=guardian.id)
        # Etapa ainda não fechada: a nota não aparece (UX-Q03).
        StageResult.objects.filter(grading_period_id=closed["stages"][1]).update(closed_at=None)
    mother = _as(api, closed, guardian)
    path = f"/portal/students/{closed['child']}/report-cards/"
    card = _call(api, mother, "get", path).json()[0]
    assert (card["result"], card["has_content"], len(card["stages"])) == (None, True, 2)
    math = card["subjects"][0]
    assert [(c["is_closed"], c["grade"]) for c in math["stages"]] == [(True, "4.00"), (False, None)]
    assert math["final"] is None
    pdf = _call(api, mother, "get", f"{path}{closed['child_enrollment']}/?stage_id={closed['stages'][0]}")
    assert (pdf.status_code, pdf["Content-Type"], pdf.content[:4]) == (200, "application/pdf", b"%PDF")
    assert _call(api, mother, "get", f"{path}{closed['adult_enrollment']}/").status_code == 404
    assert _call(api, mother, "get", f"/portal/students/{closed['adult']}/report-cards/").status_code == 404
    assert _call(api, mother, "get", f"{path}{closed['child_enrollment']}/?stage_id={uuid.uuid4()}").status_code == 404

    clerk = _as(api, closed, _member(closed["tenant"], make_member, "secretary"))
    with schema_context(closed["tenant"].schema_name):
        StageResult.objects.update(closed_at=timezone.now())
        StageResult.objects.filter(grading_period_id=closed["stages"][0]).update(closed_report="Participa das aulas.")
    _call(api, clerk, "post", _path(closed, "compute/"))
    _exam(api, closed, "6")
    assert _call(api, clerk, "post", _path(closed, "publish/")).status_code == 200
    card = _call(api, mother, "get", path).json()[0]
    assert (card["result"], card["subjects"][0]["final"]["exam_score"]) == ("approved", "6.00")
    for url in (_path(closed, "report-cards/"), f"/enrollments/{closed['child_enrollment']}/report-card/"):
        assert _call(api, clerk, "get", url).content[:4] == b"%PDF"
    assert _call(api, closed, "get", _path(closed, "report-cards/")).status_code == 403
    with schema_context(closed["tenant"].schema_name):
        # O parecer é sensível: cada emissão pela escola fica registrada.
        assert AuditEntry.objects.filter(action="view_sensitive", entity_type="enrollment.Enrollment").count() == 3
        StageResult.objects.all().delete()
        EnrollmentResult.objects.all().delete()
    assert _call(api, clerk, "get", _path(closed, "report-cards/")).json()["code"] == "report_card_empty"


PRIOR = {
    "year": 2020, "level_name": "Pré II", "school_name": "Escola Anterior", "city": "Recife", "state": "pe",
    "outcome": "Concluiu", "total_hours": "800", "attendance_pct": "92.5",
    "subjects": [{"name": "Matemática", "grade": "8,5", "hours": "160"}, {"name": "Arte", "grade": "B"}],
}  # fmt: skip


def test_historico_escolar(api: Any, closed: dict[str, Any], make_member: Any) -> None:
    clerk = _as(api, closed, _member(closed["tenant"], make_member, "secretary"))
    path = f"/students/{closed['adult']}/transcript/"
    body = _call(api, clerk, "get", path).json()
    assert [(y["level_name"], y["outcome"], y["is_final"]) for y in body["years"]] == [("1º ano", "Cursando", False)]
    assert _call(api, clerk, "post", path).json()["code"] == "transcript_empty"

    studies = f"/students/{closed['adult']}/prior-studies/"
    created = _call(api, clerk, "post", studies, PRIOR)
    assert created.status_code == 201, created.json()
    first = created.json()["years"][0]
    assert (first["place"], first["subjects"][0]["hours"], first["subjects"][1]["hours"]) == (
        "Recife/PE",
        "160.00",
        None,
    )
    assert _call(api, clerk, "post", studies, PRIOR).json()["code"] == "prior_study_duplicate"
    twice = {**PRIOR, "year": 2019, "subjects": [{"name": "Arte"}, {"name": "arte "}]}
    assert list(_call(api, clerk, "post", studies, twice).json()["errors"]) == ["subjects"]
    assert list(_call(api, clerk, "post", studies, {**PRIOR, "year": 1900}).json()["errors"]) == ["year"]
    assert list(_call(api, clerk, "post", studies, {**PRIOR, "city": " "}).json()["errors"]) == ["city"]
    prior = f"/prior-studies/{first['prior_id']}/"
    assert _call(api, clerk, "put", prior, {**PRIOR, "outcome": "Aprovado"}).json()["years"][0]["outcome"] == "Aprovado"

    _call(api, clerk, "post", _path(closed, "compute/"))
    _exam(api, closed, "7")
    _call(api, clerk, "post", _path(closed, "publish/"))
    # Reprovado também tem histórico; o débito nunca bloqueia (RN-MAT-004).
    last = _call(api, clerk, "get", path).json()["years"][-1]
    assert (last["outcome"], last["attendance_pct"]) == ("Reprovado por frequência", "70.00")
    issued = _call(api, clerk, "post", path)
    assert issued.status_code == 201, issued.json()
    assert issued.json()["filename"].startswith("historico-escolar-")
    _call(api, clerk, "post", path)
    assert _call(api, clerk, "get", path).json()["issues_total"] == 2
    assert _call(api, clerk, "delete", prior).status_code == 204
    assert _call(api, clerk, "delete", prior).status_code == 404
    assert _call(api, closed, "get", path).status_code == 403
    other = _as(api, closed, _member(closed["tenant"], make_member, "secretary", unit_id=closed["other"]))
    assert _call(api, other, "get", path).status_code == 404


def test_boletim_avisado_quando_a_ultima_disciplina_fecha(
    api: Any, teacher: dict[str, Any], director: Any, make_member: Any  # noqa: F811
) -> None:  # fmt: skip
    boss = _as(api, teacher, director)
    with schema_context(teacher["tenant"].schema_name):
        CurriculumComponent.objects.update(assessment_type="none")
        assert Section.objects.count() == 2
        mother = _member(teacher["tenant"], make_member, "guardian")
        Person.objects.filter(id=teacher["mother"]).update(user_id=mother.id)
    assert _action(api, teacher, "closing").status_code == 200
    with schema_context(teacher["tenant"].schema_name):
        assert not OutboxEvent.objects.filter(event_type="ReportCardAvailable").exists()
    body = {"stage_id": teacher["stages"][1], "reason": "Professora de licença"}
    assert _call(api, boss, "post", f"/sections/{teacher['port']}/closing/", body).status_code == 200
    # Reabrir e fechar de novo não repete o aviso.
    _action(api, boss, "reopening", "Correção")
    _action(api, boss, "closing", "Correção")
    with schema_context(teacher["tenant"].schema_name):
        assert OutboxEvent.objects.filter(event_type="ReportCardAvailable").count() == 2
        event = OutboxEvent.objects.get(event_type="ReportCardAvailable", aggregate_id=teacher["child_enrollment"])
        run_event_handler.run(str(event.id), "apps.communication.handlers.report_card_available")
        assert "Lia Souza (2ª etapa)" in EmailDelivery.objects.get(category="grades").body


def test_frequencia_minima_nao_arredonda() -> None:
    from apps.academic.frequency import Tally
    from apps.academic.results import _exact_pct

    assert _exact_pct(Tally(Decimal(800), Decimal("200.05"))) == Decimal("74.99")
    assert _exact_pct(Tally()) is None
