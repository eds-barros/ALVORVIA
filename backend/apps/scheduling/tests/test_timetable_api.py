"""Quadro de horários: montagem, conflitos, vigência e consultas (RF-ACA-012, RN-ACA-011, ADR-0056)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.academic.tests.test_diary_api import END, START, school, world  # noqa: F401
from apps.audit.models import AuditEntry
from apps.curriculum import class_services
from apps.curriculum.models import ClassGroup, Room, Section, TeachingAssignment
from apps.enrollment.tests.test_enrollment_api import _member, _session
from apps.institution.models import AcademicPeriod
from apps.people.models import GuardianshipLink, Person
from apps.scheduling.models import Timetable

pytestmark = pytest.mark.postgres

BASE = "/api/v1/scheduling"
TODAY = timezone.localdate()
NEXT = TODAY + timedelta(days=10)
SLOTS = [{"start_time": "07:30", "end_time": "08:20"}, {"start_time": "08:20", "end_time": "09:10"}]


@pytest.fixture
def w(api: Any, school: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    """1º A e 1º B; Ana leciona Matemática nos dois. Sala 1 é a padrão do 1º A; a quadra é comum."""
    tenant = school["tenant"]
    users = {
        "secretary": _member(tenant, make_member, "secretary"),
        "north": _member(tenant, make_member, "secretary", school["other"]),
        "counselor": _member(tenant, make_member, "counselor"),
        "rita": _member(tenant, make_member, "guardian"),
        "teacher": school["teacher_user"],
    }
    with schema_context(tenant.schema_name):
        Person.objects.filter(id=school["mother"]).update(user_id=users["rita"].id)
        room = Room.objects.create(unit_id=school["unit"], code="S1", name="Sala 1", capacity=30)
        court = Room.objects.create(unit_id=school["unit"], code="Q1", name="Quadra", capacity=60)
        ClassGroup.objects.filter(id=school["group"]).update(default_room=room)
        first = ClassGroup.objects.get(id=school["group"])
        second = class_services.create_class_group(
            class_services.ClassGroupInput(
                unit_id=school["unit"], academic_period_id=school["period"], level_id=first.level_id,
                name="1º B", shift="morning", capacity=5,
            ),
            actor_id=uuid.uuid4(),
        )  # fmt: skip
        sections = {
            x.component.subject.code: x.id
            for x in Section.objects.filter(class_group=second).select_related("component__subject")
        }
        TeachingAssignment.objects.create(section_id=sections["MAT"], teacher_id=school["teacher"], valid_from=START)
    return {
        **school, "api": api, "users": users, "tokens": {}, "room": str(room.id), "court": str(court.id),
        "group_b": second.id, "math_b": sections["MAT"], "port_b": sections["POR"],
    }  # fmt: skip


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


def _code(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["code"]


def _bell(w: dict[str, Any], name: str = "Manhã", **extra: Any) -> dict[str, Any]:
    body = {"unit_id": str(w["unit"]), "name": name, "slots": SLOTS, **extra}
    response = _call(w, "post", "/bell-schedules/", body)
    assert response.status_code == 201, response.json()
    return dict(response.json())


def _draft(w: dict[str, Any], bell: dict[str, Any], group: str = "group", start: date = TODAY) -> dict[str, Any]:
    body = {"owner_id": str(w[group]), "bell_schedule_id": bell["id"], "valid_from": str(start)}
    response = _call(w, "post", "/timetables/", body)
    assert response.status_code == 201, response.json()
    return dict(response.json())


def _cell(w: dict[str, Any], item: dict[str, Any], weekday: int, slot: int, *lessons: Any) -> Any:
    rows = [{"section_id": str(w[x]), "room_id": room} for x, room in lessons]
    slot_id = item["bell_schedule"]["slots"][slot]["id"]
    return _call(
        w, "put", f"/timetables/{item['id']}/cells/", {"weekday": weekday, "slot_id": slot_id, "lessons": rows}
    )


def _publish(w: dict[str, Any], item: dict[str, Any]) -> Any:
    return _call(w, "post", f"/timetables/{item['id']}/publish/")


def _published(w: dict[str, Any], bell: dict[str, Any], *cells: Any, **extra: Any) -> dict[str, Any]:
    item = _draft(w, bell, **extra)
    for weekday, slot, *lessons in cells:
        assert _cell(w, item, weekday, slot, *lessons).status_code == 200
    response = _publish(w, item)
    assert response.status_code == 200, response.json()
    return dict(response.json())


def test_monta_publica_e_troca_de_versao(w: dict[str, Any]) -> None:
    _as(w, "secretary")
    bell = _bell(w)
    item = _draft(w, bell)
    assert _code(_publish(w, item)) == (422, "timetable_empty")
    again = {"owner_id": str(w["group"]), "bell_schedule_id": bell["id"]}
    assert _code(_call(w, "post", "/timetables/", again)) == (409, "timetable_draft_exists")
    saved = _cell(w, item, 1, 0, ("math", None)).json()
    assert [(e["weekday"], e["section_id"]) for e in saved["entries"]] == [(1, str(w["math"]))]
    published = _publish(w, item).json()
    assert (published["status"], published["is_current"], published["conflicts"]) == ("published", True, [])
    # Publicado não muda: a alteração é uma versão nova, que começa com as mesmas aulas.
    assert _code(_cell(w, item, 1, 0)) == (409, "timetable_already_published")
    assert _code(_call(w, "delete", f"/timetables/{item['id']}/")) == (409, "timetable_already_published")
    newer = _draft(w, bell, start=NEXT)
    assert len(newer["entries"]) == 1
    _cell(w, newer, 2, 1, ("port", None))
    assert _publish(w, newer).status_code == 200
    detail = _get(w, f"/classes/{w['group']}/").json()
    assert [(v["status"], v["valid_from"], v["valid_until"], v["is_current"]) for v in detail["versions"]] == [
        ("published", str(NEXT), None, False),
        ("published", str(TODAY), str(NEXT - timedelta(days=1)), True),
    ]
    # Começar antes das duas substitui o que ainda viria.
    third = _published(w, bell, start=TODAY)
    with schema_context(w["tenant"].schema_name):
        states = dict(Timetable.objects.values_list("id", "status"))
        assert sorted(states.values()) == ["published", "replaced", "replaced"]
        assert states[uuid.UUID(third["id"])] == "published"
        assert AuditEntry.objects.filter(entity_type="scheduling.Timetable").count() >= 7
    [row, _] = _get(w, "/classes/").json()
    assert (row["name"], row["current_from"], row["next_from"], row["has_draft"]) == ("1º A", str(TODAY), None, False)


def test_professor_nao_da_duas_aulas_ao_mesmo_tempo(w: dict[str, Any]) -> None:
    _as(w, "secretary")
    bell = _bell(w)
    _published(w, bell, (1, 0, ("math", None)))
    # Horários de outro conjunto também conflitam: o que vale é a hora.
    other = _bell(w, "Integral", slots=[{"start_time": "08:00", "end_time": "09:00"}])
    item = _draft(w, other, "group_b")
    found = _cell(w, item, 1, 0, ("math_b", None)).json()["conflicts"]
    assert [(c["kind"], c["resource_name"], c["other_class"], c["other_start_time"]) for c in found] == [
        ("teacher", "Ana Docente", "1º A", "07:30")
    ]
    assert _code(_publish(w, item)) == (409, "timetable_conflict")
    # Com a professora fora da turma antes do início, não há conflito.
    with schema_context(w["tenant"].schema_name):
        TeachingAssignment.objects.filter(section_id=w["math"]).update(valid_until=NEXT)
    later = _call(w, "patch", f"/timetables/{item['id']}/", {"valid_from": str(NEXT + timedelta(days=1))})
    assert later.json()["conflicts"] == []
    assert _publish(w, item).status_code == 200
    # Uma alocação feita depois da publicação cria o conflito, e a lista mostra.
    assert [x["conflicts"] for x in _get(w, "/classes/").json()] == [0, 0]
    with schema_context(w["tenant"].schema_name):
        TeachingAssignment.objects.filter(section_id=w["math"]).update(valid_until=None)
    assert [x["conflicts"] for x in _get(w, "/classes/").json()] == [1, 1]


def test_sala_nao_recebe_duas_turmas_e_turma_dividida(w: dict[str, Any]) -> None:
    _as(w, "secretary")
    bell = _bell(w)
    _published(w, bell, (2, 0, ("port", None)))
    item = _draft(w, bell, "group_b")
    [conflict] = _cell(w, item, 2, 0, ("port_b", w["room"])).json()["conflicts"]
    assert (conflict["kind"], conflict["resource_name"]) == ("room", "Sala 1")
    # Dividida em duas disciplinas, a turma pode usar uma sala só; a sala de outra turma, não.
    split = _cell(w, item, 2, 0, ("port_b", w["court"]), ("math_b", w["court"])).json()
    assert (len(split["entries"]), split["conflicts"]) == (2, [])
    assert _cell(w, item, 2, 0, ("port_b", None), ("port_b", None)).status_code == 422
    # A mesma professora nas duas partes da turma é conflito.
    with schema_context(w["tenant"].schema_name):
        TeachingAssignment.objects.create(section_id=w["port_b"], teacher_id=w["teacher"], valid_from=START)
    [same] = _get(w, f"/timetables/{item['id']}/").json()["conflicts"]
    assert (same["other_class"], len(same["entry_ids"])) == ("esta turma", 2)


def test_validacoes_da_aula_e_da_vigencia(w: dict[str, Any]) -> None:
    _as(w, "secretary")
    bell = _bell(w)
    item = _draft(w, bell)
    assert _code(_cell(w, item, 1, 0, ("math_b", None))) == (422, "section_not_in_class")
    assert _cell(w, item, 6, 0, ("math", None)).status_code == 422  # sem sábado
    assert _code(_cell(w, item, 1, 0, ("math", str(uuid.uuid4())))) == (422, "room_unavailable")
    path = f"/timetables/{item['id']}/"
    assert _code(_call(w, "patch", path, {"valid_from": str(END + timedelta(days=1))})) == (422, "outside_period")
    assert _call(w, "delete", path).status_code == 204
    assert _get(w, path).status_code == 404
    with schema_context(w["tenant"].schema_name):
        AcademicPeriod.objects.filter(id=w["period"]).update(status="closed")
    body = {"owner_id": str(w["group"]), "bell_schedule_id": bell["id"]}
    assert _code(_call(w, "post", "/timetables/", body)) == (422, "period_closed")


def test_conjunto_de_horarios(w: dict[str, Any]) -> None:
    _as(w, "secretary")
    bell = _bell(w)
    path = f"/bell-schedules/{bell['id']}/"
    slots = bell["slots"]
    same = {"unit_id": str(w["unit"]), "name": "manhã", "slots": SLOTS}
    assert _code(_call(w, "post", "/bell-schedules/", same)) == (409, "bell_schedule_exists")
    overlap = [SLOTS[0], {"start_time": "08:00", "end_time": "09:00"}]
    assert _call(w, "put", path, {"name": "Manhã", "slots": overlap}).status_code == 422
    item = _draft(w, bell)
    _cell(w, item, 1, 0, ("math", None))
    assert _code(_call(w, "put", path, {"name": "Manhã", "slots": slots[1:]})) == (409, "slot_in_use")
    # Enquanto só há rascunho, o horário pode mudar e a aula acompanha.
    moved = [{**slots[0], "start_time": "07:20"}, slots[1]]
    assert _call(w, "put", path, {"name": "Manhã", "slots": moved}).json()["slots"][0]["start_time"] == "07:20"
    _publish(w, item)
    assert _code(_call(w, "put", path, {"name": "Manhã", "slots": slots})) == (409, "bell_schedule_in_use")
    renamed = _call(w, "put", path, {"name": "Matutino", "slots": moved}).json()
    assert (renamed["name"], renamed["is_locked"], renamed["timetable_count"]) == ("Matutino", True, 1)
    assert _code(_call(w, "delete", path)) == (409, "bell_schedule_in_use")
    unused = _bell(w, "Tarde")
    assert _call(w, "delete", f"/bell-schedules/{unused['id']}/").status_code == 204


def test_escopo_da_unidade_e_do_perfil(w: dict[str, Any]) -> None:
    _as(w, "secretary")
    bell = _bell(w)
    item = _published(w, bell, (1, 0, ("math", None)))
    _as(w, "north")
    assert (_get(w, "/classes/").json(), _get(w, "/bell-schedules/").json()) == ([], [])
    assert _get(w, f"/classes/{w['group']}/").status_code == 404
    assert _get(w, f"/timetables/{item['id']}/").status_code == 404
    assert _get(w, f"/week/?teacher_id={w['teacher']}").json() == {"teachers": [], "rooms": [], "lessons": []}
    assert (
        _call(w, "post", "/bell-schedules/", {"unit_id": str(w["unit"]), "name": "X", "slots": SLOTS}).status_code
        == 404
    )
    body = {"owner_id": str(w["group"]), "bell_schedule_id": bell["id"]}
    assert _call(w, "post", "/timetables/", body).status_code == 404
    # A Orientação consulta, mas não monta.
    _as(w, "counselor")
    assert _get(w, f"/timetables/{item['id']}/").status_code == 200
    assert _call(w, "post", "/timetables/", body).status_code == 403
    _as(w, "teacher")
    assert _get(w, "/classes/").status_code == 403


def test_horario_do_professor_do_aluno_e_da_sala(w: dict[str, Any]) -> None:
    _as(w, "secretary")
    bell = _bell(w, has_saturday=True)
    day = min(TODAY.isoweekday(), 6)
    item = _draft(w, bell)
    _cell(w, item, day, 0, ("math", None))
    _cell(w, item, day, 1, ("port", w["court"]))
    portal = f"/portal/students/{w['child']}/"
    assert _get(_as(w, "rita"), portal).json() == []  # rascunho não aparece
    _publish(_as(w, "secretary"), item)
    week = _get(w, f"/week/?room_id={w['court']}").json()
    assert [x["name"] for x in week["teachers"]] == ["Ana Docente"]
    assert [x["name"] for x in week["rooms"]] == ["Quadra", "Sala 1"]
    assert [x["subject_name"] for x in week["lessons"]] == ["Português"]
    [mine] = _get(w, f"/week/?teacher_id={w['teacher']}").json()["lessons"]
    assert (mine["class_group_name"], mine["room_name"], mine["start_time"]) == ("1º A", "Sala 1", "07:30")

    [lesson] = _get(_as(w, "teacher"), "/my-week/").json()
    assert (lesson["subject_name"], lesson["is_today"]) == ("Matemática", TODAY.isoweekday() <= 6)
    rows = _get(_as(w, "rita"), portal).json()
    assert [(x["subject_name"], x["room_name"], x["starts_on"]) for x in rows] == [
        ("Matemática", "Sala 1", None), ("Português", "Quadra", None),
    ]  # fmt: skip
    assert "teacher_names" not in rows[0]
    assert _get(w, f"/portal/students/{w['adult']}/").status_code == 404
    # Dia sem aula no calendário: a aula continua na semana, mas não acontece hoje.
    with schema_context(w["tenant"].schema_name):
        AcademicPeriod.objects.filter(id=w["period"]).update(school_weekdays=[TODAY.isoweekday() % 7 + 1])
        GuardianshipLink.objects.filter(guardian_id=w["mother"]).update(
            access_restricted=True, restriction_document_id=uuid.uuid4()
        )
    assert _get(_as(w, "teacher"), "/my-week/").json()[0]["is_today"] is False
    assert _get(_as(w, "rita"), portal).status_code == 404


def test_quadro_futuro_mostra_a_data_e_consultas_nao_crescem(w: dict[str, Any], count_queries: Any) -> None:
    _as(w, "secretary")
    bell = _bell(w)
    _published(w, bell, (1, 0, ("math", None)), start=NEXT)
    [lesson] = _get(_as(w, "teacher"), "/my-week/").json()
    assert (lesson["starts_on"], lesson["is_today"]) == (str(NEXT), False)
    _as(w, "secretary")
    _get(w, "/classes/")
    before = count_queries(lambda: _get(w, "/classes/"))
    _published(w, bell, (1, 1, ("math_b", None)), (2, 1, ("port_b", None)), group="group_b")
    assert count_queries(lambda: _get(w, "/classes/")) <= before
