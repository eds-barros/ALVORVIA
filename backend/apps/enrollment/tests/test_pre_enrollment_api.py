"""Pré-matrícula online: HU-MAT-001 (RF-MAT-004), acesso por protocolo e código, conversão e expurgo."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.documents.models import Document
from apps.enrollment import pre_enrollments, requirements
from apps.enrollment.models import Enrollment, PreEnrollment
from apps.enrollment.tests.test_enrollment_api import ACTOR, BASE, YEAR, _member, _session, world  # noqa: F401
from apps.institution import services as institution
from apps.people import services as people
from apps.people.models import GuardianshipLink, Person, PersonDocument, Student
from conftest import tenant_host

pytestmark = pytest.mark.postgres

PUBLIC = f"{BASE}/public"
GUARDIAN_CPF = "52998224725"
STUDENT_CPF = "11144477735"


@pytest.fixture
def online(world: dict[str, Any]) -> dict[str, Any]:  # noqa: F811
    """Unidade recebendo pré-matrículas, com RG do aluno exigido."""
    from apps.curriculum.models import ClassGroup

    with schema_context(world["tenant"].schema_name):
        institution.set_parameter(pre_enrollments.PARAMETER, True, unit_id=world["unit"], actor_id=ACTOR)
        institution.set_parameter("enrollment.require_documents", True, unit_id=None, actor_id=ACTOR)
        requirements.add_requirement("rg", "student", None)
        world["level"] = ClassGroup.objects.get(id=world["group"]).level_id
    world["host"] = tenant_host(world["tenant"])
    return world


def _call(api: Any, host: str, path: str, body: dict[str, Any], fmt: str = "json") -> Any:
    return api.post(f"{BASE}{path}", body, format=fmt, HTTP_HOST=host)


def _form(w: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "unit_id": str(w["unit"]), "academic_period_id": str(w["period"]), "level_id": str(w["level"]),
        "preferred_shift": "morning", "student_name": "Nina  Prado", "student_birth_date": f"{YEAR - 7}-02-10",
        "guardian_name": "Olga Prado", "guardian_cpf": "529.982.247-25", "guardian_email": "olga@example.com",
        "guardian_phone": "(11) 98888-7777", "relationship": "mother", **extra,
    }  # fmt: skip


def _start(api: Any, w: dict[str, Any], **extra: Any) -> dict[str, str]:
    created = _call(api, w["host"], "/public/pre-enrollments/", _form(w, **extra))
    assert created.status_code == 201, created.json()
    return {"protocol": created.json()["protocol"], "access_code": created.json()["access_code"]}


def _attach(api: Any, w: dict[str, Any], access: dict[str, str], **extra: Any) -> Any:
    file = SimpleUploadedFile("rg.pdf", b"%PDF-1.7\n1 0 obj\n", content_type="application/pdf")
    body = {**access, "kind": "rg", "holder": "student", "file": file, **extra}
    return _call(api, w["host"], "/public/pre-enrollments/documents/", body, "multipart")


def _submit(api: Any, w: dict[str, Any], **extra: Any) -> str:
    access = _start(api, w, **extra)
    assert _attach(api, w, access).status_code == 200
    sent = _call(api, w["host"], "/public/pre-enrollments/submit/", access)
    assert sent.status_code == 200, sent.json()
    with schema_context(w["tenant"].schema_name):
        return str(PreEnrollment.objects.get(protocol=access["protocol"]).id)


def test_pagina_publica_so_oferece_unidade_que_abriu(api: Any, online: dict[str, Any]) -> None:
    body = api.get(f"{PUBLIC}/offer/", HTTP_HOST=online["host"]).json()
    assert [u["name"] for u in body["units"]] == ["Sede"]
    level = body["units"][0]["periods"][0]["levels"][0]
    assert (level["name"], level["shifts"]) == ("1º ano", [{"value": "morning", "label": "Manhã"}])
    with schema_context(online["tenant"].schema_name):
        institution.set_parameter(pre_enrollments.PARAMETER, False, unit_id=online["unit"], actor_id=ACTOR)
    assert api.get(f"{PUBLIC}/offer/", HTTP_HOST=online["host"]).json()["units"] == []
    closed = _call(api, online["host"], "/public/pre-enrollments/", _form(online))
    assert (closed.status_code, list(closed.json()["errors"])) == (422, ["level_id"])


def test_envio_exige_documentos_e_fica_em_analise(api: Any, online: dict[str, Any]) -> None:
    access = _start(api, online)
    missing = _call(api, online["host"], "/public/pre-enrollments/submit/", access)
    assert (missing.status_code, missing.json()["code"]) == (422, "pre_enrollment_documents_missing")
    assert _attach(api, online, access, kind="cpf").status_code == 422
    assert _attach(api, online, access).json()["documents"][0]["is_sent"] is True
    assert _attach(api, online, access).status_code == 200  # reenviar substitui
    sent = _call(api, online["host"], "/public/pre-enrollments/submit/", access).json()
    assert (sent["status"], sent["student_first_name"]) == ("submitted", "Nina")
    assert _attach(api, online, access).json()["code"] == "pre_enrollment_not_draft"
    looked = _call(api, online["host"], "/public/pre-enrollments/lookup/", access)
    assert looked.headers["Cache-Control"] == "no-store"
    assert GUARDIAN_CPF not in looked.content.decode() and "olga" not in looked.content.decode()


def test_codigo_errado_e_protocolo_inexistente_tem_a_mesma_resposta(api: Any, online: dict[str, Any]) -> None:
    access = _start(api, online)
    path = "/public/pre-enrollments/lookup/"
    wrong = _call(api, online["host"], path, {**access, "access_code": "AAAAAAAAAAAA"})
    unknown = _call(api, online["host"], path, {**access, "protocol": "ZZZZZZZZ"})
    assert wrong.status_code == unknown.status_code == 404
    assert (wrong.json()["code"], wrong.json()["detail"]) == (unknown.json()["code"], unknown.json()["detail"])
    with schema_context(online["tenant"].schema_name):
        assert access["access_code"] not in PreEnrollment.objects.get().access_code_hash


def test_formulario_publico_nao_revela_cadastro_existente(api: Any, online: dict[str, Any]) -> None:
    with schema_context(online["tenant"].schema_name):
        people.create_person(people.PersonInput(full_name="Olga Prado", cpf=GUARDIAN_CPF))
    created = _call(api, online["host"], "/public/pre-enrollments/", _form(online))
    assert created.status_code == 201
    assert set(created.json()) == {
        "protocol", "access_code", "status", "student_first_name", "level_name", "submitted_at", "documents",
    }  # fmt: skip


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("guardian_cpf", "111.111.111-11"),
        ("student_cpf", GUARDIAN_CPF),
        ("student_name", "Nina"),
        ("guardian_phone", "123"),
        ("student_birth_date", "1990-01-01"),
        ("preferred_shift", "evening"),
    ],
)
def test_validacao_do_formulario(api: Any, online: dict[str, Any], field: str, value: str) -> None:
    refused = _call(api, online["host"], "/public/pre-enrollments/", _form(online, **{field: value}))
    assert (refused.status_code, list(refused.json()["errors"])) == (422, [field])


def test_conversao_cria_cadastros_documentos_e_matricula(api: Any, online: dict[str, Any], make_member: Any) -> None:
    item = _submit(api, online, student_cpf=STUDENT_CPF)
    host = _session(api, online["tenant"], _member(online["tenant"], make_member, "secretary"))
    rows = api.get(f"{BASE}/pre-enrollments/?status=submitted", HTTP_HOST=host).json()["results"]
    assert [(r["id"], r["student_name"]) for r in rows] == [(item, "Nina Prado")]
    body = {"class_group_id": str(online["group"]), "is_legal_guardian": True}
    done = _call(api, host, f"/pre-enrollments/{item}/convert/", body)
    assert done.status_code == 200, done.json()
    assert done.json()["status"] == "converted"
    with schema_context(online["tenant"].schema_name):
        enrollment = Enrollment.objects.get(id=done.json()["enrollment_id"])
        assert (enrollment.status, enrollment.kind) == ("pending", "new")
        student = Student.objects.get(id=enrollment.student_id)
        assert (student.person.cpf, student.is_complete) == (STUDENT_CPF, True)
        guardian = Person.objects.get(id=enrollment.financial_guardian_id)
        assert (guardian.cpf, guardian.contacts.count()) == (GUARDIAN_CPF, 2)
        document = PersonDocument.objects.get(person_id=student.person_id)
        assert (document.kind, document.status) == ("rg", "pending")
        assert Document.objects.get(id=document.document_id).owner_id == student.person_id
    again = _call(api, host, f"/pre-enrollments/{item}/convert/", body)
    assert again.json()["code"] == "pre_enrollment_not_submitted"


def test_cpf_mascarado_sem_permissao_de_identidade(api: Any, online: dict[str, Any], make_member: Any) -> None:
    from apps.access.models import RolePermission

    item = _submit(api, online)
    host = _session(api, online["tenant"], _member(online["tenant"], make_member, "secretary"))
    assert api.get(f"{BASE}/pre-enrollments/{item}/", HTTP_HOST=host).json()["guardian_cpf"] == GUARDIAN_CPF
    with schema_context(online["tenant"].schema_name):
        RolePermission.objects.filter(role__code="secretary", permission__code="people.identity.view").delete()
    host = _session(api, online["tenant"], _member(online["tenant"], make_member, "secretary"))
    masked = api.get(f"{BASE}/pre-enrollments/{item}/", HTTP_HOST=host).json()
    assert (masked["guardian_cpf"], masked["student_cpf"]) == ("*********25", "")


def test_cadastro_existente_exige_confirmacao_e_nao_e_alterado(
    api: Any, online: dict[str, Any], make_member: Any
) -> None:
    with schema_context(online["tenant"].schema_name):
        known = people.create_person(people.PersonInput(full_name="Olga P. Antiga", cpf=GUARDIAN_CPF))
    item = _submit(api, online)
    host = _session(api, online["tenant"], _member(online["tenant"], make_member, "secretary"))
    detail = api.get(f"{BASE}/pre-enrollments/{item}/", HTTP_HOST=host).json()
    assert [(m["name"], m["by_cpf"]) for m in detail["guardian_matches"]] == [("Olga P. Antiga", True)]
    body = {"class_group_id": str(online["group"]), "is_legal_guardian": True}
    unconfirmed = _call(api, host, f"/pre-enrollments/{item}/convert/", body)
    assert (unconfirmed.status_code, unconfirmed.json()["code"]) == (409, "pre_enrollment_matches")
    done = _call(api, host, f"/pre-enrollments/{item}/convert/", {**body, "confirm_matches": True})
    assert done.status_code == 200, done.json()
    with schema_context(online["tenant"].schema_name):
        assert Enrollment.objects.get().financial_guardian_id == known.id
        known.refresh_from_db()
        assert (known.full_name, known.contacts.count()) == ("Olga P. Antiga", 0)


def test_aluno_com_mesmo_nome_pode_ser_reaproveitado(api: Any, online: dict[str, Any], make_member: Any) -> None:
    item = _submit(api, online, student_name="Lia Souza", student_birth_date=f"{YEAR - 7}-03-01")
    host = _session(api, online["tenant"], _member(online["tenant"], make_member, "secretary"))
    match = api.get(f"{BASE}/pre-enrollments/{item}/", HTTP_HOST=host).json()["student_matches"][0]
    body = {
        "class_group_id": str(online["group"]), "is_legal_guardian": False, "confirm_matches": True,
        "student_person_id": match["person_id"],
    }  # fmt: skip
    stranger = _call(
        api, host, f"/pre-enrollments/{item}/convert/", {**body, "student_person_id": str(online["mother"])}
    )
    assert stranger.status_code == 422
    assert _call(api, host, f"/pre-enrollments/{item}/convert/", body).status_code == 200
    with schema_context(online["tenant"].schema_name):
        assert Enrollment.objects.get().student_id == online["child"]
        assert GuardianshipLink.objects.filter(student_id=online["child"]).count() == 2


def test_turma_lotada_desfaz_a_conversao_inteira(api: Any, online: dict[str, Any], make_member: Any) -> None:
    first, second = _submit(api, online), _submit(api, online, student_name="Ivo Prado", guardian_cpf="39053344705")
    host = _session(api, online["tenant"], _member(online["tenant"], make_member, "secretary"))
    body = {"class_group_id": str(online["group"]), "is_legal_guardian": True}
    assert _call(api, host, f"/pre-enrollments/{first}/convert/", body).status_code == 200
    full = _call(api, host, f"/pre-enrollments/{second}/convert/", body)
    assert (full.status_code, full.json()["code"]) == (409, "class_group_full")
    with schema_context(online["tenant"].schema_name):
        assert not Person.objects.filter(full_name="Ivo Prado").exists()
        kept = PreEnrollment.objects.get(id=second)
        assert (kept.status, kept.documents.count()) == ("submitted", 1)


def test_recusa_e_escopo_da_secretaria(api: Any, online: dict[str, Any], make_member: Any) -> None:
    item = _submit(api, online)
    tenant = online["tenant"]
    draft = _start(api, online)
    other = _session(api, tenant, _member(tenant, make_member, "secretary", unit_id=online["other"]))
    assert api.get(f"{BASE}/pre-enrollments/", HTTP_HOST=other).json()["results"] == []
    assert api.get(f"{BASE}/pre-enrollments/{item}/", HTTP_HOST=other).status_code == 404
    counselor = _session(api, tenant, _member(tenant, make_member, "counselor"))
    assert api.get(f"{BASE}/pre-enrollments/", HTTP_HOST=counselor).status_code == 403
    host = _session(api, tenant, _member(tenant, make_member, "secretary"))
    assert len(api.get(f"{BASE}/pre-enrollments/", HTTP_HOST=host).json()["results"]) == 1, (
        draft
    )  # rascunho não aparece
    document = api.get(f"{BASE}/pre-enrollments/{item}/", HTTP_HOST=host).json()["documents"][0]
    link = _call(api, host, f"/pre-enrollments/{item}/documents/{document['id']}/download/", {})
    assert link.status_code == 200, link.json()
    assert _call(api, host, f"/pre-enrollments/{item}/reject/", {"reason": "não"}).status_code == 422
    refused = _call(api, host, f"/pre-enrollments/{item}/reject/", {"reason": "Documento ilegível"})
    assert refused.json()["status"] == "rejected"


def test_expurgo_apaga_rascunho_e_decidida(api: Any, online: dict[str, Any]) -> None:
    _start(api, online)
    waiting, refused = _submit(api, online), _submit(api, online)
    with schema_context(online["tenant"].schema_name):
        pre_enrollments.reject(refused, "Documento ilegível", None)
        assert pre_enrollments.purge_expired() == 0
        PreEnrollment.objects.update(created_at=timezone.now() - timedelta(days=91))
        PreEnrollment.objects.filter(id=refused).update(decided_at=timezone.now() - timedelta(days=91))
        assert pre_enrollments.purge_expired() == 2
        assert [str(p.id) for p in PreEnrollment.objects.all()] == [waiting]
        assert Document.objects.filter(owner_type="enrollment.PreEnrollment").count() == 1


def test_limite_de_requisicoes_por_ip(api: Any, online: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from rest_framework.throttling import ScopedRateThrottle

    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"public_form": "2/min"})
    codes = [api.get(f"{PUBLIC}/offer/", HTTP_HOST=online["host"]).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
