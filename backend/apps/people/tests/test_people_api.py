"""API de pessoas: HU-CAD-001 a 005 e 008, RN-CAD-001 a 008, ABAC por unidade e isolamento entre tenants."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.access.services import assign_role
from apps.audit.models import AuditEntry
from apps.institution import services as institution
from apps.institution.models import Unit
from apps.people import services
from apps.people.models import HealthRecord, Person, Student
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres

BASE = "/api/v1/people"
VALID_CPF = "52998224725"
OTHER_CPF = "11144477735"


def _session(api: Any, tenant: Any, user: Any, secret: str | None = None) -> str:
    """Perfis com permissão sensível (CPF, saúde) exigem MFA: o helper sempre o ativa."""
    secret = secret or enable_mfa(user)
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


def _unit(tenant: Any, code: str) -> Unit:
    with schema_context(tenant.schema_name):
        data = institution.UnitInput(code=code, name=f"Unidade {code}", kind="school", offers_basic=True)
        return institution.create_unit(data, actor_id=uuid.uuid4())


def _member(tenant: Any, make_member: Any, role: str, unit: Unit | None = None) -> Any:
    user = make_member(tenant, roles=())
    with schema_context(tenant.schema_name):
        assign_role(user_id=user.id, role_code=role, unit_id=unit.id if unit else None, actor_id=None)
    return user


def _pdf(name: str = "doc.pdf", body: bytes = b"%PDF-1.7\n1 0 obj\n") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, body, content_type="application/pdf")


def _years_ago(years: int) -> str:
    today = timezone.localdate()
    return today.replace(year=today.year - years, day=min(today.day, 28)).isoformat()


@pytest.fixture
def secretary(tenants: list[Any], make_member: Any, api: Any) -> str:
    return _session(api, tenants[0], make_member(tenants[0], roles=("secretary",)))


def _create(api: Any, host: str, **body: Any) -> Any:
    return api.post(f"{BASE}/", {"full_name": "Ana Souza", **body}, format="json", HTTP_HOST=host)


# ------------------------------------------------------------------ HU-CAD-001: duplicidade


def test_cpf_duplicate_proposes_existing_person(secretary: str, api: Any) -> None:
    first = _create(api, secretary, cpf="529.982.247-25")
    assert first.status_code == 201, first.json()
    assert first.json()["cpf"] == VALID_CPF
    again = _create(api, secretary, full_name="Outra Pessoa", cpf=VALID_CPF)
    assert again.status_code == 409
    assert again.json()["code"] == "person_cpf_exists"
    assert again.json()["errors"]["existing_person_id"] == [first.json()["id"]]


def test_invalid_cpf(secretary: str, api: Any) -> None:
    response = _create(api, secretary, cpf="529.982.247-24")
    assert response.status_code == 422 and response.json()["code"] == "invalid_cpf"


def test_possible_duplicate_without_cpf_requires_confirmation(secretary: str, api: Any) -> None:
    body = {"birth_date": "2021-03-10", "mother_name": "Maria Souza"}
    assert _create(api, secretary, **body).status_code == 201
    preview = api.get(
        f"{BASE}/duplicates/",
        {"full_name": "ana  souza", "birth_date": "2021-03-10", "mother_name": "Maria Souza"},
        HTTP_HOST=secretary,
    )
    assert len(preview.json()) == 1
    duplicate = _create(api, secretary, full_name="ANA SOUZA", **body)
    assert duplicate.status_code == 409 and duplicate.json()["code"] == "person_possible_duplicate"
    confirmed = _create(api, secretary, confirm_duplicate=True, **body)
    assert confirmed.status_code == 201


def test_search_by_name_cpf_and_identity_mask(tenants: list[Any], make_member: Any, api: Any) -> None:
    host = _session(api, tenants[0], make_member(tenants[0], roles=("secretary",)))
    _create(api, host, full_name="João Pereira", cpf=VALID_CPF)
    _create(api, host, full_name="Carla Mendes")
    assert [p["full_name"] for p in api.get(f"{BASE}/", {"q": "pereira"}, HTTP_HOST=host).json()["results"]] == [
        "João Pereira"
    ]
    assert len(api.get(f"{BASE}/", {"q": "529.982.247-25"}, HTTP_HOST=host).json()["results"]) == 1
    counselor = _session(api, tenants[0], make_member(tenants[0], roles=("counselor",)))
    found = api.get(f"{BASE}/", {"q": "joão"}, HTTP_HOST=counselor).json()["results"]
    assert found[0]["cpf"] == "*********25"


def test_contacts_addresses_and_cep_lookup(secretary: str, api: Any) -> None:
    person = _create(api, secretary).json()
    contacts = {"contacts": [
        {"kind": "mobile", "value": "(11) 98888-7777", "is_primary": True},
        {"kind": "email", "value": "ana@example.com"},
    ]}  # fmt: skip
    response = api.put(f"{BASE}/{person['id']}/contacts/", contacts, format="json", HTTP_HOST=secretary)
    assert response.status_code == 200, response.json()
    assert response.json()["contacts"][0]["value"] == "11988887777"

    lookup = api.get(f"{BASE}/address-lookup/01310-100/", HTTP_HOST=secretary)
    assert lookup.status_code == 200 and lookup.json()["city_name"] == "São Paulo"
    assert api.get(f"{BASE}/address-lookup/99999999/", HTTP_HOST=secretary).status_code == 404

    address = {**lookup.json(), "number": "1000", "is_primary": True}
    response = api.put(
        f"{BASE}/{person['id']}/addresses/", {"addresses": [address]}, format="json", HTTP_HOST=secretary
    )
    assert response.status_code == 200, response.json()
    assert response.json()["addresses"][0]["street"] == "Avenida Paulista"
    two_primary = {"addresses": [address, address]}
    assert (
        api.put(f"{BASE}/{person['id']}/addresses/", two_primary, format="json", HTTP_HOST=secretary).status_code == 422
    )


# ------------------------------------------------------------------ HU-CAD-002/003: aluno e vínculos


def test_minor_student_requires_legal_guardian(tenants: list[Any], secretary: str, api: Any) -> None:
    unit = _unit(tenants[0], "CENTRO")
    child = _create(api, secretary, birth_date=_years_ago(10)).json()
    response = api.post(f"{BASE}/{child['id']}/student/", {"unit_id": str(unit.id)}, format="json", HTTP_HOST=secretary)
    assert response.status_code == 201, response.json()
    student = response.json()
    assert student["registration_number"].endswith("CENTRO00001")
    assert not student["is_complete"] and student["pending"] == ["legal_guardian_missing"]

    activate = {"unit_id": str(unit.id), "status": "active"}
    blocked = api.put(f"{BASE}/students/{student['id']}/", activate, format="json", HTTP_HOST=secretary)
    assert blocked.status_code == 422 and blocked.json()["code"] == "student_incomplete"

    mother = _create(api, secretary, full_name="Maria Souza", cpf=VALID_CPF).json()
    link = {"guardian_id": mother["id"], "relationship": "mother", "is_legal_guardian": True, "is_financial": True}
    created = api.post(f"{BASE}/students/{student['id']}/guardians/", link, format="json", HTTP_HOST=secretary)
    assert created.status_code == 201, created.json()
    detail = api.get(f"{BASE}/students/{student['id']}/", HTTP_HOST=secretary).json()
    assert detail["is_complete"] and detail["pending"] == []
    assert api.put(f"{BASE}/students/{student['id']}/", activate, format="json", HTTP_HOST=secretary).status_code == 200

    removed = api.delete(f"{BASE}/guardianships/{created.json()['id']}/", HTTP_HOST=secretary)
    assert removed.status_code == 204
    assert not api.get(f"{BASE}/students/{student['id']}/", HTTP_HOST=secretary).json()["is_complete"]


def test_same_guardian_for_siblings(tenants: list[Any], secretary: str, api: Any) -> None:
    unit = _unit(tenants[0], "C2")
    mother = _create(api, secretary, full_name="Maria", cpf=VALID_CPF).json()
    for name in ("João", "Ana"):
        child = _create(api, secretary, full_name=name, birth_date=_years_ago(8)).json()
        student = api.post(
            f"{BASE}/{child['id']}/student/", {"unit_id": str(unit.id)}, format="json", HTTP_HOST=secretary
        )
        link = {"guardian_id": mother["id"], "relationship": "mother", "is_legal_guardian": True}
        api.post(f"{BASE}/students/{student.json()['id']}/guardians/", link, format="json", HTTP_HOST=secretary)
    wards = api.get(f"{BASE}/{mother['id']}/wards/", HTTP_HOST=secretary).json()
    assert sorted(w["student_name"] for w in wards) == ["Ana", "João"]
    with schema_context(tenants[0].schema_name):
        assert Person.objects.filter(full_name="Maria").count() == 1
    detail = api.get(f"{BASE}/{mother['id']}/", HTTP_HOST=secretary).json()
    assert detail["roles"] == ["guardian"]


def test_restriction_requires_document_and_self_link_rules(tenants: list[Any], secretary: str, api: Any) -> None:
    unit = _unit(tenants[0], "C3")
    child = _create(api, secretary, birth_date=_years_ago(12)).json()
    student = api.post(
        f"{BASE}/{child['id']}/student/", {"unit_id": str(unit.id)}, format="json", HTTP_HOST=secretary
    ).json()
    father = _create(api, secretary, full_name="Pai", cpf=OTHER_CPF).json()
    url = f"{BASE}/students/{student['id']}/guardians/"
    restricted = {"guardian_id": father["id"], "relationship": "father", "access_restricted": True,
                  "restriction_reason": "Medida protetiva judicial"}  # fmt: skip
    response = api.post(url, restricted, format="json", HTTP_HOST=secretary)
    assert response.json()["code"] == "restriction_requires_document"
    response = api.post(
        url, {**restricted, "restriction_document_id": str(uuid.uuid4())}, format="json", HTTP_HOST=secretary
    )
    assert response.json()["code"] == "document_not_found"
    court = api.post(
        f"{BASE}/{student['person']['id']}/documents/",
        {"kind": "court_order", "file": _pdf()},
        format="multipart",
        HTTP_HOST=secretary,
    )
    assert court.status_code == 201, court.json()
    response = api.post(
        url, {**restricted, "restriction_document_id": court.json()["document_id"]}, format="json", HTTP_HOST=secretary
    )
    assert response.status_code == 201 and response.json()["access_restricted"]

    self_link = {"guardian_id": child["id"], "relationship": "self", "is_legal_guardian": True}
    assert api.post(url, self_link, format="json", HTTP_HOST=secretary).json()["code"] == "student_is_minor"


def test_adult_student_is_complete_without_guardian(tenants: list[Any], secretary: str, api: Any) -> None:
    unit = _unit(tenants[0], "C4")
    adult = _create(api, secretary, birth_date=_years_ago(20)).json()
    student = api.post(f"{BASE}/{adult['id']}/student/", {"unit_id": str(unit.id)}, format="json", HTTP_HOST=secretary)
    assert student.json()["is_complete"]
    again = api.post(f"{BASE}/{adult['id']}/student/", {"unit_id": str(unit.id)}, format="json", HTTP_HOST=secretary)
    assert again.status_code == 409 and again.json()["code"] == "student_exists"


def test_student_unit_scope(tenants: list[Any], make_member: Any, api: Any) -> None:
    north, south = _unit(tenants[0], "NORTE"), _unit(tenants[0], "SUL")
    with schema_context(tenants[0].schema_name):
        person = services.create_person(services.PersonInput(full_name="Aluno Sul", birth_date=date(2000, 1, 1)))
        student = services.create_student(person.id, services.StudentInput(unit_id=south.id))
    host = _session(api, tenants[0], _member(tenants[0], make_member, "secretary", north))
    assert api.get(f"{BASE}/students/{student.id}/", HTTP_HOST=host).status_code == 404
    assert api.get(f"{BASE}/students/", HTTP_HOST=host).json()["results"] == []
    other = _create(api, host, full_name="Novo").json()
    response = api.post(f"{BASE}/{other['id']}/student/", {"unit_id": str(south.id)}, format="json", HTTP_HOST=host)
    assert response.status_code == 403 and response.json()["code"] == "unit_out_of_scope"


# ------------------------------------------------------------------ HU-CAD-004: saúde


def test_health_is_audited_and_out_of_reach_for_teacher(tenants: list[Any], make_member: Any, api: Any) -> None:
    unit = _unit(tenants[0], "S1")
    with schema_context(tenants[0].schema_name):
        person = services.create_person(services.PersonInput(full_name="Aluno", birth_date=date(2000, 1, 1)))
        student = services.create_student(person.id, services.StudentInput(unit_id=unit.id))
    counselor = _session(api, tenants[0], make_member(tenants[0], roles=("counselor",)))
    health = {"blood_type": "o+", "allergies": "Amendoim", "clinical_notes": "Observação clínica"}
    assert api.put(f"{BASE}/{person.id}/health/", health, format="json", HTTP_HOST=counselor).status_code == 200
    need = {"category": "autism", "diagnosis_description": "Laudo X", "cid_code": "F84.0", "has_medical_report": True}
    assert api.post(f"{BASE}/{person.id}/special-needs/", need, format="json", HTTP_HOST=counselor).status_code == 201
    accommodation = {"description": "Tempo adicional em avaliações", "applies_to": "assessment"}
    response = api.post(
        f"{BASE}/students/{student.id}/accommodations/", accommodation, format="json", HTTP_HOST=counselor
    )
    assert response.status_code == 201

    read = api.post(f"{BASE}/{person.id}/health/read/", {}, format="json", HTTP_HOST=counselor)
    assert read.status_code == 200 and read.json()["record"]["blood_type"] == "O+"
    assert read.json()["special_needs"][0]["cid_code"] == "F84.0"

    with schema_context(tenants[0].schema_name):
        stored = connection.cursor()
        stored.execute("SELECT allergies, clinical_notes FROM people_health_record")
        raw = stored.fetchone()
        assert raw is not None and "Amendoim" not in raw[0] and "clínica" not in raw[1]
        assert AuditEntry.objects.filter(action="view_sensitive", entity_id=person.id).count() == 1
        assert HealthRecord.objects.get(person=person).allergies == "Amendoim"

    teacher = _session(api, tenants[0], make_member(tenants[0], roles=("teacher",)))
    # O aluno não está em turma deste professor; o caso contrário está em academic/tests/test_diary_api.py.
    assert api.get(f"{BASE}/students/{student.id}/accommodations/", HTTP_HOST=teacher).status_code == 404
    assert api.post(f"{BASE}/{person.id}/health/read/", {}, format="json", HTTP_HOST=teacher).status_code == 403
    assert api.get(f"{BASE}/{person.id}/", HTTP_HOST=teacher).status_code == 403


def test_director_needs_reason_to_read_health(tenants: list[Any], make_member: Any, api: Any) -> None:
    with schema_context(tenants[0].schema_name):
        person = services.create_person(services.PersonInput(full_name="Aluno"))
    director = _session(api, tenants[0], make_member(tenants[0], roles=("director",)))
    url = f"{BASE}/{person.id}/health/read/"
    assert api.post(url, {}, format="json", HTTP_HOST=director).json()["code"] == "health_reason_required"
    ok = api.post(url, {"reason": "Atendimento de emergência na escola"}, format="json", HTTP_HOST=director)
    assert ok.status_code == 200 and ok.json()["record"] is None
    assert api.put(f"{BASE}/{person.id}/health/", {}, format="json", HTTP_HOST=director).status_code == 403
    with schema_context(tenants[0].schema_name):
        entry = AuditEntry.objects.get(action="view_sensitive", entity_id=person.id)
        assert entry.reason == "Atendimento de emergência na escola"


def test_emergency_contacts_and_pickups(tenants: list[Any], secretary: str, api: Any) -> None:
    unit = _unit(tenants[0], "E1")
    child = _create(api, secretary, birth_date=_years_ago(6)).json()
    student = api.post(
        f"{BASE}/{child['id']}/student/", {"unit_id": str(unit.id)}, format="json", HTTP_HOST=secretary
    ).json()
    contacts = {"contacts": [{"name": "Avó", "relationship": "Avó", "phone": "11 3333-4444"},
                             {"name": "Tio", "relationship": "Tio", "phone": "11 97777-6666"}]}  # fmt: skip
    response = api.put(f"{BASE}/{child['id']}/emergency-contacts/", contacts, format="json", HTTP_HOST=secretary)
    assert [c["priority"] for c in response.json()["emergency_contacts"]] == [1, 2]
    pickup = {"name": "Vizinha", "document_number": "12.345.678-9", "relationship": "Vizinha"}
    created = api.post(f"{BASE}/students/{student['id']}/pickups/", pickup, format="json", HTTP_HOST=secretary)
    assert created.status_code == 201
    assert len(api.get(f"{BASE}/students/{student['id']}/pickups/", HTTP_HOST=secretary).json()) == 1
    assert api.delete(f"{BASE}/pickups/{created.json()['id']}/", HTTP_HOST=secretary).status_code == 204


# ------------------------------------------------------------------ HU-CAD-005: professor e funcionário


def test_guardian_becomes_teacher_and_staff(tenants: list[Any], secretary: str, api: Any) -> None:
    unit = _unit(tenants[0], "P1")
    carlos = _create(api, secretary, full_name="Carlos", cpf=VALID_CPF).json()
    teacher = {"highest_degree": "master", "regime": "full_time", "contracted_weekly_hours": "40.00",
               "qualifications": [{"degree": "master", "course_name": "Educação", "institution_name": "USP",
                                   "completion_year": 2015}]}  # fmt: skip
    response = api.post(f"{BASE}/{carlos['id']}/teacher/", teacher, format="json", HTTP_HOST=secretary)
    assert response.status_code == 201, response.json()
    assert response.json()["person"]["id"] == carlos["id"]
    assert response.json()["qualifications"][0]["institution_name"] == "USP"
    staff = {"unit_id": str(unit.id), "job_title": "Coordenador"}
    assert api.post(f"{BASE}/{carlos['id']}/staff/", staff, format="json", HTTP_HOST=secretary).status_code == 201
    detail = api.get(f"{BASE}/{carlos['id']}/", HTTP_HOST=secretary).json()
    assert detail["roles"] == ["teacher", "staff"] and detail["teacher_id"] and detail["staff_id"]
    assert len(api.get(f"{BASE}/teachers/", HTTP_HOST=secretary).json()["results"]) == 1
    assert len(api.get(f"{BASE}/", {"role": "staff"}, HTTP_HOST=secretary).json()["results"]) == 1


# ------------------------------------------------------------------ HU-CAD-008: anonimização


def test_anonymization_blocked_by_active_link_then_applied(tenants: list[Any], make_member: Any, api: Any) -> None:
    unit = _unit(tenants[0], "A1")
    with schema_context(tenants[0].schema_name):
        person = services.create_person(
            services.PersonInput(
                full_name="Ex Aluno", birth_date=date(2000, 1, 1), cpf=VALID_CPF, email="ex@example.com"
            )
        )
        services.set_contacts(person.id, [services.ContactInput(kind="mobile", value="11988887777")])
        services.set_health_record(person.id, services.HealthInput(allergies="Pólen"))
        student = services.create_student(person.id, services.StudentInput(unit_id=unit.id, status="active"))
    admin_user = make_member(tenants[0], roles=("admin",))
    host = _session(api, tenants[0], admin_user, enable_mfa(admin_user))
    url = f"{BASE}/{person.id}/anonymize/"
    blocked = api.post(url, {"reason": "Pedido do titular 2026/001"}, format="json", HTTP_HOST=host)
    assert blocked.status_code == 422 and blocked.json()["code"] == "person_has_active_links"

    with schema_context(tenants[0].schema_name):
        Student.objects.filter(id=student.id).update(status="graduated")
    assert api.post(url, {"reason": "Pedido do titular 2026/001"}, format="json", HTTP_HOST=host).status_code == 204
    with schema_context(tenants[0].schema_name):
        person.refresh_from_db()
        assert person.anonymized_at is not None and person.email == "" and person.cpf == VALID_CPF
        assert not person.contacts.exists() and not HealthRecord.objects.filter(person=person).exists()
        assert Student.objects.get(id=student.id).registration_number
    assert api.get(f"{BASE}/{person.id}/", HTTP_HOST=host).status_code == 404
    assert api.get(f"{BASE}/", {"q": "Ex Aluno"}, HTTP_HOST=host).json()["results"] == []


def test_secretary_cannot_anonymize(tenants: list[Any], secretary: str, api: Any) -> None:
    person = _create(api, secretary).json()
    response = api.post(
        f"{BASE}/{person['id']}/anonymize/", {"reason": "Pedido do titular"}, format="json", HTTP_HOST=secretary
    )
    assert response.status_code == 403


def test_tenant_isolation(tenants: list[Any], make_member: Any, api: Any) -> None:
    with schema_context(tenants[1].schema_name):
        other = services.create_person(services.PersonInput(full_name="Pessoa do outro tenant"))
    host = _session(api, tenants[0], make_member(tenants[0], roles=("secretary",)))
    assert api.get(f"{BASE}/{other.id}/", HTTP_HOST=host).status_code == 404
    assert api.get(f"{BASE}/", {"q": "outro tenant"}, HTTP_HOST=host).json()["results"] == []


# ------------------------------------------------------------------ RNF-DES-01 e 03: volume


def test_lists_reach_every_row_with_constant_queries(
    secretary: str, tenants: list[Any], api: Any, count_queries: Any
) -> None:
    """As listas paravam em 100 pessoas e 500 alunos, sem aviso."""
    unit = _unit(tenants[0], "VOL")

    def fill(start: int, stop: int) -> None:
        with schema_context(tenants[0].schema_name):
            people = Person.objects.bulk_create(
                Person(full_name=f"Volume {n:03}", birth_date=date(2015, 1, 1)) for n in range(start, stop)
            )
            Student.objects.bulk_create(
                Student(person=p, unit_id=unit.id, registration_number=f"V{p.full_name[-3:]}") for p in people
            )

    def read(path: str, **params: Any) -> Any:
        return api.get(f"{BASE}/{path}", {"q": "volume", **params}, HTTP_HOST=secretary)

    fill(0, 2)
    few = {path: count_queries(lambda path=path: read(path)) for path in ("", "students/")}
    fill(2, 130)
    for path, queries in few.items():
        assert count_queries(lambda path=path: read(path)) == queries, path
        first, last = read(path).json(), read(path, page=6).json()
        assert (first["count"], len(first["results"]), len(last["results"])) == (130, 25, 5), path
        assert len(read(path, page_size=1000).json()["results"]) == 100
        seen = {row["id"] for page in range(1, 7) for row in read(path, page=page).json()["results"]}
        assert len(seen) == 130, path
