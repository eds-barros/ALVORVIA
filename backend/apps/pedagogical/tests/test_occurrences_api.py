"""Ocorrências: registro, análise, comunicação e ciência da família (RF-EAD-002, ADR-0054)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.academic.tests.test_diary_api import school, teacher, world  # noqa: F401
from apps.audit.models import AuditEntry
from apps.communication import handlers
from apps.communication.models import EmailDelivery
from apps.core import personal_data
from apps.core.models import OutboxEvent
from apps.enrollment.tests.test_enrollment_api import _member, _session
from apps.pedagogical.models import Occurrence, OccurrenceAcknowledgement, OccurrenceType
from apps.people.interfaces import data_subject, legal_portal_user_ids
from apps.people.models import GuardianshipLink, Person, Student

pytestmark = pytest.mark.postgres

BASE = "/api/v1/pedagogical"
TODAY = timezone.localdate()
SECRET = "Lia empurrou o colega Bento na fila do recreio."
MESSAGE = "Lia se envolveu em um conflito no recreio. Conversamos com ela."
REASON = "Registro lançado no aluno errado."


@pytest.fixture
def w(api: Any, school: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    """Professora Ana (só Matemática do 1º A), Direção, Rita (mãe da Lia) e Caio (aluno adulto)."""
    users = {"teacher": school["teacher_user"]}
    for who, role in (("director", "director"), ("rita", "guardian"), ("caio", "student")):
        users[who] = _member(school["tenant"], make_member, role)
    with schema_context(school["tenant"].schema_name):
        Person.objects.filter(id=school["mother"]).update(user_id=users["rita"].id)
        Person.objects.filter(id=school["adult_person"]).update(user_id=users["caio"].id)
        kind = OccurrenceType.objects.create(name="Conflito entre alunos", severity="medium")
    return {**school, "api": api, "users": users, "type": str(kind.id), "tokens": {}}


def _as(w: dict[str, Any], who: str) -> dict[str, Any]:
    if who not in w["tokens"]:
        w["host"] = _session(w["api"], w["tenant"], w["users"][who])
        w["tokens"][who] = w["api"]._credentials["HTTP_AUTHORIZATION"]
    w["api"].credentials(HTTP_AUTHORIZATION=w["tokens"][who])
    return w


def _call(w: dict[str, Any], method: str, path: str, body: Any = None) -> Any:
    return getattr(w["api"], method)(f"{BASE}{path}", body, format="json", HTTP_HOST=w["host"])


def _get(w: dict[str, Any], path: str) -> Any:
    return w["api"].get(f"{BASE}{path}", HTTP_HOST=w["host"])


def _body(w: dict[str, Any], student: str = "child", **extra: Any) -> dict[str, Any]:
    return {
        "student_id": str(w[student]), "type_id": w["type"], "occurred_on": str(TODAY), "description": SECRET, **extra
    }  # fmt: skip


def _register(w: dict[str, Any], who: str = "teacher", student: str = "child", **extra: Any) -> dict[str, Any]:
    response = _call(_as(w, who), "post", "/occurrences/", _body(w, student, **extra))
    assert response.status_code == 201, response.json()
    return dict(response.json())


def _publish(w: dict[str, Any], item: dict[str, Any], **extra: Any) -> Any:
    body = {"measure": "verbal_warning", "family_message": MESSAGE, **extra}
    return _call(_as(w, "director"), "post", f"/occurrences/{item['id']}/publish/", body)


def _code(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["code"]


def _schema(w: dict[str, Any]) -> Any:
    return schema_context(w["tenant"].schema_name)


def test_do_registro_do_professor_a_ciencia_da_mae(w: dict[str, Any]) -> None:
    item = _register(w, occurred_at_time="09:40")
    assert (item["status"], item["class_group_name"], item["occurred_at_time"]) == ("open", "1º A", "09:40")
    assert (item["can_edit"], item["can_manage"], item["student_name"]) == (True, False, "Lia Souza")
    assert _get(_as(w, "director"), "/occurrences/summary/").json() == {"open": 1, "awaiting": 0, "late": 0}
    # Em análise, a família ainda não vê nada.
    portal = f"/portal/students/{w['child']}/occurrences/"
    assert _get(_as(w, "rita"), portal).json() == []
    assert _call(w, "post", f"/portal/occurrences/{item['id']}/acknowledge/").status_code == 404

    published = _publish(w, item)
    assert published.status_code == 200, published.json()
    assert (published.json()["status"], published.json()["acknowledged"]) == ("published", False)
    [row] = _get(_as(w, "rita"), portal).json()
    assert (row["family_message"], row["measure"], row["can_acknowledge"]) == (MESSAGE, "verbal_warning", True)
    assert "Bento" not in str(row) and "description" not in row

    path = f"/portal/occurrences/{item['id']}/acknowledge/"
    first = _call(w, "post", path).json()
    assert first["can_acknowledge"] is False and first["acknowledged_at"]
    assert _call(w, "post", path).json()["acknowledged_at"] == first["acknowledged_at"]
    detail = _get(_as(w, "teacher"), f"/occurrences/{item['id']}/").json()
    assert detail["acknowledged"] is True and detail["can_edit"] is False
    assert [a["channel"] for a in detail["acknowledgements"]] == ["portal"]
    with _schema(w):
        trail = AuditEntry.objects.filter(entity_type__startswith="pedagogical.")
        assert trail.count() == 3
        assert not any(x in str(list(trail.values_list("changes", "reason"))) for x in ("Bento", "recreio"))
        ack = OccurrenceAcknowledgement.objects.get()
        with pytest.raises(TypeError):
            ack.save()


def test_professor_so_registra_dos_seus_alunos_e_ve_os_proprios(w: dict[str, Any]) -> None:
    names = [x["name"] for x in _get(_as(w, "teacher"), "/students/").json()]
    assert names == ["Caio Adulto", "Lia Souza"]
    assert [x["class_group_name"] for x in _get(w, "/students/?q=lia").json()] == ["1º A"]
    assert _get(w, "/students/?q=teo").json() == []
    assert _code(_call(w, "post", "/occurrences/", _body(w, "orphan"))) == (404, "student_not_found")
    assert _code(_call(w, "post", "/occurrences/", _body(w) | {"student_id": str(uuid.uuid4())}))[0] == 404
    other = _register(w, "director")
    mine = _register(w, "teacher")
    assert [x["id"] for x in _get(w, "/occurrences/").json()["results"]] == [mine["id"]]
    assert _get(w, f"/occurrences/{other['id']}/").status_code == 404
    assert _get(w, "/occurrences/summary/").status_code == 403
    assert _call(w, "post", f"/occurrences/{mine['id']}/publish/", {}).status_code == 403
    assert _call(w, "post", "/occurrence-types/", {"name": "X", "severity": "light"}).status_code == 403
    changed = _call(w, "put", f"/occurrences/{mine['id']}/", _body(w, description="Relato corrigido por mim."))
    assert changed.json()["description"] == "Relato corrigido por mim."
    # A Direção escolhe qualquer aluno das unidades do perfil, mesmo sem turma.
    assert [x["name"] for x in _get(_as(w, "director"), "/students/?q=teo").json()] == ["Teo Sem Responsavel"]
    assert _get(w, "/students/").json() == []
    assert _get(w, "/occurrences/").json()["count"] == 2


def test_direcao_de_outra_unidade_nao_alcanca(w: dict[str, Any], make_member: Any) -> None:
    item = _register(w)
    w["users"]["north"] = _member(w["tenant"], make_member, "director", w["other"])
    assert _get(_as(w, "north"), f"/occurrences/{item['id']}/").status_code == 404
    assert _get(w, "/occurrences/").json()["count"] == 0
    assert _get(w, "/occurrences/summary/").json()["open"] == 0
    body = {"measure": "none", "family_message": MESSAGE}
    assert _call(w, "post", f"/occurrences/{item['id']}/publish/", body).status_code == 404
    assert _code(_call(w, "post", "/occurrences/", _body(w))) == (404, "student_not_found")


def test_vale_a_unidade_da_matricula_e_nao_a_do_cadastro(w: dict[str, Any], make_member: Any) -> None:
    """O cadastro ficou na outra unidade, mas o aluno estuda na Sede."""
    with _schema(w):
        Student.objects.filter(id=w["child"]).update(unit_id=w["other"])
    w["users"]["main"] = _member(w["tenant"], make_member, "director", w["unit"])
    w["users"]["north"] = _member(w["tenant"], make_member, "director", w["other"])
    assert [x["class_group_name"] for x in _get(_as(w, "main"), "/students/?q=lia").json()] == ["1º A"]
    for who in ("teacher", "main"):
        assert _register(w, who)["class_group_name"] == "1º A"
    assert _get(_as(w, "main"), "/occurrences/").json()["count"] == 2
    # Quem só alcança a unidade do cadastro registra nela, sem turma.
    mine = _register(w, "north")
    assert (mine["class_group_name"], mine["can_manage"]) == ("", True)
    assert _get(w, "/occurrences/").json()["count"] == 1


def test_validacoes_do_registro_e_da_medida(w: dict[str, Any]) -> None:
    _as(w, "director")
    for extra, field in (
        ({"occurred_on": str(TODAY + timedelta(days=1))}, "occurred_on"),
        ({"description": "   curto   "}, "description"),
        ({"type_id": str(uuid.uuid4())}, "type_id"),
    ):
        response = _call(w, "post", "/occurrences/", _body(w, **extra))
        assert response.status_code == 422 and field in response.json()["errors"]
    item = _register(w, "director")
    assert "family_message" in _publish(w, item, family_message=" ok ").json()["errors"]
    assert "suspension_start" in _publish(w, item, measure="suspension").json()["errors"]
    days = {"suspension_start": str(TODAY), "suspension_end": str(TODAY - timedelta(days=1))}
    assert "suspension_end" in _publish(w, item, measure="suspension", **days).json()["errors"]
    days["suspension_end"] = str(TODAY + timedelta(days=1))
    done = _publish(w, item, measure="suspension", **days).json()
    assert (done["suspension_start"], done["suspension_end"]) == (str(TODAY), days["suspension_end"])
    # Comunicada, não muda mais.
    assert _code(_publish(w, item)) == (409, "occurrence_status_conflict")
    assert _code(_call(w, "put", f"/occurrences/{item['id']}/", _body(w))) == (409, "occurrence_status_conflict")
    # Sem suspensão, as datas enviadas são descartadas.
    other = _publish(w, _register(w, "director"), **days).json()
    assert (other["suspension_start"], other["suspension_end"]) == (None, None)
    with _schema(w), pytest.raises(IntegrityError), transaction.atomic():
        Occurrence.objects.filter(id=item["id"]).update(suspension_end=TODAY - timedelta(days=9))


def test_arquivar_e_cancelar(w: dict[str, Any]) -> None:
    item = _register(w)
    _as(w, "director")
    path = f"/occurrences/{item['id']}"
    assert "reason" in _call(w, "post", f"{path}/dismiss/", {"reason": "curto"}).json()["errors"]
    assert _code(_call(w, "post", f"{path}/cancel/", {"reason": REASON})) == (409, "occurrence_status_conflict")
    done = _call(w, "post", f"{path}/dismiss/", {"reason": REASON}).json()
    assert (done["status"], done["closed_reason"]) == ("dismissed", REASON)
    published = _register(w)
    _publish(w, published)
    cancelled = _call(w, "post", f"/occurrences/{published['id']}/cancel/", {"reason": REASON})
    assert cancelled.json()["status"] == "cancelled"
    [row] = _get(_as(w, "rita"), f"/portal/students/{w['child']}/occurrences/").json()
    assert (row["status"], row["can_acknowledge"]) == ("cancelled", False) and REASON not in str(row)
    ack = _call(w, "post", f"/portal/occurrences/{published['id']}/acknowledge/")
    assert _code(ack) == (409, "occurrence_status_conflict")
    with _schema(w):
        assert OutboxEvent.objects.filter(event_type="OccurrenceCancelled").count() == 1


def test_ciencia_presencial_prazo_e_filtros(w: dict[str, Any]) -> None:
    item = _register(w)
    _publish(w, item)
    quiet = _register(w)
    _publish(w, quiet, requires_acknowledgement=False)
    with _schema(w):
        Occurrence.objects.filter(id=item["id"]).update(published_at=timezone.now() - timedelta(days=5))
    assert _get(w, "/occurrences/summary/").json() == {"open": 0, "awaiting": 1, "late": 1}
    for state in ("awaiting", "late"):
        [row] = _get(w, f"/occurrences/?status={state}").json()["results"]
        assert (row["id"], row["is_late"]) == (item["id"], True)
    assert _get(w, "/occurrences/?status=published&q=lia").json()["count"] == 2
    assert _get(w, f"/occurrences/?type={uuid.uuid4()}").json()["count"] == 0
    assert _get(w, "/occurrences/?status=x").status_code == 422
    assert _get(w, "/occurrences/?type=x").status_code == 422
    body = {"person_name": "Rita Souza", "note": "Assinou a ficha na reunião de hoje."}
    assert "note" in _call(
        w, "post", f"/occurrences/{item['id']}/acknowledgement/", body | {"note": "sim"}
    ).json()["errors"]  # fmt: skip
    done = _call(w, "post", f"/occurrences/{item['id']}/acknowledgement/", body).json()
    assert [(a["channel"], a["person_name"]) for a in done["acknowledgements"]] == [("in_person", "Rita Souza")]
    assert _get(w, "/occurrences/summary/").json()["awaiting"] == 0
    refused = _call(w, "post", f"/occurrences/{quiet['id']}/acknowledgement/", body)
    assert _code(refused) == (409, "acknowledgement_not_required")


def test_portal_so_para_quem_responde_pelo_aluno(w: dict[str, Any]) -> None:
    _publish(w, _register(w))
    adult = _publish(w, _register(w, student="adult")).json()
    child, mine = (f"/portal/students/{w[x]}/occurrences/" for x in ("child", "adult"))
    # O aluno maior lê e dá ciência das próprias; não alcança as dos outros.
    assert len(_get(_as(w, "caio"), mine).json()) == 1
    assert _call(w, "post", f"/portal/occurrences/{adult['id']}/acknowledge/").status_code == 200
    assert _get(w, child).status_code == 404
    assert _get(_as(w, "rita"), mine).status_code == 404
    assert _call(w, "post", f"/portal/occurrences/{adult['id']}/acknowledge/").status_code == 404
    with _schema(w):
        rita = w["users"]["rita"].id
        assert legal_portal_user_ids(w["child"], TODAY) == {rita}
        assert legal_portal_user_ids(uuid.uuid4(), TODAY) == set()
        links = GuardianshipLink.objects.filter(guardian_id=w["mother"])
        links.update(is_legal_guardian=False)
        assert legal_portal_user_ids(w["child"], TODAY) == set()
    assert _get(w, child).status_code == 404
    with _schema(w):
        links.update(is_legal_guardian=True, access_restricted=True, restriction_document_id=uuid.uuid4())
    assert _get(w, child).status_code == 404


def test_avisos_nao_levam_o_teor(w: dict[str, Any]) -> None:
    item = _register(w)
    _publish(w, item)
    _call(w, "post", f"/occurrences/{item['id']}/cancel/", {"reason": REASON})
    with _schema(w):
        EmailDelivery.objects.all().delete()
        handlers.occurrence_published(OutboxEvent.objects.get(event_type="OccurrencePublished"))
        handlers.occurrence_cancelled(OutboxEvent.objects.get(event_type="OccurrenceCancelled"))
        sent = list(EmailDelivery.objects.order_by("created_at"))
        assert [m.user_id for m in sent] == [w["users"]["rita"].id] * 2
        assert {m.category for m in sent} == {"occurrences"} and "ciente" in sent[0].body
        assert not any(x in m.body for m in sent for x in (MESSAGE, SECRET, REASON, "Conflito"))
        lost = OutboxEvent.objects.get(event_type="OccurrencePublished")
        lost.payload = {**lost.payload, "student_id": str(uuid.uuid4())}
        handlers.occurrence_published(lost)
        assert EmailDelivery.objects.count() == 2


def test_tipos(w: dict[str, Any]) -> None:
    _as(w, "director")
    body = {"name": "Atraso", "severity": "light"}
    created = _call(w, "post", "/occurrence-types/", body)
    assert created.status_code == 201
    assert "name" in _call(w, "post", "/occurrence-types/", body | {"name": " atraso "}).json()["errors"]
    item = _register(w, "director")
    path = f"/occurrence-types/{w['type']}/"
    off = {"name": "Conflito entre alunos", "severity": "serious", "is_active": False}
    assert _call(w, "put", path, off).json()["is_active"] is False
    assert _call(w, "put", f"/occurrence-types/{uuid.uuid4()}/", off).status_code == 404
    assert "type_id" in _call(w, "post", "/occurrences/", _body(w)).json()["errors"]
    # Quem já usava o tipo desativado continua podendo corrigir o relato.
    kept = _call(w, "put", f"/occurrences/{item['id']}/", _body(w))
    assert (kept.status_code, kept.json()["severity"]) == (200, "serious")
    assert [x["name"] for x in _get(_as(w, "teacher"), "/occurrence-types/").json()] == [
        "Atraso", "Conflito entre alunos",
    ]  # fmt: skip


def test_relatorio_e_eliminacao_dos_dados(w: dict[str, Any]) -> None:
    item = _register(w)
    _publish(w, item)
    _register(w)
    with _schema(w):
        from apps.pedagogical.personal_data import PedagogicalData

        subject = data_subject(Student.objects.get(id=w["child"]).person_id)
        assert subject is not None
        source = PedagogicalData()
        [section] = source.collect(subject)
        assert len(section.rows) == 1 and MESSAGE in str(section.rows) and "Bento" not in str(section.rows)
        assert len(source.review_notes(subject)) == 1
        assert source.erase(subject, "pedido").removed
        assert not Occurrence.objects.filter(description__contains="Bento").exists()
        assert not Occurrence.objects.filter(family_message=MESSAGE).exists()
        nobody = personal_data.DataSubject(person_id=uuid.uuid4())
        assert (source.collect(nobody), source.review_notes(nobody)) == ([], [])
        assert source.erase(nobody, "").removed == []
        stranger = personal_data.DataSubject(person_id=uuid.uuid4(), student_id=uuid.uuid4())
        assert source.erase(stranger, "").removed == []
