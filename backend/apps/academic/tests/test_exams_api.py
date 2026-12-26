"""Calendário de provas: gestão, escopo e portal (RF-ACA-019, RF-POR-002; RN-CAD-005)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import pytest
from django_tenants.utils import schema_context

from apps.academic.models import Exam
from apps.academic.tests.test_diary_api import END, TODAY, _call, school  # noqa: F401
from apps.audit.models import AuditEntry
from apps.communication.models import EmailDelivery, PushDelivery, PushSubscription
from apps.enrollment.models import Enrollment, SectionEnrollment
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.institution.models import AcademicPeriod, CalendarEvent
from apps.people.models import GuardianshipLink, Person

pytestmark = pytest.mark.postgres

NEXT = TODAY + timedelta(days=7)


def _login(api: Any, w: dict[str, Any], make_member: Any, role: str, unit: Any = None) -> None:
    w["host"] = _session(api, w["tenant"], _member(w["tenant"], make_member, role, unit))


def _batch(w: dict[str, Any], *sections: str, published: bool = True, **extra: Any) -> dict[str, Any]:
    items = [{"section_id": str(w[x]), "date": str(NEXT), **extra} for x in sections]
    return {"name": "Prova bimestral", "is_published": published, "items": items}


def _guardian_login(api: Any, w: dict[str, Any], make_member: Any, *, restricted: bool = False) -> None:
    user = _member(w["tenant"], make_member, "guardian")
    with schema_context(w["tenant"].schema_name):
        Person.objects.filter(id=w["mother"]).update(user_id=user.id)
        if restricted:
            GuardianshipLink.objects.filter(guardian_id=w["mother"]).update(
                access_restricted=True, restriction_document_id=uuid.uuid4()
            )
    w["host"] = _session(api, w["tenant"], user)


def test_secretaria_monta_publica_e_altera(api: Any, school: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    _login(api, school, make_member, "secretary")
    options = _call(api, school, "get", "/exams/options/").json()
    assert [(o["name"], o["is_class_group"], [x["subject_name"] for x in o["sections"]]) for o in options] == [
        ("1º A", True, ["Matemática", "Português"])
    ]
    body = _batch(school, "math", "port", published=False, start_time="08:00", content="Frações")
    created = _call(api, school, "post", "/exams/", body)
    assert created.status_code == 201, created.json()
    first, second = created.json()
    assert (first["subject_name"], first["class_group_name"], first["start_time"]) == ("Matemática", "1º A", "08:00")
    assert _call(api, school, "post", "/exams/", body).json()["code"] == "exam_duplicate"

    edited = {"name": "Prova bimestral", "date": str(NEXT + timedelta(days=1)), "content": "Decimais"}
    changed = _call(api, school, "put", f"/exams/{first['id']}/", edited)
    assert changed.status_code == 200, changed.json()
    assert (changed.json()["date"], changed.json()["start_time"]) == (edited["date"], None)

    ids = {"ids": [first["id"], second["id"]]}
    assert _call(api, school, "post", "/exams/publish/", ids).json() == {"published": 2}
    assert _call(api, school, "post", "/exams/publish/", ids).json() == {"published": 0}

    def listed(query: str) -> list[str]:
        return [x["subject_name"] for x in _call(api, school, "get", f"/exams/?{query}").json()]

    assert listed(f"class_group_id={school['group']}&unit_id={school['unit']}") == ["Português", "Matemática"]
    assert listed(f"date_from={edited['date']}") == ["Matemática"]
    assert listed(f"date_to={NEXT}") == ["Português"]
    assert _call(api, school, "get", "/exams/?date_from=ontem").json()["code"] == "validation_error"

    assert _call(api, school, "delete", f"/exams/{second['id']}/").status_code == 204
    assert _call(api, school, "delete", f"/exams/{second['id']}/").json()["code"] == "exam_not_found"
    with schema_context(school["tenant"].schema_name):
        actions = AuditEntry.objects.filter(entity_type="academic.Exam").values_list("action", flat=True)
        assert sorted(actions) == ["create", "create", "delete", "update", "update", "update"]


def test_data_precisa_ser_letiva_e_o_lote_e_atomico(
    api: Any, school: dict[str, Any], make_member: Any  # noqa: F811
) -> None:  # fmt: skip
    _login(api, school, make_member, "director")
    with schema_context(school["tenant"].schema_name):
        CalendarEvent.objects.create(
            unit_id=school["unit"], kind="holiday", title="Feriado", suspends_classes=True,
            start_date=NEXT + timedelta(days=1), end_date=NEXT + timedelta(days=1),
        )  # fmt: skip
    body = _batch(school, "math", "port")
    for wrong in (NEXT + timedelta(days=1), END + timedelta(days=1)):
        body["items"][1]["date"] = str(wrong)
        assert _call(api, school, "post", "/exams/", body).json()["code"] == "not_school_day"
    with schema_context(school["tenant"].schema_name):
        assert not Exam.objects.exists()
        AcademicPeriod.objects.filter(id=school["period"]).update(status="closed")
    assert _call(api, school, "post", "/exams/", _batch(school, "math")).json()["code"] == "period_closed"
    assert _call(api, school, "get", "/exams/options/").json() == []
    assert _call(api, school, "post", "/exams/", {**body, "name": "   "}).status_code == 400
    missing = {**body, "items": [{"section_id": str(uuid.uuid4()), "date": str(NEXT)}]}
    assert _call(api, school, "post", "/exams/", missing).json()["code"] == "section_not_found"


def test_quem_ve_e_quem_altera(api: Any, school: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    _login(api, school, make_member, "secretary")
    exam = _call(api, school, "post", "/exams/", _batch(school, "math")).json()[0]
    _call(api, school, "post", "/exams/", _batch(school, "port", published=False))

    for role in ("teacher", "counselor"):  # rascunho não aparece, e ninguém daqui altera
        _login(api, school, make_member, role)
        assert [x["id"] for x in _call(api, school, "get", "/exams/").json()] == [exam["id"]]
        assert _call(api, school, "post", "/exams/", _batch(school, "math")).status_code == 403
        assert _call(api, school, "delete", f"/exams/{exam['id']}/").status_code == 403
    for role in ("finance", "guardian", "student"):
        _login(api, school, make_member, role)
        assert _call(api, school, "get", "/exams/").status_code == 403

    _login(api, school, make_member, "secretary", school["other"])  # outra unidade
    assert _call(api, school, "get", "/exams/").json() == []
    assert _call(api, school, "get", "/exams/options/").json() == []
    assert _call(api, school, "post", "/exams/", _batch(school, "math")).status_code == 403
    assert _call(api, school, "post", "/exams/publish/", {"ids": [exam["id"]]}).json() == {"published": 0}


def test_responsavel_ve_so_as_provas_publicadas_do_aluno(
    api: Any, school: dict[str, Any], make_member: Any  # noqa: F811
) -> None:  # fmt: skip
    _login(api, school, make_member, "secretary")
    _call(api, school, "post", "/exams/", _batch(school, "math", start_time="08:00", content="Frações"))
    _call(api, school, "post", "/exams/", _batch(school, "port", published=False))
    _guardian_login(api, school, make_member)
    path = f"/portal/students/{school['child']}/exams/"
    response = _call(api, school, "get", path)
    assert response["Cache-Control"] == "no-store"
    [row] = response.json()
    assert {k: v for k, v in row.items() if k != "id"} == {
        "subject_name": "Matemática", "class_group_name": "1º A", "name": "Prova bimestral",
        "date": str(NEXT), "start_time": "08:00", "content": "Frações",
    }  # fmt: skip
    assert _call(api, school, "get", f"/portal/students/{school['adult']}/exams/").status_code == 404

    with schema_context(school["tenant"].schema_name):  # saiu da turma antes da prova
        links = SectionEnrollment.objects.filter(enrollment_id=school["child_enrollment"])
        links.update(end_date=TODAY)
    assert _call(api, school, "get", path).json() == []
    with schema_context(school["tenant"].schema_name):
        links.update(end_date=None)
        Enrollment.objects.filter(id=school["child_enrollment"]).update(status="transferred")
    assert _call(api, school, "get", path).json() == []


def test_vinculo_restrito_nao_ve_provas(api: Any, school: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    _guardian_login(api, school, make_member, restricted=True)
    assert _call(api, school, "get", f"/portal/students/{school['child']}/exams/").status_code == 404


def _mails(w: dict[str, Any]) -> list[tuple[str, str]]:
    """Avisos do calendário desde a última leitura."""
    with schema_context(w["tenant"].schema_name):
        rows = EmailDelivery.objects.filter(category="exams")
        found = [(m.subject, m.body) for m in rows.order_by("created_at")]
        rows.delete()
        return found


def test_supervisao_marca_provas_e_nao_configura_o_calendario(
    api: Any, school: dict[str, Any], make_member: Any  # noqa: F811
) -> None:  # fmt: skip
    _login(api, school, make_member, "supervisor")
    [exam] = _call(api, school, "post", "/exams/", _batch(school, "math", published=False)).json()
    assert _call(api, school, "post", "/exams/publish/", {"ids": [exam["id"]]}).json() == {"published": 1}
    assert _call(api, school, "delete", f"/exams/{exam['id']}/").status_code == 204
    host = {"HTTP_HOST": school["host"]}
    assert api.get("/api/v1/institution/events/", **host).status_code == 200
    assert api.post("/api/v1/institution/events/", {}, format="json", **host).status_code == 403
    assert api.get("/api/v1/people/", **host).status_code == 403


def test_familia_e_avisada_ao_publicar_alterar_e_retirar(
    api: Any, school: dict[str, Any], make_member: Any  # noqa: F811
) -> None:  # fmt: skip
    guardian = _member(school["tenant"], make_member, "guardian")
    with schema_context(school["tenant"].schema_name):
        Person.objects.filter(id=school["mother"]).update(user_id=guardian.id)
        PushSubscription.objects.create(user_id=guardian.id, endpoint="https://push.test/1", p256dh="k", auth="a")
    _login(api, school, make_member, "secretary")
    drafts = _call(api, school, "post", "/exams/", _batch(school, "math", "port", published=False)).json()
    assert _mails(school) == []  # rascunho não avisa

    _call(api, school, "post", "/exams/publish/", {"ids": [x["id"] for x in drafts]})
    [(subject, body)] = _mails(school)  # duas provas, uma mensagem
    assert subject == "Provas marcadas"
    assert f"- Matemática: Prova bimestral, {NEXT:%d/%m/%Y}" in body and "- Português:" in body
    with schema_context(school["tenant"].schema_name):
        push = PushDelivery.objects.get(category="exams")
        assert (push.body, push.url) == (
            "Há provas novas no calendário. Abra o ALVORVIA para ver.", "/portal/academico",
        )  # fmt: skip

    path = f"/exams/{drafts[0]['id']}/"
    same = {"name": "Prova bimestral", "date": str(NEXT), "content": "", "is_published": True}
    assert _call(api, school, "put", path, same).status_code == 200
    assert _mails(school) == []  # salvar sem mudar nada não avisa
    moved = {**same, "date": str(NEXT + timedelta(days=1)), "start_time": "09:30"}
    _call(api, school, "put", path, moved)
    [(subject, body)] = _mails(school)
    assert subject == "Prova alterada" and f"{NEXT + timedelta(days=1):%d/%m/%Y}, às 09:30" in body

    _call(api, school, "put", path, {**moved, "date": str(NEXT + timedelta(days=2)), "is_published": False})
    [(subject, body)] = _mails(school)  # volta a rascunho: a família conhece a data antiga
    assert subject == "Prova retirada do calendário" and f"{NEXT + timedelta(days=1):%d/%m/%Y}" in body
    assert _call(api, school, "delete", path).status_code == 204
    assert _mails(school) == []  # era rascunho
    assert _call(api, school, "delete", f"/exams/{drafts[1]['id']}/").status_code == 204
    assert [s for s, _ in _mails(school)] == ["Prova retirada do calendário"]


def test_quem_nao_recebe_aviso_de_prova(api: Any, school: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    _guardian_login(api, school, make_member, restricted=True)
    _login(api, school, make_member, "secretary")
    _call(api, school, "post", "/exams/", _batch(school, "math"))
    assert _mails(school) == []  # vínculo restrito

    with schema_context(school["tenant"].schema_name):
        GuardianshipLink.objects.filter(guardian_id=school["mother"]).update(
            access_restricted=False, restriction_document_id=None
        )
    past = _batch(school, "port")
    past["items"][0]["date"] = str(TODAY - timedelta(days=1))
    assert _call(api, school, "post", "/exams/", past).status_code == 201
    assert _mails(school) == []  # prova que já passou

    with schema_context(school["tenant"].schema_name):
        Enrollment.objects.filter(id=school["child_enrollment"]).update(status="transferred")
    _call(api, school, "post", "/exams/", {**_batch(school, "port"), "name": "Outra"})
    assert _mails(school) == []  # matrícula encerrada
