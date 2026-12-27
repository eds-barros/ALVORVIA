"""API do núcleo: HU-NUC-001 a 004, RN-NUC-001/003/004, ABAC por unidade e isolamento entre tenants."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

import pytest
from django_tenants.utils import schema_context

from apps.access.services import assign_role
from apps.audit.models import AuditEntry
from apps.core.exceptions import DomainError
from apps.institution import services
from apps.institution.models import Unit
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres

BASE = "/api/v1/institution"


def _session(api: Any, tenant: Any, user: Any, secret: str | None = None) -> str:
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


def _unit(tenant: Any, code: str, **extra: Any) -> Unit:
    with schema_context(tenant.schema_name):
        data = services.UnitInput(code=code, name=f"Unidade {code}", kind="school", offers_basic=True, **extra)
        return services.create_unit(data, actor_id=uuid.uuid4())


def _scoped_member(tenant: Any, make_member: Any, role: str, unit: Unit | None) -> Any:
    user = make_member(tenant, roles=())
    with schema_context(tenant.schema_name):
        assign_role(user_id=user.id, role_code=role, unit_id=unit.id if unit else None, actor_id=None)
    return user


def _period_body(unit: Unit, **overrides: Any) -> dict[str, Any]:
    body = {
        "unit_id": str(unit.id),
        "education_level": "basic",
        "kind": "annual",
        "name": "2027",
        "year": 2027,
        "start_date": "2027-02-01",
        "end_date": "2027-12-15",
    }
    return {**body, **overrides}


@pytest.fixture
def admin(tenants: list[Any], make_member: Any, api: Any) -> str:
    user = make_member(tenants[0], roles=("admin",))
    return _session(api, tenants[0], user, enable_mfa(user))


@pytest.fixture
def director(tenants: list[Any], make_member: Any, api: Any) -> str:
    return _session(api, tenants[0], make_member(tenants[0], roles=("director",)))


# ------------------------------------------------------------------ unidades (HU-NUC-001)


def test_admin_creates_and_updates_unit(tenants: list[Any], admin: str, api: Any) -> None:
    body = {"code": "centro", "name": "Centro", "kind": "school", "offers_basic": True, "cnpj": "11.222.333/0001-81"}
    created = api.post(f"{BASE}/units/", body, format="json", HTTP_HOST=admin)
    assert created.status_code == 201, created.json()
    unit = created.json()
    assert unit["code"] == "CENTRO" and unit["cnpj"] == "11222333000181"
    duplicate = api.post(f"{BASE}/units/", body, format="json", HTTP_HOST=admin)
    assert duplicate.status_code == 409 and duplicate.json()["code"] == "unit_code_conflict"

    both = {**body, "name": "Centro", "offers_higher": True, "state": "sp", "postal_code": "01001-000"}
    updated = api.put(f"{BASE}/units/{unit['id']}/", both, format="json", HTTP_HOST=admin)
    assert updated.status_code == 200, updated.json()
    assert updated.json()["offers_higher"] and updated.json()["state"] == "SP"
    assert updated.json()["postal_code"] == "01001000"
    with schema_context(tenants[0].schema_name):
        entry = AuditEntry.objects.get(entity_type="institution.Unit", action="update")
        assert entry.changes is not None and set(entry.changes) == {"offers_higher", "state", "postal_code"}


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"offers_basic": False}, "offers_basic"),
        ({"cnpj": "11222333000100"}, "cnpj"),
        ({"state": "XX"}, "state"),
        ({"timezone": "Marte/Base"}, "timezone"),
        ({"code": "com espaço"}, "code"),
        ({"inep_code": "123"}, "inep_code"),
    ],
)
def test_unit_validation(admin: str, api: Any, override: dict[str, Any], field: str) -> None:
    body = {"code": "u1", "name": "U1", "kind": "school", "offers_basic": True, **override}
    response = api.post(f"{BASE}/units/", body, format="json", HTTP_HOST=admin)
    assert response.status_code == 422, response.json()
    assert field in response.json()["errors"]


def test_unit_level_in_use_and_parent_cycle(tenants: list[Any], admin: str, api: Any) -> None:
    parent = _unit(tenants[0], "P1")
    child = _unit(tenants[0], "C1", parent_id=parent.id)
    api.post(f"{BASE}/periods/", _period_body(child), format="json", HTTP_HOST=admin)
    body = {"code": "C1", "name": "C1", "kind": "school", "offers_higher": True, "parent_id": str(parent.id)}
    response = api.put(f"{BASE}/units/{child.id}/", body, format="json", HTTP_HOST=admin)
    assert response.json()["code"] == "unit_level_in_use"
    cycle = {"code": "P1", "name": "P1", "kind": "school", "offers_basic": True, "parent_id": str(child.id)}
    response = api.put(f"{BASE}/units/{parent.id}/", cycle, format="json", HTTP_HOST=admin)
    assert response.json()["code"] == "unit_parent_cycle"


def test_director_reads_but_cannot_manage_units(tenants: list[Any], director: str, api: Any) -> None:
    _unit(tenants[0], "D1")
    assert len(api.get(f"{BASE}/units/", HTTP_HOST=director).json()) == 1
    body = {"code": "x", "name": "X", "kind": "school", "offers_basic": True}
    assert api.post(f"{BASE}/units/", body, format="json", HTTP_HOST=director).status_code == 403


def test_teacher_sees_only_unit_options(tenants: list[Any], make_member: Any, api: Any) -> None:
    _unit(tenants[0], "T1")
    host = _session(api, tenants[0], make_member(tenants[0], roles=("teacher",)))
    assert api.get(f"{BASE}/units/", HTTP_HOST=host).status_code == 403
    options = api.get(f"{BASE}/units/options/", HTTP_HOST=host).json()
    assert [o["code"] for o in options] == ["T1"] and set(options[0]) == {
        "id",
        "code",
        "name",
        "offers_basic",
        "offers_higher",
    }


# ------------------------------------------------------------------ períodos (HU-NUC-002, RN-NUC-001/004)


def test_period_overlap_and_grading_outside(tenants: list[Any], director: str, api: Any) -> None:
    unit = _unit(tenants[0], "CENTRO")
    created = api.post(f"{BASE}/periods/", _period_body(unit), format="json", HTTP_HOST=director)
    assert created.status_code == 201, created.json()
    period_id = created.json()["id"]
    overlap = _period_body(unit, name="2028", year=2028, start_date="2027-12-01", end_date="2028-12-10")
    response = api.post(f"{BASE}/periods/", overlap, format="json", HTTP_HOST=director)
    assert response.status_code == 409 and response.json()["code"] == "period_overlap"

    stage = {
        "sequence": 1,
        "name": "1º bimestre",
        "start_date": "2027-02-01",
        "end_date": "2027-12-20",
        "entry_deadline": "2027-12-22",
    }
    url = f"{BASE}/periods/{period_id}/grading-periods/"
    response = api.post(url, stage, format="json", HTTP_HOST=director)
    assert response.status_code == 422 and response.json()["code"] == "grading_period_outside"
    ok = api.post(
        url, {**stage, "end_date": "2027-04-15", "entry_deadline": "2027-04-20"}, format="json", HTTP_HOST=director
    )
    assert ok.status_code == 201, ok.json()
    clash = {
        **stage,
        "sequence": 2,
        "start_date": "2027-04-10",
        "end_date": "2027-06-30",
        "entry_deadline": "2027-07-05",
    }
    response = api.post(url, clash, format="json", HTTP_HOST=director)
    assert response.json()["code"] == "grading_period_overlap"
    detail = api.get(f"{BASE}/periods/{period_id}/", HTTP_HOST=director).json()
    assert [g["name"] for g in detail["grading_periods"]] == ["1º bimestre"]

    shrink = _period_body(unit, start_date="2027-03-01")
    response = api.put(f"{BASE}/periods/{period_id}/", shrink, format="json", HTTP_HOST=director)
    assert response.json()["code"] == "grading_period_outside"


def test_period_requires_level_offered_by_unit(tenants: list[Any], director: str, api: Any) -> None:
    unit = _unit(tenants[0], "B1")
    body = _period_body(unit, education_level="higher", kind="semester", name="2027.1")
    response = api.post(f"{BASE}/periods/", body, format="json", HTTP_HOST=director)
    assert response.json()["code"] == "unit_level_not_offered"


def test_status_flow_and_reopen_with_justification(tenants: list[Any], make_member: Any, api: Any) -> None:
    unit = _unit(tenants[0], "CENTRO")
    secretary = make_member(tenants[0], roles=("secretary",))
    host = _session(api, tenants[0], secretary, enable_mfa(secretary))
    p1 = api.post(f"{BASE}/periods/", _period_body(unit), format="json", HTTP_HOST=host).json()["id"]
    body2 = _period_body(unit, name="2028", year=2028, start_date="2028-02-01", end_date="2028-12-15")
    p2 = api.post(f"{BASE}/periods/", body2, format="json", HTTP_HOST=host).json()["id"]

    def move(pid: str, target: str, reason: str = "", on: str = host) -> Any:
        return api.post(
            f"{BASE}/periods/{pid}/status/", {"status": target, "reason": reason}, format="json", HTTP_HOST=on
        )

    assert move(p1, "closed").json()["code"] == "invalid_period_transition"
    assert move(p1, "in_progress").status_code == 200
    assert move(p2, "in_progress").json()["code"] == "period_already_in_progress"
    assert move(p1, "closed").status_code == 200
    stage = {
        "sequence": 1,
        "name": "1º",
        "start_date": "2027-02-01",
        "end_date": "2027-04-01",
        "entry_deadline": "2027-04-05",
    }
    closed = api.post(f"{BASE}/periods/{p1}/grading-periods/", stage, format="json", HTTP_HOST=host)
    assert closed.json()["code"] == "period_closed"
    assert move(p1, "in_progress", "Correção de notas").json()["code"] == "period_reopen_forbidden"

    api.credentials()
    director = _session(api, tenants[0], make_member(tenants[0], roles=("director",)))
    assert move(p1, "in_progress", "curta", on=director).status_code == 422
    reopened = move(p1, "in_progress", "Correção de notas do 4º bimestre", on=director)
    assert reopened.status_code == 200 and reopened.json()["status"] == "in_progress"
    with schema_context(tenants[0].schema_name):
        entry = AuditEntry.objects.filter(entity_type="institution.AcademicPeriod", entity_id=p1).latest("occurred_at")
        assert entry.reason == "Correção de notas do 4º bimestre"
        assert entry.changes == {"status": {"from": "closed", "to": "in_progress"}}


# ------------------------------------------------------------------ calendário (HU-NUC-003, RN-NUC-002/003)


def test_school_days_alert_and_event_flags(tenants: list[Any], director: str, api: Any) -> None:
    unit = _unit(tenants[0], "CENTRO")
    # 01/02 a 28/02/2027 (seg a sex): 20 dias letivos.
    body = _period_body(unit, start_date="2027-02-01", end_date="2027-02-28")
    period_id = api.post(f"{BASE}/periods/", body, format="json", HTTP_HOST=director).json()["id"]
    holiday = {
        "unit_id": str(unit.id),
        "kind": "holiday",
        "title": "Carnaval",
        "start_date": "2027-02-08",
        "end_date": "2027-02-09",
    }
    event = api.post(f"{BASE}/events/", holiday, format="json", HTTP_HOST=director)
    assert event.status_code == 201, event.json()
    assert event.json()["suspends_classes"] and not event.json()["counts_as_school_day"]
    saturday = {
        **holiday,
        "kind": "extra_school_day",
        "title": "Sábado letivo",
        "start_date": "2027-02-13",
        "end_date": "2027-02-13",
    }
    api.post(f"{BASE}/events/", saturday, format="json", HTTP_HOST=director)
    with schema_context(tenants[0].schema_name):
        services.set_parameter("calendar.basic_min_school_days", 23, unit_id=unit.id, actor_id=uuid.uuid4())
    summary = api.get(f"{BASE}/periods/{period_id}/school-days/", HTTP_HOST=director).json()
    assert summary["school_days"] == 19
    assert summary["min_school_days"] == 23 and summary["deficit_days"] == 4 and summary["below_minimum"]
    assert summary["expected_hours"] == "76.00"


def test_private_events_hidden_from_viewers(tenants: list[Any], director: str, make_member: Any, api: Any) -> None:
    unit = _unit(tenants[0], "CENTRO")
    base = {"unit_id": str(unit.id), "kind": "event", "start_date": "2027-03-01", "end_date": "2027-03-01"}
    api.post(f"{BASE}/events/", {**base, "title": "Feira"}, format="json", HTTP_HOST=director)
    api.post(f"{BASE}/events/", {**base, "title": "Conselho", "is_public": False}, format="json", HTTP_HOST=director)
    assert len(api.get(f"{BASE}/events/", HTTP_HOST=director).json()) == 2
    api.credentials()
    teacher = _session(api, tenants[0], make_member(tenants[0], roles=("teacher",)))
    titles = [e["title"] for e in api.get(f"{BASE}/events/?date_from=2027-03-01", HTTP_HOST=teacher).json()]
    assert titles == ["Feira"]
    response = api.post(f"{BASE}/events/", {**base, "title": "X"}, format="json", HTTP_HOST=teacher)
    assert response.status_code == 403


# ------------------------------------------------------------------ parâmetros (HU-NUC-004)


def test_parameter_precedence_via_api(tenants: list[Any], admin: str, api: Any) -> None:
    unit = _unit(tenants[0], "CENTRO")
    code = "academic.min_attendance_pct"
    url = f"{BASE}/parameters/{code}/"
    assert api.put(url, {"value": 75}, format="json", HTTP_HOST=admin).status_code == 200
    response = api.put(url, {"value": "80", "unit_id": str(unit.id)}, format="json", HTTP_HOST=admin)
    assert response.status_code == 200 and response.json()["value"] == "80"

    def current() -> dict[str, Any]:
        rows = api.get(f"{BASE}/parameters/?unit_id={unit.id}", HTTP_HOST=admin).json()
        return next(r for r in rows if r["code"] == code)

    assert (current()["value"], current()["origin"]) == ("80", "unit")
    api.delete(f"{url}?unit_id={unit.id}", HTTP_HOST=admin)
    assert (current()["value"], current()["origin"]) == ("75", "institution")
    bad = api.put(url, {"value": 120}, format="json", HTTP_HOST=admin)
    assert bad.status_code == 422 and bad.json()["code"] == "invalid_parameter_value"
    assert api.put(f"{BASE}/parameters/nao.existe/", {"value": 1}, format="json", HTTP_HOST=admin).status_code == 404
    with schema_context(tenants[0].schema_name):
        history = AuditEntry.objects.filter(entity_type="institution.ParameterValue").order_by("occurred_at")
        assert [e.action for e in history] == ["create", "create", "delete"]


def test_branding_is_public_and_validated(tenants: list[Any], admin: str, api: Any) -> None:
    url = f"{BASE}/parameters/appearance.brand_color/"
    for bad in ("vinho", "#fff", "#7a2438;}", "url(x)"):
        assert api.put(url, {"value": bad}, format="json", HTTP_HOST=admin).status_code == 422
    unit = _unit(tenants[0], "MARCA")
    scoped = api.put(url, {"value": "#7a2438", "unit_id": str(unit.id)}, format="json", HTTP_HOST=admin)
    assert scoped.json()["code"] == "parameter_scope"
    anonymous = type(api)()
    name = tenants[0].display_name
    assert anonymous.get(f"{BASE}/branding/", HTTP_HOST=admin).json() == {
        "primary_color": None,
        "display_name": name,
        "logo_version": None,
    }
    assert api.put(url, {"value": "#7a2438"}, format="json", HTTP_HOST=admin).status_code == 200
    body = anonymous.get(f"{BASE}/branding/", HTTP_HOST=admin).json()
    assert body == {"primary_color": "#7a2438", "display_name": name, "logo_version": None}


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def _send_logo(api: Any, host: str, data: bytes) -> Any:
    from django.core.files.uploadedfile import SimpleUploadedFile

    return api.put(f"{BASE}/branding/logo/", {"file": SimpleUploadedFile("logo.png", data)}, HTTP_HOST=host)


def test_logotipo_e_publico_e_so_o_administrador_troca(tenants: list[Any], admin: str, api: Any) -> None:
    url, anonymous = f"{BASE}/branding/logo/", type(api)()
    assert anonymous.get(url, HTTP_HOST=admin).status_code == 404
    assert _send_logo(anonymous, admin, PNG).status_code == 401
    assert _send_logo(api, admin, b"<svg onload='x()'/>").json()["code"] == "file_type_not_allowed"
    assert _send_logo(api, admin, b"%PDF-1.7 nao e imagem").json()["code"] == "file_type_not_allowed"
    assert _send_logo(api, admin, PNG + b"\x00" * 1024 * 1024).json()["code"] == "file_too_large"
    assert _send_logo(api, admin, PNG).json() == {"visible": True}
    first = anonymous.get(f"{BASE}/branding/", HTTP_HOST=admin).json()["logo_version"]
    got = anonymous.get(url, HTTP_HOST=admin)
    assert (got.content, got["Content-Type"]) == (PNG, "image/png")
    assert got["Cache-Control"].startswith("public")
    # A outra escola não herda o logotipo.
    assert anonymous.get(url, HTTP_HOST=tenant_host(tenants[1])).status_code == 404
    assert _send_logo(api, admin, PNG + b"2").status_code == 200
    assert anonymous.get(f"{BASE}/branding/", HTTP_HOST=admin).json()["logo_version"] != first
    # Em verificação ou bloqueado: continua valendo o anterior.
    from apps.documents.models import DocumentVersion

    with schema_context(tenants[0].schema_name):
        DocumentVersion.objects.filter(version=2).update(scan_status="infected")
    assert anonymous.get(f"{BASE}/branding/", HTTP_HOST=admin).json()["logo_version"] == first
    assert api.delete(url, HTTP_HOST=admin).status_code == 204
    assert anonymous.get(url, HTTP_HOST=admin).status_code == 404


def test_direcao_nao_troca_o_logotipo(director: str, api: Any) -> None:
    assert _send_logo(api, director, PNG).status_code == 403


def test_director_cannot_change_parameters(director: str, api: Any) -> None:
    url = f"{BASE}/parameters/academic.min_attendance_pct/"
    assert api.put(url, {"value": 70}, format="json", HTTP_HOST=director).status_code == 403
    color = f"{BASE}/parameters/appearance.brand_color/"
    assert api.put(color, {"value": "#7a2438"}, format="json", HTTP_HOST=director).status_code == 403
    assert len(api.get(f"{BASE}/parameters/", HTTP_HOST=director).json()) > 0


# ------------------------------------------------------------------ ABAC, isolamento e integrações


def test_unit_scope_restricts_periods(tenants: list[Any], make_member: Any, api: Any) -> None:
    unit_a, unit_b = _unit(tenants[0], "A"), _unit(tenants[0], "B")
    with schema_context(tenants[0].schema_name):
        period_b = services.create_period(
            services.PeriodInput(
                unit_id=unit_b.id,
                education_level="basic",
                kind="annual",
                name="2027",
                year=2027,
                start_date=date(2027, 2, 1),
                end_date=date(2027, 12, 15),
            ),
            actor_id=uuid.uuid4(),
        )
    host = _session(api, tenants[0], _scoped_member(tenants[0], make_member, "director", unit_a))
    assert api.get(f"{BASE}/periods/", HTTP_HOST=host).json() == []
    assert api.get(f"{BASE}/periods/{period_b.id}/", HTTP_HOST=host).status_code == 404
    assert [u["code"] for u in api.get(f"{BASE}/units/", HTTP_HOST=host).json()] == ["A"]
    denied = api.post(f"{BASE}/periods/", _period_body(unit_b, year=2028), format="json", HTTP_HOST=host)
    assert denied.status_code == 403 and denied.json()["code"] == "unit_out_of_scope"
    assert api.post(f"{BASE}/periods/", _period_body(unit_a), format="json", HTTP_HOST=host).status_code == 201


def test_tenant_isolation(tenants: list[Any], make_member: Any, api: Any) -> None:
    unit = _unit(tenants[0], "CENTRO")
    host_b = _session(api, tenants[1], make_member(tenants[1], roles=("director",)))
    assert api.get(f"{BASE}/units/", HTTP_HOST=host_b).json() == []
    assert api.get(f"{BASE}/units/{unit.id}/", HTTP_HOST=host_b).status_code == 404
    response = api.post(f"{BASE}/periods/", _period_body(unit), format="json", HTTP_HOST=host_b)
    assert response.status_code in (403, 404)
    with schema_context(tenants[1].schema_name):
        assert not Unit.objects.exists()


def test_role_assignment_requires_existing_unit(tenants: list[Any], make_member: Any) -> None:
    user = make_member(tenants[0], roles=())
    unit = _unit(tenants[0], "CENTRO")
    with schema_context(tenants[0].schema_name):
        assign_role(user_id=user.id, role_code="teacher", unit_id=unit.id, actor_id=None)
        with pytest.raises(DomainError) as exc:
            assign_role(user_id=user.id, role_code="secretary", unit_id=uuid.uuid4(), actor_id=None)
        assert exc.value.code == "unit_not_found"


def test_registration_numbers_are_sequential(tenants: list[Any]) -> None:
    unit = _unit(tenants[0], "U7")
    with schema_context(tenants[0].schema_name):
        assert services.next_registration_number(unit.id, 2027) == "2027U700001"
        assert services.next_registration_number(unit.id, 2027) == "2027U700002"
        assert services.next_registration_number(unit.id, 2028) == "2028U700001"
        services.set_parameter(
            "registration.number_mask", "{unit_code}-{year}-{seq:03d}", unit_id=None, actor_id=uuid.uuid4()
        )
        assert services.next_registration_number(unit.id, 2027) == "U7-2027-003"
