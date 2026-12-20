"""Turmas, turmas-disciplina e alocação docente: HU-CAD-007, RN-ACA-006, RN-MAT-001, escopo por unidade."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.access.services import assign_role
from apps.audit.models import AuditEntry
from apps.curriculum import services
from apps.curriculum.models import ClassGroup, Section
from apps.institution import services as institution
from apps.people import services as people
from apps.people.models import Person
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres

BASE = "/api/v1/curriculum"
ACTOR = uuid.uuid4()
YEAR = timezone.localdate().year


def _session(api: Any, tenant: Any, user: Any) -> str:
    api.credentials()
    secret = enable_mfa(user)
    host = tenant_host(tenant)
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
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    return host


def _member(tenant: Any, make_member: Any, role: str, unit_id: uuid.UUID | None = None) -> Any:
    user = make_member(tenant, roles=())
    with schema_context(tenant.schema_name):
        assign_role(user_id=user.id, role_code=role, unit_id=unit_id, actor_id=None)
    return user


@dataclass
class World:
    unit_id: uuid.UUID
    period_id: uuid.UUID
    level_id: uuid.UUID
    room_id: uuid.UUID
    teacher_id: uuid.UUID
    other_teacher_id: uuid.UUID
    college_id: uuid.UUID
    semester_id: uuid.UUID
    higher_component_id: uuid.UUID
    basic_component_id: uuid.UUID


def _teacher(name: str) -> uuid.UUID:
    person = people.create_person(people.PersonInput(full_name=name), confirm_duplicate=True)
    return people.create_teacher(person.id, people.TeacherInput(highest_degree="master", regime="full_time")).id


def _curriculum(program_id: uuid.UUID, subject_ids: list[uuid.UUID], *, higher: bool) -> tuple[Any, list[Any]]:
    curriculum = services.create_curriculum(
        program_id, services.CurriculumInput(code="M1", valid_from_year=YEAR), actor_id=ACTOR
    )
    level = services.add_level(curriculum.id, services.LevelInput(sequence=1, name="1º"), actor_id=ACTOR)
    components = [
        services.add_component(
            curriculum.id,
            services.ComponentInput(
                subject_id=subject_id,
                level_id=level.id,
                workload_hours=Decimal("80"),
                credits=Decimal("4") if higher else None,
            ),
            actor_id=ACTOR,
        )
        for subject_id in subject_ids
    ]
    services.activate_curriculum(curriculum.id, actor_id=ACTOR)
    return level, components


@pytest.fixture
def world(tenants: list[Any]) -> World:
    with schema_context(tenants[0].schema_name):
        unit = institution.create_unit(
            institution.UnitInput(code="SEDE", name="Sede", kind="school", offers_basic=True), actor_id=ACTOR
        )
        college = institution.create_unit(
            institution.UnitInput(code="FAC", name="Faculdade", kind="campus", offers_basic=False, offers_higher=True),
            actor_id=ACTOR,
        )
        period = institution.create_period(
            institution.PeriodInput(
                unit_id=unit.id, education_level="basic", kind="annual", name=f"Ano letivo {YEAR}",
                year=YEAR, start_date=date(YEAR, 1, 1), end_date=date(YEAR, 12, 31),
            ),
            actor_id=ACTOR,
        )  # fmt: skip
        semester = institution.create_period(
            institution.PeriodInput(
                unit_id=college.id, education_level="higher", kind="semester", name=f"{YEAR}.2",
                year=YEAR, start_date=date(YEAR, 7, 1), end_date=date(YEAR, 12, 31), sequence=2,
            ),
            actor_id=ACTOR,
        )  # fmt: skip
        math = services.create_subject(services.SubjectInput(code="MAT", name="Matemática"), actor_id=ACTOR)
        port = services.create_subject(services.SubjectInput(code="POR", name="Português"), actor_id=ACTOR)
        basic = services.create_program(
            services.ProgramInput(code="EF1", name="Fundamental", education_level="basic", stage="elementary_early"),
            actor_id=ACTOR,
        )
        services.set_program_units(basic.id, [unit.id], actor_id=ACTOR)
        level, basic_components = _curriculum(basic.id, [math.id, port.id], higher=False)
        higher = services.create_program(
            services.ProgramInput(code="ADM", name="Administração", education_level="higher", degree_type="bachelor"),
            actor_id=ACTOR,
        )
        services.set_program_units(higher.id, [college.id], actor_id=ACTOR)
        _, higher_components = _curriculum(higher.id, [math.id], higher=True)
        room = services.create_room(
            services.RoomInput(unit_id=unit.id, code="S01", name="Sala 1", capacity=30), actor_id=ACTOR
        )
        return World(
            unit_id=unit.id,
            period_id=period.id,
            level_id=level.id,
            room_id=room.id,
            teacher_id=_teacher("Ana Professora"),
            other_teacher_id=_teacher("Bruno Professor"),
            college_id=college.id,
            semester_id=semester.id,
            higher_component_id=higher_components[0].id,
            basic_component_id=basic_components[0].id,
        )


@pytest.fixture
def secretary(tenants: list[Any], make_member: Any, api: Any) -> str:
    return _session(api, tenants[0], _member(tenants[0], make_member, "secretary"))


def _post(api: Any, host: str, path: str, body: dict[str, Any] | None = None) -> Any:
    return api.post(f"{BASE}{path}", body or {}, format="json", HTTP_HOST=host)


def _put(api: Any, host: str, path: str, body: dict[str, Any]) -> Any:
    return api.put(f"{BASE}{path}", body, format="json", HTTP_HOST=host)


def _group(api: Any, host: str, w: World, **extra: Any) -> Any:
    body = {
        "unit_id": str(w.unit_id), "academic_period_id": str(w.period_id), "level_id": str(w.level_id),
        "name": "5º A", "shift": "morning", "capacity": 25, "default_room_id": str(w.room_id),
    }  # fmt: skip
    return _post(api, host, "/class-groups/", {**body, **extra})


# ------------------------------------------------------------------ turmas


def test_class_group_generates_sections_and_lifecycle(api: Any, secretary: str, world: World) -> None:
    created = _group(api, secretary, world)
    assert created.status_code == 201, created.json()
    group = created.json()
    assert group["period_name"] == f"Ano letivo {YEAR}"
    assert group["program_name"] == "Fundamental"
    assert sorted(s["code"] for s in group["sections"]) == ["5A-MAT", "5A-POR"]
    assert all(s["effective_capacity"] == 25 and s["room_code"] == "S01" for s in group["sections"])
    listed = api.get(f"{BASE}/class-groups/?unit_id={world.unit_id}", HTTP_HOST=secretary).json()
    assert [(g["name"], g["sections_total"]) for g in listed] == [("5º A", 2)]

    duplicate = _group(api, secretary, world, name="5º a")
    assert duplicate.status_code == 409
    too_big = _group(api, secretary, world, name="5º B", capacity=40)
    assert too_big.status_code == 422
    assert too_big.json()["code"] == "capacity_exceeds_room"

    updated = _put(
        api, secretary, f"/class-groups/{group['id']}/",
        {"name": "5º A", "shift": "afternoon", "capacity": 28, "default_room_id": str(world.room_id)},
    )  # fmt: skip
    assert updated.status_code == 200
    assert {s["shift"] for s in updated.json()["sections"]} == {"afternoon"}

    opened = _post(api, secretary, f"/class-groups/{group['id']}/status/", {"status": "open"})
    assert opened.json()["status"] == "open"
    assert {s["status"] for s in opened.json()["sections"]} == {"open"}
    blocked = api.delete(f"{BASE}/class-groups/{group['id']}/", HTTP_HOST=secretary)
    assert blocked.status_code == 409
    room_delete = api.delete(f"{BASE}/rooms/{world.room_id}/", HTTP_HOST=secretary)
    assert room_delete.status_code == 409
    assert room_delete.json()["code"] == "room_in_use"


def test_class_group_validation(api: Any, secretary: str, world: World) -> None:
    wrong_period = _group(api, secretary, world, academic_period_id=str(world.semester_id))
    assert wrong_period.status_code == 422
    unknown_level = _group(api, secretary, world, level_id=str(uuid.uuid4()))
    assert "level_id" in unknown_level.json()["errors"]
    bad_shift = _group(api, secretary, world, shift="dawn")
    assert bad_shift.status_code == 400


def test_delete_planned_group_removes_sections(tenants: list[Any], api: Any, secretary: str, world: World) -> None:
    group = _group(api, secretary, world).json()
    assert api.delete(f"{BASE}/class-groups/{group['id']}/", HTTP_HOST=secretary).status_code == 204
    with schema_context(tenants[0].schema_name):
        assert not ClassGroup.objects.filter(id=group["id"]).exists()
        assert not Section.objects.filter(class_group_id=group["id"]).exists()
        assert AuditEntry.objects.filter(entity_type="curriculum.ClassGroup", action="delete").exists()
    assert api.get(f"{BASE}/class-groups/{group['id']}/", HTTP_HOST=secretary).status_code == 404


# ------------------------------------------------------------------ ofertas do superior


def test_higher_sections(api: Any, secretary: str, world: World) -> None:
    body = {
        "unit_id": str(world.college_id), "academic_period_id": str(world.semester_id),
        "component_id": str(world.higher_component_id), "code": "adm-mat-t01", "capacity": 50, "shift": "evening",
    }  # fmt: skip
    created = _post(api, secretary, "/sections/", body)
    assert created.status_code == 201, created.json()
    section = created.json()
    assert section["code"] == "ADM-MAT-T01"
    assert section["class_group_id"] is None
    assert section["effective_capacity"] == 50
    duplicate = _post(api, secretary, "/sections/", body)
    assert duplicate.status_code == 409
    basic = _post(
        api, secretary, "/sections/",
        {**body, "unit_id": str(world.unit_id), "academic_period_id": str(world.period_id),
         "component_id": str(world.basic_component_id), "code": "X1"},
    )  # fmt: skip
    assert basic.status_code == 422
    standalone = api.get(f"{BASE}/sections/?standalone=true", HTTP_HOST=secretary).json()
    assert [s["code"] for s in standalone] == ["ADM-MAT-T01"]
    edited = _put(
        api, secretary, f"/sections/{section['id']}/", {"code": "ADM-MAT-T02", "shift": "evening", "capacity": 45}
    )
    assert edited.json()["effective_capacity"] == 45
    assert api.delete(f"{BASE}/sections/{section['id']}/", HTTP_HOST=secretary).status_code == 204


def test_school_section_only_cancels(api: Any, secretary: str, world: World) -> None:
    group = _group(api, secretary, world).json()
    section_id = group["sections"][0]["id"]
    opened = _post(api, secretary, f"/sections/{section_id}/status/", {"status": "open"})
    assert opened.status_code == 409
    assert opened.json()["code"] == "section_follows_group"
    cancelled = _post(api, secretary, f"/sections/{section_id}/status/", {"status": "cancelled"})
    assert cancelled.json()["status"] == "cancelled"


# ------------------------------------------------------------------ alocação docente


def test_assignments_rules_and_teacher_scope(
    tenants: list[Any], make_member: Any, api: Any, secretary: str, world: World
) -> None:
    group = _group(api, secretary, world).json()
    section_id = group["sections"][0]["id"]
    path = f"/sections/{section_id}/assignments/"
    lead = _post(api, secretary, path, {"teacher_id": str(world.teacher_id)})
    assert lead.status_code == 201, lead.json()
    assignment = lead.json()["assignments"][0]
    assert assignment["teacher_name"] == "Ana Professora"
    assert assignment["valid_from"] == f"{YEAR}-01-01"

    again = _post(api, secretary, path, {"teacher_id": str(world.teacher_id), "role": "assistant"})
    assert again.json()["code"] == "assignment_conflict"
    second_lead = _post(api, secretary, path, {"teacher_id": str(world.other_teacher_id)})
    assert second_lead.json()["code"] == "lead_overlap"
    outside = _post(
        api, secretary, path, {"teacher_id": str(world.other_teacher_id), "valid_from": f"{YEAR + 1}-01-10"}
    )
    assert outside.json()["code"] == "assignment_outside_period"
    unknown = _post(api, secretary, path, {"teacher_id": str(uuid.uuid4()), "role": "assistant"})
    assert unknown.json()["code"] == "teacher_inactive"
    hours = _post(api, secretary, path, {"teacher_id": str(world.other_teacher_id), "weekly_hours": "61"})
    assert "weekly_hours" in hours.json()["errors"]

    ended = _put(
        api, secretary, f"/assignments/{assignment['id']}/",
        {"teacher_id": str(world.teacher_id), "valid_from": f"{YEAR}-01-01", "valid_until": f"{YEAR}-01-31"},
    )  # fmt: skip
    assert ended.status_code == 200, ended.json()
    substitute = _post(api, secretary, path, {"teacher_id": str(world.other_teacher_id), "valid_from": f"{YEAR}-02-01"})
    assert substitute.status_code == 201
    names = {a["teacher_name"] for a in substitute.json()["assignments"]}
    assert names == {"Ana Professora", "Bruno Professor"}

    # Professor vê só as turmas-disciplina com alocação vigente hoje (RN-ACA-006).
    teacher_user = _member(tenants[0], make_member, "teacher")
    with schema_context(tenants[0].schema_name):
        Person.objects.filter(teacher__id=world.other_teacher_id).update(user_id=teacher_user.id)
    host = _session(api, tenants[0], teacher_user)
    mine = api.get(f"{BASE}/my-sections/", HTTP_HOST=host).json()
    assert [s["id"] for s in mine] == [section_id]
    assert api.get(f"{BASE}/class-groups/", HTTP_HOST=host).status_code == 403

    host = _session(api, tenants[0], _member(tenants[0], make_member, "secretary"))
    removed = api.delete(f"{BASE}/assignments/{assignment['id']}/", HTTP_HOST=host)
    assert removed.status_code == 200
    assert len(removed.json()["assignments"]) == 1
    assert api.delete(f"{BASE}/assignments/{uuid.uuid4()}/", HTTP_HOST=host).status_code == 404


def test_unit_scope(tenants: list[Any], make_member: Any, api: Any, secretary: str, world: World) -> None:
    group = _group(api, secretary, world).json()
    host = _session(api, tenants[0], _member(tenants[0], make_member, "secretary", world.college_id))
    assert api.get(f"{BASE}/class-groups/", HTTP_HOST=host).json() == []
    assert api.get(f"{BASE}/class-groups/{group['id']}/", HTTP_HOST=host).status_code == 404
    denied = _group(api, host, world, name="5º Z")
    assert denied.status_code == 403
    assert denied.json()["code"] == "unit_out_of_scope"
    nobody = _session(api, tenants[0], _member(tenants[0], make_member, "teacher"))
    assert api.get(f"{BASE}/my-sections/", HTTP_HOST=nobody).json() == []


def test_offer_options(api: Any, secretary: str, world: World) -> None:
    basic = api.get(f"{BASE}/offer-options/?unit_id={world.unit_id}", HTTP_HOST=secretary).json()
    assert [p["name"] for p in basic["periods"]] == [f"Ano letivo {YEAR}"]
    assert [lv["id"] for lv in basic["levels"]] == [str(world.level_id)]
    assert basic["components"] == []
    assert basic["rooms"][0]["name"] == "S01 — Sala 1 (30 lugares)"
    assert [t["name"] for t in basic["teachers"]] == ["Ana Professora", "Bruno Professor"]
    college = api.get(f"{BASE}/offer-options/?unit_id={world.college_id}", HTTP_HOST=secretary).json()
    assert [c["id"] for c in college["components"]] == [str(world.higher_component_id)]
    assert college["levels"] == []
    assert api.get(f"{BASE}/offer-options/", HTTP_HOST=secretary).status_code == 404
