"""Pedidos dos titulares e consentimentos: HU-POR-004, HU-CAD-008; RN-LGPD-002 a 007."""

from __future__ import annotations

import json
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from django.conf import settings
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.access.models import RoleAssignment
from apps.access.services import assign_role
from apps.audit.models import AuditEntry
from apps.communication import handlers
from apps.communication.models import EmailDelivery, NotificationPreference
from apps.core import personal_data
from apps.core.models import OutboxEvent
from apps.documents.interfaces import UploadedFile
from apps.documents.models import DocumentVersion
from apps.enrollment.models import PreEnrollment
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.identity.models import TenantMembership
from apps.imports.models import ImportJob, ImportRow
from apps.institution import services as institution
from apps.people import services as people
from apps.people.interfaces import data_subject, titulars_for_user
from apps.people.models import GuardianshipLink, HealthRecord, Person, Student
from apps.platform.services.catalog import set_tenant_module
from apps.privacy import services
from apps.privacy.models import Consent, DataSubjectRequest, DataSubjectRequestEvent

pytestmark = pytest.mark.postgres

BASE = "/api/v1/privacy"
CPF = "52998224725"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
TERM = "Autorizo o uso da imagem do aluno no site e nos murais da escola."


@pytest.fixture
def w(api: Any, tenants: list[Any], make_member: Any) -> dict[str, Any]:
    """Rita (responsável legal) e a filha Lia, Caio (ex-aluno adulto), e o Encarregado."""
    tenant = tenants[0]
    set_tenant_module(tenant, "portal", enabled=True, reason="teste")
    users = {k: make_member(tenant, roles=()) for k in ("rita", "caio", "dpo")}
    with schema_context(tenant.schema_name):
        for key, role in (("rita", "guardian"), ("caio", "student"), ("dpo", "dpo")):
            assign_role(user_id=users[key].id, role_code=role, unit_id=None, actor_id=None)
        unit = institution.create_unit(
            institution.UnitInput(code="SEDE", name="Sede", kind="school", offers_basic=True), actor_id=uuid.uuid4()
        )
        lia = people.create_person(people.PersonInput(full_name="Lia Souza", birth_date=date(2018, 3, 1)))
        student = people.create_student(lia.id, people.StudentInput(unit_id=unit.id, status="active"))
        people.set_health_record(lia.id, people.HealthInput(allergies="Amendoim"))
        rita = people.create_person(people.PersonInput(full_name="Rita Souza", birth_date=date(1985, 1, 1)))
        people.link_guardian(student.id, rita.id, people.LinkInput(relationship="mother", is_legal_guardian=True))
        caio = people.create_person(
            people.PersonInput(full_name="Caio Lima", birth_date=date(1995, 1, 1), cpf=CPF, email="caio@example.com")
        )
        people.create_student(caio.id, people.StudentInput(unit_id=unit.id, status="inactive"))
        people.set_contacts(caio.id, [people.ContactInput(kind="mobile", value="11988887777")])
        people.add_person_document(caio.id, people.PersonDocumentInput(kind="rg"), UploadedFile("rg.png", PNG))
        Person.objects.filter(id=rita.id).update(user_id=users["rita"].id)
        Person.objects.filter(id=caio.id).update(user_id=users["caio"].id)
    return {
        "tenant": tenant, "users": users, "lia": lia.id, "rita": rita.id, "caio": caio.id, "student": student.id,
        "api": api,
    }  # fmt: skip


def _login(w: dict[str, Any], who: str) -> None:
    """Entra uma vez por pessoa; depois só troca a credencial."""
    tokens = w.setdefault("tokens", {})
    if who not in tokens:
        w["host"] = _session(w["api"], w["tenant"], w["users"][who])
        tokens[who] = w["api"]._credentials["HTTP_AUTHORIZATION"]
    w["api"].credentials(HTTP_AUTHORIZATION=tokens[who])


def _get(w: dict[str, Any], path: str) -> Any:
    return w["api"].get(f"{BASE}{path}", HTTP_HOST=w["host"])


def _post(w: dict[str, Any], path: str, body: Any = None) -> Any:
    return w["api"].post(f"{BASE}{path}", body or {}, format="json", HTTP_HOST=w["host"])


def _ask(w: dict[str, Any], who: str, person: str, kind: str, details: str = "") -> Any:
    _login(w, who)
    return _post(w, "/portal/requests/", {"person_id": str(w[person]), "kind": kind, "details": details})


def _schema(w: dict[str, Any]) -> Any:
    return schema_context(w["tenant"].schema_name)


def _content(w: dict[str, Any], response: Any) -> bytes:
    assert response.status_code == 200, response.json()
    return bytes(w["api"].get(response.json()["url"], HTTP_HOST=w["host"]).content)


def test_pedido_de_acesso_do_protocolo_ao_relatorio(w: dict[str, Any]) -> None:
    created = _ask(w, "rita", "lia", "access")
    assert created.status_code == 201, created.json()
    item = created.json()
    assert item["protocol"].startswith("LGPD-") and item["status"] == "open" and item["can_download"] is False
    assert item["due_date"] == str(timezone.localdate() + timedelta(days=15))
    again = _ask(w, "rita", "lia", "access")
    assert (again.status_code, again.json()["code"]) == (409, "privacy_request_running")

    with _schema(w):
        event = OutboxEvent.objects.get(event_type="DataSubjectRequestOpened")
        EmailDelivery.objects.all().delete()
        handlers.data_subject_request_opened(event)
        message = EmailDelivery.objects.get()
        assert message.user_id == w["users"]["dpo"].id and item["protocol"] in message.body
        assert "Lia" not in message.body and "Rita" not in message.body

    _login(w, "dpo")
    assert _get(w, "/requests/summary/").json()["running"] == 1
    url = f"/requests/{item['id']}"
    early = _post(w, f"{url}/answer/", {"resolution": "Segue o relatório."})
    assert (early.status_code, early.json()["code"]) == (409, "privacy_report_required")
    ready = _post(w, f"{url}/report/")
    assert ready.status_code == 200, ready.json()
    assert ready.json()["has_report"] and ready.json()["status"] == "in_progress"
    assert [e["kind"] for e in ready.json()["events"]] == ["opened", "started", "report"]
    assert _content(w, _post(w, f"{url}/files/pdf/")).startswith(b"%PDF")
    body = json.loads(_content(w, _post(w, f"{url}/files/json/")))
    sections = {s["title"]: s for s in body["secoes"]}
    assert sections["Identificação"]["fields"]["Nome civil"] == "Lia Souza"
    assert sections["Saúde"]["fields"]["Alergias"] == "Amendoim"
    assert sections["Responsáveis"]["items"][0]["Nome"] == "Rita Souza"

    # O titular só recebe depois da resposta.
    _login(w, "rita")
    assert _post(w, f"/portal{url}/files/pdf/").status_code == 404
    _login(w, "dpo")
    answered = _post(w, f"{url}/answer/", {"resolution": "Segue o relatório."})
    assert (answered.status_code, answered.json()["status"]) == (200, "answered")
    assert _post(w, f"{url}/report/").json()["code"] == "privacy_request_closed"
    with _schema(w):
        EmailDelivery.objects.all().delete()
        handlers.data_subject_request_closed(OutboxEvent.objects.get(event_type="DataSubjectRequestClosed"))
        assert EmailDelivery.objects.filter(user_id=w["users"]["rita"].id, category="privacy").count() == 1
        assert AuditEntry.objects.filter(action="export", entity_id=item["id"]).count() == 3

    _login(w, "rita")
    mine = _get(w, "/portal/").json()["requests"][0]
    assert mine["can_download"] and mine["resolution"] == "Segue o relatório."
    assert _content(w, _post(w, f"/portal{url}/files/pdf/")).startswith(b"%PDF")
    _login(w, "caio")
    assert _post(w, f"/portal{url}/files/pdf/").status_code == 404


def test_arquivos_vencidos_somem_do_armazenamento(w: dict[str, Any]) -> None:
    item = _ask(w, "rita", "rita", "portability").json()
    _login(w, "dpo")
    _post(w, f"/requests/{item['id']}/report/")
    _post(w, f"/requests/{item['id']}/answer/", {"resolution": "Segue o relatório."})
    with _schema(w):
        row = DataSubjectRequest.objects.get(id=item["id"])
        keys = DocumentVersion.objects.filter(document_id__in=[row.result_document_id, row.data_document_id])
        paths = [Path(settings.DOCUMENTS_LOCAL_ROOT) / k for k in keys.values_list("storage_key", flat=True)]
        assert len(paths) == 2 and all(p.exists() for p in paths)
        assert services.close_expired() == 0
        DataSubjectRequest.objects.update(result_expires_at=timezone.now() - timedelta(minutes=1))
        assert services.close_expired() == 1 and services.close_expired() == 0
        assert not any(p.exists() for p in paths)
    _login(w, "rita")
    assert _get(w, "/portal/").json()["requests"][0]["can_download"] is False


def test_quem_pode_pedir_e_vinculo_que_muda(w: dict[str, Any]) -> None:
    _login(w, "rita")
    subjects = _get(w, "/portal/").json()["subjects"]
    assert [(x["name"], x["is_self"]) for x in subjects] == [("Rita Souza", True), ("Lia Souza", False)]
    assert _ask(w, "rita", "caio", "access").status_code == 404
    assert _ask(w, "caio", "lia", "access").status_code == 404
    short = _ask(w, "rita", "lia", "correction", "x")
    assert "details" in short.json()["errors"]

    item = _ask(w, "rita", "lia", "access").json()
    _login(w, "dpo")
    _post(w, f"/requests/{item['id']}/report/")
    _post(w, f"/requests/{item['id']}/answer/", {"resolution": "Segue o relatório."})
    other = _ask(w, "rita", "lia", "portability").json()
    with _schema(w):
        GuardianshipLink.objects.update(access_restricted=True, restriction_document_id=uuid.uuid4())
        assert [t.name for t in titulars_for_user(w["users"]["rita"].id, timezone.localdate())] == ["Rita Souza"]
    _login(w, "rita")
    assert _post(w, f"/portal/requests/{item['id']}/files/pdf/").status_code == 404
    assert all(not r["can_download"] for r in _get(w, "/portal/").json()["requests"])
    _login(w, "dpo")
    detail = _get(w, f"/requests/{other['id']}/").json()
    assert detail["requester_is_entitled"] is False and "restrito" in detail["review_notes"][0]
    refused = _post(w, f"/requests/{other['id']}/report/")
    assert (refused.status_code, refused.json()["code"]) == (409, "privacy_requester_not_entitled")
    rejected = _post(w, f"/requests/{other['id']}/reject/", {"resolution": "Procure a secretaria da escola."})
    assert rejected.json()["status"] == "rejected"

    # O próprio relatório do responsável não menciona o aluno do vínculo restrito.
    with _schema(w):
        subject = data_subject(w["rita"])
        assert subject is not None and "Lia" not in str(personal_data.collect(subject))
        # Aos 18 anos, só o próprio aluno pede; antes, ele não pede sozinho.
        GuardianshipLink.objects.update(access_restricted=False, restriction_document_id=None)
        Person.objects.filter(id=w["lia"]).update(birth_date=date(2000, 1, 1))
        assert len(titulars_for_user(w["users"]["rita"].id, timezone.localdate())) == 1
        Person.objects.filter(id=w["caio"]).update(birth_date=date(2018, 1, 1))
        assert titulars_for_user(w["users"]["caio"].id, timezone.localdate()) == []


def test_eliminacao_completa_e_fim_do_acesso(w: dict[str, Any]) -> None:
    caio = w["users"]["caio"]
    item = _ask(w, "caio", "caio", "erasure", "Quero apagar meus dados.").json()
    with _schema(w):
        NotificationPreference.objects.create(user_id=caio.id, category="grades", channel="email", enabled=False)
        job = ImportJob.objects.create(source_system="x", file_name="x.csv", file_sha256="0" * 64)
        row = ImportRow.objects.create(
            job=job, row_number=2, raw={"nome": "Caio"}, status="imported", result={"person_id": str(w["caio"])}
        )
        PreEnrollment.objects.create(
            protocol="ABCD2345", access_code_hash="0" * 64, status="rejected", unit_id=uuid.uuid4(),
            academic_period_id=uuid.uuid4(), program_id=uuid.uuid4(), level_id=uuid.uuid4(), student_name="Caio Lima",
            rejection_reason="Sem vaga",
            student_birth_date=date(1995, 1, 1), guardian_name="Caio Lima", guardian_cpf=CPF,
            guardian_email="caio@example.com", guardian_phone="11988887777", relationship="other",
        )  # fmt: skip
        key = DocumentVersion.objects.get(original_filename="rg.png").storage_key
    _login(w, "dpo")
    url = f"/requests/{item['id']}"
    detail = _get(w, f"{url}/").json()
    assert (detail["blockers"], detail["retentions"]) == ([], [])
    assert _post(w, f"{url}/answer/", {"resolution": "Dados eliminados."}).json()["code"] == "privacy_erasure_required"
    assert _post(w, f"{url}/report/").json()["code"] == "privacy_report_not_applicable"
    assert _post(w, f"{url}/erase/", {"reason": "ok"}).status_code == 422
    erased = _post(w, f"{url}/erase/", {"reason": "Pedido do titular conferido."})
    assert erased.status_code == 200, erased.json()
    body = erased.json()
    assert body["erased_at"] and body["subject_exists"] is False and body["details"] == ""
    assert "Pré-matrículas pela internet" in body["erasure"]["removed"]
    assert _post(w, f"{url}/erase/", {"reason": "Outra vez, por engano."}).json()["code"] == "privacy_subject_erased"
    assert _post(w, f"{url}/reject/", {"resolution": "Mudei de ideia."}).json()["code"] == "privacy_subject_erased"
    with _schema(w):
        person = Person.objects.get(id=w["caio"])
        # Sem matrícula, contrato ou parcela, nada obriga a guardar a identificação.
        assert (person.full_name, person.cpf, person.birth_date) == (people.ANONYMOUS_NAME, None, None)
        assert not person.contacts.exists() and not person.documents.exists()
        assert not (Path(settings.DOCUMENTS_LOCAL_ROOT) / key).exists()
        assert not PreEnrollment.objects.exists()
        assert not NotificationPreference.objects.filter(user_id=caio.id).exists()
        row.refresh_from_db()
        assert row.raw == {}
        assert "caio@example.com" not in str(list(AuditEntry.objects.filter(action="update").values_list("changes")))
    assert _post(w, f"{url}/answer/", {"resolution": "Dados eliminados."}).status_code == 200

    # Ele ainda entra para ler a resposta; depois do prazo, o acesso acaba.
    _login(w, "caio")
    view = _get(w, "/portal/").json()
    assert view["subjects"] == [] and view["requests"][0]["resolution"] == "Dados eliminados."
    with _schema(w):
        DataSubjectRequest.objects.update(result_expires_at=timezone.now() - timedelta(minutes=1))
        assert services.close_expired() == 1
        assert not RoleAssignment.objects.filter(user_id=caio.id).exists()
        assert DataSubjectRequest.objects.get().requester_user_id is None
    assert TenantMembership.objects.get(user_id=caio.id, tenant=w["tenant"]).status == "revoked"


def test_eliminacao_impedida_e_guarda_da_identificacao(
    api: Any,
    world: dict[str, Any],  # noqa: F811
    make_member: Any,
) -> None:
    """Matrícula ativa impede; matrícula encerrada obriga a manter nome e CPF (RN-LGPD-004, AV-09)."""
    from apps.enrollment.models import Enrollment

    tenant = world["tenant"]
    w = {**world, "api": api, "host": _session(api, tenant, _member(tenant, make_member, "admin"))}
    body = {"person_id": str(world["adult_person"]), "kind": "erasure"}
    assert "details" in _post(w, "/requests/", body).json()["errors"]
    created = _post(w, "/requests/", {**body, "details": "Pediu no balcão, RG conferido."})
    assert created.status_code == 201, created.json()
    assert (created.json()["channel"], created.json()["requester_name"]) == ("in_person", "")
    url = f"/requests/{created.json()['id']}"
    with _schema(w):
        Student.objects.filter(id=world["adult"]).update(status="inactive")
        enrollment = Enrollment.objects.create(
            student_id=world["adult"], unit_id=world["unit"], academic_period_id=world["period"],
            program_id=uuid.uuid4(), curriculum_id=uuid.uuid4(), level_id=uuid.uuid4(), status="active",
            financial_guardian_id=world["adult_person"], confirmed_at=timezone.now(), notes="Conversa com a família",
        )  # fmt: skip
    assert _get(w, f"{url}/").json()["blockers"] == ["payer_of_active_enrollment"]
    blocked = _post(w, f"{url}/erase/", {"reason": "Pedido do titular conferido."})
    assert (blocked.status_code, blocked.json()["code"]) == (422, "person_has_active_links")
    with _schema(w):
        Enrollment.objects.update(status="completed")
        assert not HealthRecord.objects.exists()
    done = _post(w, f"{url}/erase/", {"reason": "Pedido do titular conferido."}).json()
    assert "Matrículas e movimentações" in done["erasure"]["kept"]
    with _schema(w):
        person = Person.objects.get(id=world["adult_person"])
        assert person.full_name == "Caio Adulto" and person.anonymized_at
        enrollment.refresh_from_db()
        assert enrollment.notes == ""
    assert _get(w, "/requests/?status=closed").json()["count"] == 0
    assert _get(w, "/requests/?status=x").status_code == 422
    assert _post(w, f"{url}/start/").status_code == 200


def test_consentimentos_por_versao_e_revogacao(w: dict[str, Any]) -> None:
    _login(w, "dpo")
    term = _post(w, "/terms/", {"purpose": "Uso de imagem", "body": TERM})
    assert term.status_code == 201, term.json()
    assert "body" in _post(w, "/terms/", {"purpose": "uso  de imagem", "body": TERM}).json()["errors"]
    grant = {"term_id": term.json()["id"], "person_id": str(w["lia"])}

    _login(w, "caio")
    assert _post(w, "/portal/consents/", grant).status_code == 404
    _login(w, "rita")
    assert {c["subject_name"] for c in _get(w, "/portal/").json()["consents"]} == {"Rita Souza", "Lia Souza"}
    assert _post(w, "/portal/consents/", grant).status_code == 204
    assert _post(w, "/portal/consents/", grant).status_code == 204
    with _schema(w):
        consent = Consent.objects.get()
        assert consent.granted_by_person_id == w["rita"] and len(consent.evidence["text_sha256"]) == 64

    _login(w, "dpo")
    second = _post(w, "/terms/", {"purpose": "USO DE IMAGEM", "body": TERM + " Vale até a revogação."}).json()
    assert (second["purpose"], second["version"], second["active_consents"]) == ("Uso de imagem", 2, 0)
    rows = _get(w, f"/terms/{term.json()['id']}/consents/").json()["results"]
    assert (rows[0]["subject_name"], rows[0]["granted_by_name"]) == ("Lia Souza", "Rita Souza")

    _login(w, "rita")
    old = _post(w, "/portal/consents/", {**grant, "person_id": str(w["rita"])})
    assert (old.status_code, old.json()["code"]) == (409, "consent_term_inactive")
    assert _post(w, "/portal/consents/", {**grant, "term_id": second["id"]}).status_code == 204
    lia = [c for c in _get(w, "/portal/").json()["consents"] if c["subject_name"] == "Lia Souza"]
    assert [(c["version"], c["is_active"]) for c in lia] == [(2, True), (1, False)]
    _login(w, "caio")
    assert _post(w, f"/portal/consents/{lia[0]['consent_id']}/revoke/").status_code == 404
    _login(w, "rita")
    assert _post(w, f"/portal/consents/{lia[0]['consent_id']}/revoke/").status_code == 204
    with _schema(w):
        assert not Consent.objects.filter(revoked_at__isnull=True).exists()

    assert _post(w, "/portal/consents/", {**grant, "term_id": second["id"]}).status_code == 204
    _login(w, "dpo")
    active = _get(w, f"/terms/{second['id']}/consents/").json()["results"][0]["id"]
    assert _post(w, f"/consents/{active}/revoke/", {"reason": "Mãe pediu por telefone"}).status_code == 204
    assert _post(w, f"/terms/{second['id']}/retire/").json()["is_active"] is False
    assert _post(w, f"/terms/{second['id']}/retire/").status_code == 409


def test_permissoes_e_escopo(w: dict[str, Any], make_member: Any) -> None:
    item = _ask(w, "rita", "lia", "access").json()
    assert _get(w, "/requests/").status_code == 403
    for role in ("secretary", "director"):
        w["users"][role] = _member(w["tenant"], make_member, role)
        _login(w, role)
        assert _get(w, f"/requests/{item['id']}/").status_code == 403
        assert _get(w, "/terms/").status_code == 403
    with _schema(w):
        unit = Student.objects.get(id=w["student"]).unit_id
    w["users"]["local"] = _member(w["tenant"], make_member, "dpo", unit_id=unit)
    _login(w, "local")
    denied = _get(w, "/requests/")
    assert (denied.status_code, denied.json()["code"]) == (403, "unit_out_of_scope")
    _login(w, "dpo")
    assert _get(w, "/requests/").json()["count"] == 1
    assert _get(w, f"/requests/{uuid.uuid4()}/").status_code == 404


def test_historico_nao_muda(w: dict[str, Any]) -> None:
    _ask(w, "rita", "lia", "access")
    with _schema(w):
        step = DataSubjectRequestEvent.objects.get()
        with pytest.raises(TypeError):
            step.save()
        with pytest.raises(TypeError):
            step.delete()
