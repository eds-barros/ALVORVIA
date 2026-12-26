"""Movimentações da matrícula: HU-MAT-005 (RF-MAT-009, RF-MAT-010, RN-MAT-005)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.core.models import OutboxEvent
from apps.curriculum import class_services
from apps.curriculum import services as curriculum
from apps.curriculum.models import ClassGroup
from apps.documents.interfaces import read_document
from apps.enrollment import movements
from apps.enrollment.models import Contract, Enrollment, EnrollmentMovement, SectionEnrollment
from apps.enrollment.tests.test_enrollment_api import (  # noqa: F401
    ACTOR,
    BASE,
    YEAR,
    _enroll,
    _member,
    _post,
    _session,
    world,
)
from apps.institution import services as institution
from apps.institution.models import AcademicPeriod
from apps.people.models import Student

pytestmark = pytest.mark.postgres


def _group(w: dict[str, Any], name: str, *, unit: Any, period: Any, level: Any, capacity: int = 1) -> Any:
    return class_services.create_class_group(
        class_services.ClassGroupInput(
            unit_id=unit, academic_period_id=period, level_id=level, name=name, shift="afternoon", capacity=capacity
        ),
        actor_id=ACTOR,
    ).id


@pytest.fixture
def active(api: Any, world: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    """Lia com matrícula ativa no 1º A; 1º B na mesma unidade, 1º N na outra e 2º A na série seguinte."""
    with schema_context(world["tenant"].schema_name):
        # Folga para datas futuras em qualquer dia do ano.
        AcademicPeriod.objects.filter(id=world["period"]).update(end_date=date(YEAR + 1, 1, 31))
        group = ClassGroup.objects.select_related("level__curriculum").get(id=world["group"])
        program = group.level.curriculum.program_id
        curriculum.set_program_units(program, [world["unit"], world["other"]], actor_id=ACTOR)
        north = institution.create_period(
            institution.PeriodInput(
                unit_id=world["other"], education_level="basic", kind="annual", name=f"Norte {YEAR}",
                year=YEAR, start_date=date(YEAR, 1, 1), end_date=date(YEAR, 12, 31),
            ),
            actor_id=ACTOR,
        )  # fmt: skip
        world["same"] = _group(world, "1º B", unit=world["unit"], period=world["period"], level=group.level_id)
        world["north"] = _group(world, "1º N", unit=world["other"], period=north.id, level=group.level_id)
    world["host"] = _session(api, world["tenant"], _member(world["tenant"], make_member, "secretary"))
    created = _enroll(api, world["host"], world, "child", "mother").json()
    world["enrollment"] = created["id"]
    assert _post(api, world["host"], f"/enrollments/{created['id']}/confirm/").status_code == 200
    return world


def _move(api: Any, w: dict[str, Any], kind: str, on: date | None = None, **extra: Any) -> Any:
    body = {"kind": kind, "effective_date": str(on or timezone.localdate()), "reason": "A pedido da família", **extra}
    return _post(api, w["host"], f"/enrollments/{w['enrollment']}/movements/", body)


def _state(w: dict[str, Any]) -> tuple[str, str, int]:
    enrollment = Enrollment.objects.get(id=w["enrollment"])
    sections = SectionEnrollment.objects.filter(enrollment=enrollment, status="active").count()
    return enrollment.status, Student.objects.get(id=w["child"]).status, sections


def _events(name: str) -> list[dict[str, Any]]:
    return [e.payload for e in OutboxEvent.objects.filter(event_type=name)]


def test_transferencia_interna_troca_turma_e_disciplinas(api: Any, active: dict[str, Any]) -> None:
    options = api.get(f"{BASE}/enrollments/{active['enrollment']}/transfer-options/", HTTP_HOST=active["host"]).json()
    assert {o["name"] for o in options} == {"1º B", "1º N"}
    missing = _move(api, active, "internal_transfer")
    assert (missing.status_code, list(missing.json()["errors"])) == (422, ["class_group_id"])
    same = _move(api, active, "internal_transfer", class_group_id=str(active["group"]))
    assert same.status_code == 422
    future = _move(
        api, active, "internal_transfer", timezone.localdate() + timedelta(days=2), class_group_id=str(active["same"])
    )
    assert list(future.json()["errors"]) == ["effective_date"]

    done = _move(api, active, "internal_transfer", class_group_id=str(active["same"]))
    assert done.status_code == 201, done.json()
    assert (done.json()["status"], done.json()["to_class_group_name"]) == ("applied", "1º B")
    with schema_context(active["tenant"].schema_name):
        assert _state(active) == ("active", "active", 2)
        ended = SectionEnrollment.objects.filter(status="ended")
        assert [s.end_date for s in ended] == [timezone.localdate()] * 2
        event = _events("EnrollmentTransferred")[0]
        assert (event["scope"], event["to_class_group_id"]) == ("internal", str(active["same"]))
        assert "pedido" not in str(event)
        assert AuditEntry.objects.filter(entity_type="enrollment.EnrollmentMovement").count() == 1
    # A vaga antiga foi liberada.
    assert _enroll(api, active["host"], active, "adult", "adult_person").status_code == 201


def test_transferencia_entre_unidades_leva_o_vinculo_principal(api: Any, active: dict[str, Any]) -> None:
    done = _move(api, active, "internal_transfer", class_group_id=str(active["north"]))
    assert done.status_code == 201, done.json()
    with schema_context(active["tenant"].schema_name):
        enrollment = Enrollment.objects.get(id=active["enrollment"])
        assert enrollment.unit_id == active["other"]
        assert AcademicPeriod.objects.get(id=enrollment.academic_period_id).unit_id == active["other"]
        assert Student.objects.get(id=active["child"]).unit_id == active["other"]


def test_transferencia_respeita_vagas_serie_e_escopo(api: Any, active: dict[str, Any], make_member: Any) -> None:
    with schema_context(active["tenant"].schema_name):
        level = ClassGroup.objects.get(id=active["group"]).level
        ClassGroup.objects.filter(id=active["same"]).update(capacity=1)
        next_level = type(level).objects.create(curriculum=level.curriculum, sequence=2, name="2º ano")
        second = _group(active, "2º A", unit=active["unit"], period=active["period"], level=next_level.id)
    other_level = _move(api, active, "internal_transfer", class_group_id=str(second))
    assert other_level.json()["code"] == "transfer_other_level"

    body = {"student_id": str(active["adult"]), "class_group_id": str(active["same"])}
    body["financial_guardian_id"] = str(active["adult_person"])
    assert _post(api, active["host"], "/enrollments/", body).status_code == 201
    full = _move(api, active, "internal_transfer", class_group_id=str(active["same"]))
    assert (full.status_code, full.json()["code"]) == (409, "class_group_full")

    tenant = active["tenant"]
    active["host"] = _session(api, tenant, _member(tenant, make_member, "secretary", active["unit"]))
    out = _move(api, active, "internal_transfer", class_group_id=str(active["north"]))
    assert (out.status_code, out.json()["code"]) == (403, "unit_out_of_scope")
    active["host"] = _session(api, tenant, _member(tenant, make_member, "secretary", active["other"]))
    assert _move(api, active, "cancel").status_code == 404
    active["host"] = _session(api, tenant, _member(tenant, make_member, "counselor"))
    assert _move(api, active, "cancel").status_code == 403

    active["host"] = _session(api, tenant, _member(tenant, make_member, "director"))
    over = _move(
        api, active, "internal_transfer", class_group_id=str(active["same"]), over_capacity_reason="Irmão na turma"
    )
    assert over.status_code == 201, over.json()
    with schema_context(tenant.schema_name):
        assert Enrollment.objects.get(id=active["enrollment"]).over_capacity is True


def test_trancar_mantem_a_vaga_e_reingressar(api: Any, active: dict[str, Any]) -> None:
    assert _move(api, active, "return").json()["code"] == "movement_not_allowed"
    assert _move(api, active, "lock").status_code == 201
    with schema_context(active["tenant"].schema_name):
        assert _state(active) == ("locked", "inactive", 0)
        assert _events("EnrollmentLocked")[0]["effective_date"] == str(timezone.localdate())
    assert _enroll(api, active["host"], active, "adult", "adult_person").json()["code"] == "class_group_full"
    payload = api.get(f"{BASE}/enrollments/{active['enrollment']}/movements/", HTTP_HOST=active["host"]).json()
    assert set(payload["allowed_kinds"]) == {"return", "cancel", "external_transfer"}
    assert _move(api, active, "return").status_code == 201
    with schema_context(active["tenant"].schema_name):
        assert _state(active) == ("active", "active", 2)
        assert len(_events("EnrollmentResumed")) == 1


def test_cancelamento_agendado_aplica_na_data(api: Any, active: dict[str, Any]) -> None:
    today = timezone.localdate()
    early = _move(api, active, "cancel", today - timedelta(days=1))
    late = _move(api, active, "cancel", date(YEAR + 1, 2, 1))
    assert [list(r.json()["errors"]) for r in (early, late)] == [["effective_date"]] * 2
    assert _move(api, active, "cancel", reason="  ").status_code in (400, 422)

    scheduled = _move(api, active, "cancel", today + timedelta(days=1))
    assert (scheduled.status_code, scheduled.json()["status"]) == (201, "scheduled")
    assert _move(api, active, "lock").json()["code"] == "movement_scheduled"
    schema = active["tenant"].schema_name
    with schema_context(schema):
        assert _state(active) == ("active", "active", 2)
        assert movements.apply_due() == 0
        assert _events("EnrollmentCancelled") == []
    undone = _post(api, active["host"], f"/movements/{scheduled.json()['id']}/withdraw/")
    assert undone.json()["status"] == "withdrawn"
    again = _post(api, active["host"], f"/movements/{scheduled.json()['id']}/withdraw/")
    assert again.json()["code"] == "movement_not_scheduled"

    second = _move(api, active, "cancel", today + timedelta(days=1)).json()["id"]
    with schema_context(schema):
        EnrollmentMovement.objects.filter(id=second).update(effective_date=today)
        assert movements.apply_due() == 1
        assert movements.apply_due() == 0
        assert _state(active) == ("cancelled", "inactive", 0)
        assert _events("EnrollmentCancelled")[0]["effective_date"] == str(today)
        assert Enrollment.objects.get(id=active["enrollment"]).cancel_reason == "A pedido da família"
    listed = api.get(f"{BASE}/movements/?kind=cancel&status=applied", HTTP_HOST=active["host"]).json()["results"]
    assert [m["student_name"] for m in listed] == ["Lia Souza"]
    assert api.get(f"{BASE}/movements/?kind=x", HTTP_HOST=active["host"]).status_code == 422


def test_transferencia_externa_emite_declaracao_e_guarda_contrato(api: Any, active: dict[str, Any]) -> None:
    schema = active["tenant"].schema_name
    with schema_context(schema):
        base = {
            "enrollment_id": active["enrollment"], "template_id": ACTOR, "template_version": 1,
            "document_id": ACTOR, "document_sha256": "0" * 64, "signer_person_id": active["mother"],
            "provider": "manual",
        }  # fmt: skip
        contract = Contract.objects.create(**base, status="signed")
    done = _move(api, active, "external_transfer", destination_school="Escola Horizonte")
    assert (done.status_code, done.json()["has_statement"]) == (201, True)
    path = f"/movements/{done.json()['id']}/statement/"
    first = _post(api, active["host"], path)
    assert first.status_code == 200, first.json()
    assert _post(api, active["host"], path).status_code == 200
    with schema_context(schema):
        assert _state(active) == ("transferred", "transferred", 0)
        contract.refresh_from_db()
        assert contract.status == "signed"
        movement = EnrollmentMovement.objects.get()
        assert movement.document_id is not None
        assert read_document(movement.document_id, version=1)[:5] == b"%PDF-"
        assert _events("EnrollmentTransferred")[0]["scope"] == "external"
    assert _move(api, active, "cancel").json()["code"] == "movement_not_allowed"


def test_declaracao_so_para_transferencia_externa(api: Any, active: dict[str, Any]) -> None:
    lock = _move(api, active, "lock").json()
    refused = _post(api, active["host"], f"/movements/{lock['id']}/statement/")
    assert (refused.status_code, refused.json()["code"]) == (409, "statement_not_available")


def test_falha_em_uma_movimentacao_nao_impede_as_demais(
    api: Any, active: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    today = timezone.localdate()
    item = _move(api, active, "lock", today + timedelta(days=1)).json()["id"]

    def broken(*_: Any) -> None:
        raise RuntimeError("falha simulada")

    with schema_context(active["tenant"].schema_name):
        EnrollmentMovement.objects.filter(id=item).update(effective_date=today)
        with monkeypatch.context() as patch:
            patch.setattr(movements, "_leave_sections", broken)
            assert movements.apply_due() == 0
        assert _state(active) == ("active", "active", 2)
        assert movements.apply_due() == 1
