"""Matrícula: HU-MAT-002 (RF-MAT-005, RF-MAT-012, RN-MAT-001, RN-MAT-008), escopo e módulo."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.access.services import assign_role
from apps.audit.models import AuditEntry
from apps.core.models import OutboxEvent
from apps.curriculum import class_services
from apps.curriculum import services as curriculum
from apps.enrollment.models import Contract, Enrollment, SectionEnrollment
from apps.institution import services as institution
from apps.people import services as people
from apps.people.models import Student
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres

BASE = "/api/v1/enrollment"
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
    assert body.get("status") == "authenticated", body
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    return host


def _member(tenant: Any, make_member: Any, role: str, unit_id: uuid.UUID | None = None) -> Any:
    user = make_member(tenant, roles=())
    with schema_context(tenant.schema_name):
        assign_role(user_id=user.id, role_code=role, unit_id=unit_id, actor_id=None)
    return user


def _student(name: str, birth: date, unit_id: uuid.UUID, guardian: str | None = None) -> tuple[Any, Any]:
    person = people.create_person(people.PersonInput(full_name=name, birth_date=birth), confirm_duplicate=True)
    student = people.create_student(person.id, people.StudentInput(unit_id=unit_id))
    guardian_person = None
    if guardian:
        guardian_person = people.create_person(
            people.PersonInput(full_name=guardian, birth_date=date(1980, 5, 5)), confirm_duplicate=True
        )
        people.link_guardian(
            student.id,
            guardian_person.id,
            people.LinkInput(relationship="mother", is_legal_guardian=True, is_financial=True),
        )
    return Student.objects.get(id=student.id), guardian_person


@pytest.fixture
def world(tenants: list[Any]) -> dict[str, Any]:
    from apps.platform.services.catalog import set_tenant_module

    tenant = tenants[0]
    set_tenant_module(tenant, "enrollment", enabled=True, reason="teste")
    with schema_context(tenant.schema_name):
        # RN-MAT-006 é coberta em test_contracts_api; aqui, só o núcleo da matrícula.
        for code in ("enrollment.require_documents", "enrollment.require_contract"):
            institution.set_parameter(code, False, unit_id=None, actor_id=ACTOR)
        unit = institution.create_unit(
            institution.UnitInput(code="SEDE", name="Sede", kind="school", offers_basic=True), actor_id=ACTOR
        )
        other = institution.create_unit(
            institution.UnitInput(code="NORTE", name="Norte", kind="school", offers_basic=True), actor_id=ACTOR
        )
        period = institution.create_period(
            institution.PeriodInput(
                unit_id=unit.id, education_level="basic", kind="annual", name=f"Ano letivo {YEAR}",
                year=YEAR, start_date=date(YEAR, 1, 1), end_date=date(YEAR, 12, 31),
            ),
            actor_id=ACTOR,
        )  # fmt: skip
        math = curriculum.create_subject(curriculum.SubjectInput(code="MAT", name="Matemática"), actor_id=ACTOR)
        port = curriculum.create_subject(curriculum.SubjectInput(code="POR", name="Português"), actor_id=ACTOR)
        program = curriculum.create_program(
            curriculum.ProgramInput(code="EF1", name="Fundamental", education_level="basic", stage="elementary_early"),
            actor_id=ACTOR,
        )
        curriculum.set_program_units(program.id, [unit.id], actor_id=ACTOR)
        matrix = curriculum.create_curriculum(
            program.id, curriculum.CurriculumInput(code="M1", valid_from_year=YEAR), actor_id=ACTOR
        )
        level = curriculum.add_level(matrix.id, curriculum.LevelInput(sequence=1, name="1º ano"), actor_id=ACTOR)
        for subject in (math, port):
            curriculum.add_component(
                matrix.id,
                curriculum.ComponentInput(subject_id=subject.id, level_id=level.id, workload_hours=Decimal("80")),
                actor_id=ACTOR,
            )
        curriculum.activate_curriculum(matrix.id, actor_id=ACTOR)
        group = class_services.create_class_group(
            class_services.ClassGroupInput(
                unit_id=unit.id, academic_period_id=period.id, level_id=level.id, name="1º A",
                shift="morning", capacity=1,
            ),
            actor_id=ACTOR,
        )  # fmt: skip
        child, mother = _student("Lia Souza", date(YEAR - 7, 3, 1), unit.id, guardian="Rita Souza")
        adult, _ = _student("Caio Adulto", date(1990, 1, 1), unit.id)
        orphan, _ = _student("Teo Sem Responsavel", date(YEAR - 7, 3, 1), unit.id)
    return {
        "tenant": tenant, "unit": unit.id, "other": other.id, "period": period.id, "group": group.id,
        "child": child.id, "mother": mother.id, "adult": adult.id, "adult_person": adult.person_id,
        "orphan": orphan.id,
    }  # fmt: skip


def _post(api: Any, host: str, path: str, body: dict[str, Any] | None = None) -> Any:
    return api.post(f"{BASE}{path}", body or {}, format="json", HTTP_HOST=host)


def _enroll(api: Any, host: str, w: dict[str, Any], student: str, guardian: str, **extra: Any) -> Any:
    body = {"student_id": str(w[student]), "class_group_id": str(w["group"]), "financial_guardian_id": str(w[guardian])}
    return _post(api, host, "/enrollments/", {**body, **extra})


def test_fluxo_matricula_vagas_efetivacao_e_evento(api: Any, world: dict[str, Any], make_member: Any) -> None:
    tenant = world["tenant"]
    host = _session(api, tenant, _member(tenant, make_member, "secretary"))

    occupancy = api.get(
        f"{BASE}/class-groups/?unit_id={world['unit']}&academic_period_id={world['period']}", HTTP_HOST=host
    ).json()
    assert occupancy[0]["capacity"] == 1 and occupancy[0]["available"] == 1

    students = api.get(f"{BASE}/students/?q=lia", HTTP_HOST=host).json()
    assert [s["name"] for s in students] == ["Lia Souza"]
    options = api.get(f"{BASE}/students/{world['child']}/guardians/", HTTP_HOST=host).json()
    assert [(o["name"], o["is_default"]) for o in options] == [("Rita Souza", True)]
    adult_options = api.get(
        f"{BASE}/students/{world['adult']}/guardians/?academic_period_id={world['period']}", HTTP_HOST=host
    ).json()
    assert adult_options[0]["relationship"] == "O próprio aluno"

    created = _enroll(api, host, world, "child", "mother")
    assert created.status_code == 201, created.json()
    enrollment = created.json()
    assert (enrollment["status"], enrollment["class_group_name"]) == ("pending", "1º A")
    assert enrollment["financial_guardian_name"] == "Rita Souza"

    again = _enroll(api, host, world, "child", "mother")
    assert (again.status_code, again.json()["code"]) == (409, "enrollment_duplicate")
    full = _enroll(api, host, world, "adult", "adult_person")
    assert (full.status_code, full.json()["code"]) == (409, "class_group_full")

    confirmed = _post(api, host, f"/enrollments/{enrollment['id']}/confirm/")
    assert confirmed.status_code == 200
    assert (confirmed.json()["status"], confirmed.json()["sections_total"]) == ("active", 2)
    twice = _post(api, host, f"/enrollments/{enrollment['id']}/confirm/")
    assert (twice.status_code, twice.json()["code"]) == (409, "enrollment_not_pending")
    cancel_active = _post(api, host, f"/enrollments/{enrollment['id']}/cancel/", {"reason": "x"})
    assert cancel_active.status_code == 409

    listed = api.get(f"{BASE}/enrollments/?status=active&q=souza&unit_id={world['unit']}", HTTP_HOST=host).json()[
        "results"
    ]
    assert [e["student_name"] for e in listed] == ["Lia Souza"]
    detail = api.get(f"{BASE}/enrollments/{enrollment['id']}/", HTTP_HOST=host)
    assert detail.json()["confirmed_at"]

    with schema_context(tenant.schema_name):
        assert Student.objects.get(id=world["child"]).status == "active"
        assert SectionEnrollment.objects.filter(enrollment_id=enrollment["id"]).count() == 2
        event = OutboxEvent.objects.get(event_type="EnrollmentConfirmed")
        assert event.payload["student_id"] == str(world["child"])
        assert "Rita" not in str(event.payload)
        assert AuditEntry.objects.filter(entity_id=enrollment["id"]).count() == 2


def test_vaga_excedente_exige_permissao_e_justificativa(api: Any, world: dict[str, Any], make_member: Any) -> None:
    tenant = world["tenant"]
    host = _session(api, tenant, _member(tenant, make_member, "director"))
    assert _enroll(api, host, world, "child", "mother").status_code == 201

    no_reason = _enroll(api, host, world, "adult", "adult_person")
    assert (no_reason.status_code, no_reason.json()["code"]) == (422, "over_capacity_reason_required")
    over = _enroll(api, host, world, "adult", "adult_person", over_capacity_reason="Irmão já matriculado")
    assert over.status_code == 201
    assert over.json()["over_capacity"] is True

    cancelled = _post(api, host, f"/enrollments/{over.json()['id']}/cancel/", {"reason": "Desistência"})
    assert (cancelled.status_code, cancelled.json()["status"]) == (200, "cancelled")
    blank = _post(api, host, f"/enrollments/{over.json()['id']}/cancel/", {"reason": "  "})
    assert blank.status_code == 400


def test_validacoes_do_cadastro(api: Any, world: dict[str, Any], make_member: Any) -> None:
    tenant = world["tenant"]
    host = _session(api, tenant, _member(tenant, make_member, "secretary"))
    incomplete = _enroll(api, host, world, "orphan", "mother")
    assert (incomplete.status_code, incomplete.json()["code"]) == (422, "student_incomplete")
    stranger = _enroll(api, host, world, "child", "adult_person")
    assert stranger.status_code == 422
    assert "financial_guardian_id" in stranger.json()["errors"]
    unknown = _post(
        api,
        host,
        "/enrollments/",
        {
            "student_id": str(world["child"]),
            "class_group_id": str(uuid.uuid4()),
            "financial_guardian_id": str(uuid.uuid4()),
        },
    )
    assert unknown.status_code == 422
    ghost = _post(
        api,
        host,
        "/enrollments/",
        {
            "student_id": str(uuid.uuid4()),
            "class_group_id": str(world["group"]),
            "financial_guardian_id": str(world["mother"]),
        },
    )
    assert ghost.status_code == 422
    missing = api.get(f"{BASE}/class-groups/", HTTP_HOST=host)
    assert missing.status_code == 422
    bad = api.get(f"{BASE}/enrollments/?unit_id=xyz", HTTP_HOST=host)
    assert bad.status_code == 422
    assert api.get(f"{BASE}/enrollments/{uuid.uuid4()}/", HTTP_HOST=host).status_code == 404
    assert api.get(f"{BASE}/students/{uuid.uuid4()}/guardians/", HTTP_HOST=host).status_code == 404

    with schema_context(tenant.schema_name):
        from apps.institution.models import AcademicPeriod

        AcademicPeriod.objects.filter(id=world["period"]).update(status="closed")
    closed = _enroll(api, host, world, "child", "mother")
    assert (closed.status_code, closed.json()["code"]) == (422, "period_closed")


def test_escopo_por_unidade_e_modulo(api: Any, world: dict[str, Any], make_member: Any) -> None:
    from apps.platform.services.catalog import set_tenant_module

    tenant = world["tenant"]
    host = _session(api, tenant, _member(tenant, make_member, "secretary", unit_id=world["other"]))
    denied = _enroll(api, host, world, "child", "mother")
    assert (denied.status_code, denied.json()["code"]) == (403, "unit_out_of_scope")
    assert api.get(f"{BASE}/students/?q=lia", HTTP_HOST=host).json() == []
    with schema_context(tenant.schema_name):
        Enrollment.objects.create(
            student_id=world["child"], unit_id=world["unit"], academic_period_id=world["period"],
            program_id=uuid.uuid4(), curriculum_id=uuid.uuid4(), level_id=uuid.uuid4(),
            class_group_id=world["group"], financial_guardian_id=world["mother"],
        )  # fmt: skip
    assert api.get(f"{BASE}/enrollments/", HTTP_HOST=host).json()["results"] == []

    teacher_host = _session(api, tenant, _member(tenant, make_member, "teacher"))
    assert api.get(f"{BASE}/enrollments/", HTTP_HOST=teacher_host).status_code == 403

    set_tenant_module(tenant, "enrollment", enabled=False, reason="teste")
    host = _session(api, tenant, _member(tenant, make_member, "secretary"))
    blocked = api.get(f"{BASE}/enrollments/", HTTP_HOST=host)
    assert (blocked.status_code, blocked.json()["code"]) == (403, "module_not_enabled")


def test_lista_completa_e_resumo_do_painel(
    api: Any, world: dict[str, Any], make_member: Any, count_queries: Any
) -> None:
    """RNF-DES-01 e 03: a lista parava em 500 matrículas e o painel contava só o que recebia."""
    tenant = world["tenant"]
    host = _session(api, tenant, _member(tenant, make_member, "secretary"))

    def fill(total: int) -> list[Enrollment]:
        with schema_context(tenant.schema_name):
            return Enrollment.objects.bulk_create(
                Enrollment(
                    student_id=world["child"], unit_id=world["unit"], academic_period_id=world["period"],
                    program_id=uuid.uuid4(), curriculum_id=uuid.uuid4(), level_id=uuid.uuid4(),
                    class_group_id=world["group"], financial_guardian_id=world["mother"],
                )
                for _ in range(total)
            )  # fmt: skip

    def summary() -> dict[str, Any]:
        return dict(api.get(f"{BASE}/enrollments/summary/", HTTP_HOST=host).json())

    none_active = {"active_students": 0, "active_class_groups": 0}
    assert summary() == {**none_active, "pending": 0, "contracts_failed": 0, "failed_enrollment_id": None}
    first, second = fill(2)
    few = count_queries(lambda: api.get(f"{BASE}/enrollments/", HTTP_HOST=host))
    fill(28)
    assert count_queries(lambda: api.get(f"{BASE}/enrollments/", HTTP_HOST=host)) == few
    page = api.get(f"{BASE}/enrollments/?page=2&q=souza", HTTP_HOST=host).json()
    assert (page["count"], len(page["results"])) == (30, 5)

    with schema_context(tenant.schema_name):
        contract = {
            "template_id": uuid.uuid4(), "template_version": 1, "document_id": uuid.uuid4(),
            "document_sha256": "0" * 64, "signer_person_id": world["mother"], "provider": "fake", "status": "failed",
        }  # fmt: skip
        Contract.objects.create(enrollment=first, **contract)
    assert summary() == {**none_active, "pending": 30, "contracts_failed": 1, "failed_enrollment_id": str(first.id)}
    with schema_context(tenant.schema_name):
        Contract.objects.create(enrollment=second, **contract)
    assert summary() == {**none_active, "pending": 30, "contracts_failed": 2, "failed_enrollment_id": None}

    other = _session(api, tenant, _member(tenant, make_member, "secretary", unit_id=world["other"]))
    assert api.get(f"{BASE}/enrollments/summary/", HTTP_HOST=other).json()["pending"] == 0
