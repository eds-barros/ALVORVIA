"""Portal: HU-POR-001 (somente filhos vinculados; outro aluno por ID retorna 404), RN-CAD-005, RF-PLT-004."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.access.services import assign_role
from apps.institution import services as institution
from apps.people import services as people
from apps.people.models import GuardianshipLink, Person
from conftest import DEFAULT_PASSWORD, tenant_host

pytestmark = pytest.mark.postgres

BASE = "/api/v1/portal"
ACTOR = uuid.uuid4()


def _login(api: Any, tenant: Any, user: Any) -> str:
    host = tenant_host(tenant)
    api.credentials()
    body = api.post(
        "/api/v1/auth/login/", {"login": user.email, "password": DEFAULT_PASSWORD}, format="json", HTTP_HOST=host
    ).json()
    assert body["status"] == "authenticated", body
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    return host


def _student(unit_id: uuid.UUID, name: str, birth: date) -> Any:
    person = people.create_person(people.PersonInput(full_name=name, birth_date=birth), confirm_duplicate=True)
    return people.create_student(person.id, people.StudentInput(unit_id=unit_id))


@pytest.fixture
def family(tenants: list[Any], make_member: Any) -> dict[str, Any]:
    from apps.platform.services.catalog import set_tenant_module

    tenant = tenants[0]
    set_tenant_module(tenant, "portal", enabled=True, reason="teste")
    guardian_user = make_member(tenant, roles=())
    adult_user = make_member(tenant, roles=())
    with schema_context(tenant.schema_name):
        assign_role(user_id=guardian_user.id, role_code="guardian", unit_id=None, actor_id=None)
        assign_role(user_id=adult_user.id, role_code="student", unit_id=None, actor_id=None)
        unit = institution.create_unit(
            institution.UnitInput(code="SEDE", name="Sede", kind="school", offers_basic=True), actor_id=ACTOR
        )
        joao = _student(unit.id, "João Silva", date(2015, 3, 1))
        ana = _student(unit.id, "Ana Silva", date(2017, 5, 2))
        other = _student(unit.id, "Carlos Souza", date(2016, 1, 1))
        restricted = _student(unit.id, "Bia Silva", date(2018, 1, 1))
        expired = _student(unit.id, "Davi Silva", date(2014, 1, 1))
        adult = _student(unit.id, "Eva Adulta", date(1990, 1, 1))
        Person.objects.filter(id=adult.person_id).update(user_id=adult_user.id)
        guardian = people.create_person(people.PersonInput(full_name="Maria Silva"), confirm_duplicate=True)
        Person.objects.filter(id=guardian.id).update(user_id=guardian_user.id)
        people.link_guardian(joao.id, guardian.id, people.LinkInput(relationship="mother", is_financial=True))
        people.link_guardian(ana.id, guardian.id, people.LinkInput(relationship="mother"))
        people.link_guardian(restricted.id, guardian.id, people.LinkInput(relationship="mother"))
        GuardianshipLink.objects.filter(student=restricted).update(
            access_restricted=True, restriction_reason="Decisão judicial", restriction_document_id=uuid.uuid4()
        )
        past = timezone.localdate() - timedelta(days=10)
        people.link_guardian(
            expired.id,
            guardian.id,
            people.LinkInput(relationship="mother", valid_from=past - timedelta(days=30), valid_until=past),
        )
    return {
        "guardian": guardian_user,
        "adult": adult_user,
        "joao": joao.id,
        "ana": ana.id,
        "other": other.id,
        "restricted": restricted.id,
        "expired": expired.id,
        "adult_student": adult.id,
    }


def test_guardian_sees_only_linked_children(api: Any, tenants: list[Any], family: dict[str, Any]) -> None:
    host = _login(api, tenants[0], family["guardian"])
    context = api.get(f"{BASE}/context/", HTTP_HOST=host)
    assert context.headers["Cache-Control"] == "no-store"
    body = context.json()
    assert [s["name"] for s in body["students"]] == ["Ana Silva", "João Silva"]
    joao = next(s for s in body["students"] if s["name"] == "João Silva")
    assert (joao["relationship"], joao["is_financial"], joao["unit_name"]) == ("mother", True, "Sede")
    assert body["institutions"] == [
        {"name": tenants[0].display_name, "domain": tenant_host(tenants[0]), "current": True}
    ]

    assert api.get(f"{BASE}/students/{family['ana']}/", HTTP_HOST=host).json()["name"] == "Ana Silva"
    for key in ("other", "restricted", "expired"):
        missing = api.get(f"{BASE}/students/{family[key]}/", HTTP_HOST=host)
        assert missing.status_code == 404, key
        assert missing.json()["code"] == "student_not_found"


def test_adult_student_sees_self(api: Any, tenants: list[Any], family: dict[str, Any]) -> None:
    host = _login(api, tenants[0], family["adult"])
    students = api.get(f"{BASE}/context/", HTTP_HOST=host).json()["students"]
    assert [(s["name"], s["relationship"]) for s in students] == [("Eva Adulta", "self")]


def test_portal_module_required(api: Any, tenants: list[Any], family: dict[str, Any]) -> None:
    from apps.platform.services.catalog import set_tenant_module

    set_tenant_module(tenants[0], "portal", enabled=False, reason="teste")
    host = _login(api, tenants[0], family["guardian"])
    blocked = api.get(f"{BASE}/context/", HTTP_HOST=host)
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "module_not_enabled"
