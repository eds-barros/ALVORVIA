"""API da estrutura acadêmica: HU-CAD-007, RF-CAD-013 a 015, ADR-0014, escopo por unidade e isolamento."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from django_tenants.utils import schema_context

from apps.access.services import assign_role
from apps.audit.models import AuditEntry
from apps.curriculum.models import Curriculum
from apps.institution import services as institution
from apps.institution.models import Unit
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres

BASE = "/api/v1/curriculum"


def _session(api: Any, tenant: Any, user: Any, secret: str | None = None) -> str:
    api.credentials()
    secret = secret or enable_mfa(user)
    host = tenant_host(tenant)
    body = api.post(
        "/api/v1/auth/login/", {"login": user.email, "password": DEFAULT_PASSWORD}, format="json", HTTP_HOST=host
    ).json()
    if body["status"] == "mfa_required":
        assert secret is not None
        body = api.post(
            "/api/v1/auth/mfa/verify/",
            {"preauth_token": body["preauth_token"], "code": next_totp(secret)},
            format="json",
            HTTP_HOST=host,
        ).json()
    assert body["status"] == "authenticated", body
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    return host


def _unit(tenant: Any, code: str, *, basic: bool = True, higher: bool = False) -> Unit:
    with schema_context(tenant.schema_name):
        data = institution.UnitInput(
            code=code, name=f"Unidade {code}", kind="school", offers_basic=basic, offers_higher=higher
        )
        return institution.create_unit(data, actor_id=uuid.uuid4())


def _member(tenant: Any, make_member: Any, role: str, unit: Unit | None = None) -> Any:
    user = make_member(tenant, roles=())
    with schema_context(tenant.schema_name):
        assign_role(user_id=user.id, role_code=role, unit_id=unit.id if unit else None, actor_id=None)
    return user


@pytest.fixture
def secretary(tenants: list[Any], make_member: Any, api: Any) -> str:
    return _session(api, tenants[0], _member(tenants[0], make_member, "secretary"))


def _post(api: Any, host: str, path: str, body: dict[str, Any] | None = None) -> Any:
    return api.post(f"{BASE}{path}", body or {}, format="json", HTTP_HOST=host)


def _put(api: Any, host: str, path: str, body: dict[str, Any]) -> Any:
    return api.put(f"{BASE}{path}", body, format="json", HTTP_HOST=host)


def _program(api: Any, host: str, **extra: Any) -> dict[str, Any]:
    body = {"code": "EF1", "name": "Ensino Fundamental I", "education_level": "basic", "stage": "elementary_early"}
    response = _post(api, host, "/programs/", {**body, **extra})
    assert response.status_code == 201, response.json()
    return dict(response.json())


def _subject(api: Any, host: str, code: str, name: str) -> str:
    response = _post(api, host, "/subjects/", {"code": code, "name": name})
    assert response.status_code == 201, response.json()
    return str(response.json()["id"])


# ------------------------------------------------------------------ cursos


def test_program_level_fields_and_code(api: Any, secretary: str) -> None:
    program = _program(api, secretary)
    assert program["degree_type"] == ""
    assert program["unit_ids"] == []
    missing = _post(api, secretary, "/programs/", {"code": "X", "name": "X", "education_level": "basic"})
    assert missing.status_code == 422
    assert "stage" in missing.json()["errors"]
    higher = _post(
        api, secretary, "/programs/",
        {"code": "ADM", "name": "Administração", "education_level": "higher", "degree_type": "bachelor",
         "stage": "high_school"},
    )  # fmt: skip
    assert higher.status_code == 201
    assert higher.json()["stage"] == ""
    duplicate = _post(
        api, secretary, "/programs/",
        {"code": "ef1", "name": "Outro", "education_level": "basic", "stage": "high_school"},
    )  # fmt: skip
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "program_code_conflict"


def test_program_units_require_level_and_scope(tenants: list[Any], make_member: Any, api: Any, secretary: str) -> None:
    north = _unit(tenants[0], "NORTE")
    college = _unit(tenants[0], "FAC", basic=False, higher=True)
    program = _program(api, secretary)
    wrong = _put(api, secretary, f"/programs/{program['id']}/units/", {"unit_ids": [str(college.id)]})
    assert wrong.status_code == 422
    assert wrong.json()["code"] == "unit_level_mismatch"
    ok = _put(api, secretary, f"/programs/{program['id']}/units/", {"unit_ids": [str(north.id)]})
    assert ok.status_code == 200
    assert ok.json()["unit_ids"] == [str(north.id)]
    listed = api.get(f"{BASE}/programs/?unit_id={north.id}", HTTP_HOST=secretary).json()
    assert [p["code"] for p in listed] == ["EF1"]

    south = _unit(tenants[0], "SUL")
    host = _session(api, tenants[0], _member(tenants[0], make_member, "secretary", south))
    denied = _put(api, host, f"/programs/{program['id']}/units/", {"unit_ids": []})
    assert denied.status_code == 403
    assert denied.json()["code"] == "unit_out_of_scope"
    added = _put(api, host, f"/programs/{program['id']}/units/", {"unit_ids": [str(north.id), str(south.id)]})
    assert added.status_code == 200
    assert api.get(f"{BASE}/programs/{program['id']}/", HTTP_HOST=host).status_code == 200


# ------------------------------------------------------------------ disciplinas


def test_subject_crud_and_in_use(api: Any, secretary: str) -> None:
    math = _subject(api, secretary, "MAT", "Matemática")
    updated = _put(
        api, secretary, f"/subjects/{math}/", {"code": "MAT", "name": "Matemática", "knowledge_area": "Exatas"}
    )
    assert updated.json()["knowledge_area"] == "Exatas"
    assert api.get(f"{BASE}/subjects/?q=exat", HTTP_HOST=secretary).json()[0]["id"] == math
    program = _program(api, secretary)
    curriculum = _post(
        api, secretary, "/curricula/", {"program_id": program["id"], "code": "EF1-2027", "valid_from_year": 2027}
    )
    _post(
        api,
        secretary,
        f"/curricula/{curriculum.json()['id']}/components/",
        {"subject_id": math, "workload_hours": "160"},
    )
    in_use = api.delete(f"{BASE}/subjects/{math}/", HTTP_HOST=secretary)
    assert in_use.status_code == 409
    assert in_use.json()["code"] == "subject_in_use"
    free = _subject(api, secretary, "ART", "Artes")
    assert api.delete(f"{BASE}/subjects/{free}/", HTTP_HOST=secretary).status_code == 204
    assert api.get(f"{BASE}/subjects/{free}/", HTTP_HOST=secretary).status_code == 404


# ------------------------------------------------------------------ matrizes


def test_curriculum_lifecycle_and_versions(tenants: list[Any], api: Any, secretary: str) -> None:
    program = _program(api, secretary)
    math = _subject(api, secretary, "MAT", "Matemática")
    port = _subject(api, secretary, "POR", "Língua Portuguesa")
    created = _post(
        api, secretary, "/curricula/", {"program_id": program["id"], "code": "EF1-2027", "valid_from_year": 2027}
    )
    assert created.status_code == 201
    cid = created.json()["id"]
    assert created.json()["version"] == 1
    assert created.json()["status"] == "draft"
    second_draft = _post(
        api, secretary, "/curricula/", {"program_id": program["id"], "code": "B", "valid_from_year": 2027}
    )
    assert second_draft.json()["code"] == "curriculum_draft_exists"

    early = _post(api, secretary, f"/curricula/{cid}/activate/")
    assert early.status_code == 422
    assert early.json()["code"] == "curriculum_incomplete"

    level = _post(api, secretary, f"/curricula/{cid}/levels/", {"sequence": 1, "name": "1º ano", "reference_age": 6})
    level_id = level.json()["levels"][0]["id"]
    dup = _post(api, secretary, f"/curricula/{cid}/levels/", {"sequence": 1, "name": "Outro"})
    assert dup.json()["code"] == "level_sequence_conflict"
    _post(api, secretary, f"/curricula/{cid}/levels/", {"sequence": 2, "name": "2º ano"})
    body = {"subject_id": math, "level_id": level_id, "workload_hours": "160"}
    _post(api, secretary, f"/curricula/{cid}/components/", body)
    again = _post(api, secretary, f"/curricula/{cid}/components/", body)
    assert again.json()["code"] == "component_subject_conflict"
    detail = _post(
        api,
        secretary,
        f"/curricula/{cid}/components/",
        {"subject_id": port, "level_id": level_id, "workload_hours": "200"},
    )
    assert "Níveis sem disciplina: 2º ano." in detail.json()["activation_issues"]
    empty_level = next(lv["id"] for lv in detail.json()["levels"] if lv["sequence"] == 2)
    assert api.delete(f"{BASE}/levels/{empty_level}/", HTTP_HOST=secretary).status_code == 200
    in_use = api.delete(f"{BASE}/levels/{level_id}/", HTTP_HOST=secretary)
    assert in_use.json()["code"] == "level_in_use"
    requisite = _post(
        api,
        secretary,
        f"/components/{detail.json()['components'][0]['id']}/requisites/",
        {"required_id": detail.json()["components"][1]["id"]},
    )
    assert requisite.json()["code"] == "requisite_not_allowed"

    active = _post(api, secretary, f"/curricula/{cid}/activate/")
    assert active.status_code == 200, active.json()
    assert active.json()["status"] == "active"
    assert active.json()["total_hours"] == "360.00"
    locked = _post(api, secretary, f"/curricula/{cid}/levels/", {"sequence": 3, "name": "3º ano"})
    assert locked.status_code == 409
    assert locked.json()["code"] == "curriculum_not_draft"
    assert api.delete(f"{BASE}/curricula/{cid}/", HTTP_HOST=secretary).status_code == 409

    copy = _post(api, secretary, f"/curricula/{cid}/new-version/")
    assert copy.status_code == 201
    assert copy.json()["version"] == 2
    assert copy.json()["status"] == "draft"
    assert len(copy.json()["components"]) == 2
    assert copy.json()["levels"][0]["id"] != level_id
    retired = _post(api, secretary, f"/curricula/{cid}/retire/")
    assert retired.json()["status"] == "retired"
    assert api.delete(f"{BASE}/curricula/{copy.json()['id']}/", HTTP_HOST=secretary).status_code == 204
    with schema_context(tenants[0].schema_name):
        assert Curriculum.objects.filter(program_id=program["id"]).count() == 1
        assert AuditEntry.objects.filter(entity_type="curriculum.Curriculum", entity_id=cid).count() >= 3


def test_higher_requisites_and_cycles(api: Any, secretary: str) -> None:
    program = _program(
        api, secretary, code="ADM", name="Administração", education_level="higher", degree_type="bachelor", stage=""
    )
    cid = _post(
        api, secretary, "/curricula/",
        {"program_id": program["id"], "code": "ADM-2027", "valid_from_year": 2027,
         "min_credits_per_period": 30, "max_credits_per_period": 12},
    )  # fmt: skip
    assert cid.json()["errors"]["max_credits_per_period"]
    cid = _post(
        api, secretary, "/curricula/", {"program_id": program["id"], "code": "ADM-2027", "valid_from_year": 2027}
    ).json()["id"]
    level = _post(api, secretary, f"/curricula/{cid}/levels/", {"sequence": 1, "name": "1º período"}).json()["levels"][
        0
    ]["id"]
    ids = []
    for code in ("ADM1", "ADM2", "ADM3"):
        subject = _subject(api, secretary, code, f"Disciplina {code}")
        detail = _post(
            api,
            secretary,
            f"/curricula/{cid}/components/",
            {"subject_id": subject, "level_id": level, "workload_hours": "60", "credits": "4"},
        )
        ids.append(next(c["id"] for c in detail.json()["components"] if c["subject"]["code"] == code))
    a, b, c = ids
    assert _post(api, secretary, f"/components/{b}/requisites/", {"required_id": a}).status_code == 201
    assert _post(api, secretary, f"/components/{c}/requisites/", {"required_id": b}).status_code == 201
    cycle = _post(api, secretary, f"/components/{a}/requisites/", {"required_id": c})
    assert cycle.json()["code"] == "requisite_cycle"
    self_req = _post(api, secretary, f"/components/{a}/requisites/", {"required_id": a})
    assert self_req.status_code == 422
    co = _post(api, secretary, f"/components/{a}/requisites/", {"required_id": c, "kind": "corequisite"})
    assert co.status_code == 201
    req_id = next(comp for comp in co.json()["components"] if comp["id"] == a)["requisites"][0]["id"]
    assert api.delete(f"{BASE}/requisites/{req_id}/", HTTP_HOST=secretary).status_code == 200
    optional = _subject(api, secretary, "OPT", "Optativa")
    no_credit = _post(
        api,
        secretary,
        f"/curricula/{cid}/components/",
        {"subject_id": optional, "workload_hours": "30", "kind": "optional"},
    )
    assert "No ensino superior, informe os créditos de todas as disciplinas." in no_credit.json()["activation_issues"]
    comp = next(x for x in no_credit.json()["components"] if x["subject"]["code"] == "OPT")
    fixed = _put(
        api,
        secretary,
        f"/components/{comp['id']}/",
        {"subject_id": optional, "workload_hours": "30", "credits": "2", "kind": "optional"},
    )
    assert fixed.json()["activation_issues"] == []
    activated = _post(api, secretary, f"/curricula/{cid}/activate/")
    assert activated.json()["total_hours"] == "180.00"


# ------------------------------------------------------------------ salas e permissões


def test_rooms_follow_unit_scope(tenants: list[Any], make_member: Any, api: Any, secretary: str) -> None:
    north = _unit(tenants[0], "NORTE")
    south = _unit(tenants[0], "SUL")
    body = {
        "unit_id": str(north.id),
        "code": "101",
        "name": "Sala 101",
        "capacity": 30,
        "resources": ["projetor", " projetor "],
    }
    room = _post(api, secretary, "/rooms/", body)
    assert room.status_code == 201
    assert room.json()["resources"] == ["projetor"]
    assert _post(api, secretary, "/rooms/", body).json()["code"] == "room_code_conflict"
    moved = _put(api, secretary, f"/rooms/{room.json()['id']}/", {**body, "unit_id": str(south.id)})
    assert moved.status_code == 422

    host = _session(api, tenants[0], _member(tenants[0], make_member, "secretary", south))
    assert api.get(f"{BASE}/rooms/", HTTP_HOST=host).json() == []
    assert api.get(f"{BASE}/rooms/{room.json()['id']}/", HTTP_HOST=host).status_code == 404
    assert _post(api, host, "/rooms/", body).json()["code"] == "unit_out_of_scope"
    own = _post(api, host, "/rooms/", {**body, "unit_id": str(south.id)})
    assert own.status_code == 201
    assert api.delete(f"{BASE}/rooms/{own.json()['id']}/", HTTP_HOST=host).status_code == 204


def test_teacher_reads_but_cannot_manage(tenants: list[Any], make_member: Any, api: Any) -> None:
    host = _session(api, tenants[0], _member(tenants[0], make_member, "teacher"))
    assert api.get(f"{BASE}/programs/", HTTP_HOST=host).status_code == 200
    assert api.get(f"{BASE}/rooms/", HTTP_HOST=host).status_code == 200
    denied = _post(api, host, "/subjects/", {"code": "MAT", "name": "Matemática"})
    assert denied.status_code == 403
    finance = _session(api, tenants[0], _member(tenants[0], make_member, "finance"))
    assert api.get(f"{BASE}/programs/", HTTP_HOST=finance).status_code == 403


def test_tenant_isolation(tenants: list[Any], make_member: Any, api: Any, secretary: str) -> None:
    program = _program(api, secretary)
    other = _session(api, tenants[1], _member(tenants[1], make_member, "secretary"))
    assert api.get(f"{BASE}/programs/", HTTP_HOST=other).json() == []
    assert api.get(f"{BASE}/programs/{program['id']}/", HTTP_HOST=other).status_code == 404


def test_admin_has_structure_permissions(tenants: list[Any], make_member: Any, api: Any) -> None:
    user = make_member(tenants[0], roles=("admin",))
    host = _session(api, tenants[0], user, enable_mfa(user))
    assert _post(api, host, "/subjects/", {"code": "MAT", "name": "Matemática"}).status_code == 201
