"""Meus dados no portal e aprovação da Secretaria: RF-POR-006, HU-POR-003."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django_tenants.utils import schema_context

from apps.access.services import assign_role
from apps.audit.models import AuditEntry
from apps.communication.models import EmailDelivery
from apps.core import personal_data
from apps.core.models import OutboxEvent
from apps.institution import services as institution
from apps.people import services as people
from apps.people.interfaces import data_subject
from apps.people.models import GuardianshipLink, Person, PersonChangeRequest, PersonDocument, Student
from apps.people.tests.test_people_api import _session
from apps.platform.services.catalog import set_tenant_module

pytestmark = pytest.mark.postgres

BASE = "/api/v1/people"
CPF, OTHER_CPF = "52998224725", "11144477735"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
HOME = {
    "postal_code": "01310-100", "street": "Avenida Paulista", "number": "1000", "district": "Bela Vista",
    "city_name": "São Paulo", "state": "sp", "city_ibge_code": "3550308",
}  # fmt: skip


@pytest.fixture
def w(api: Any, tenants: list[Any], make_member: Any) -> dict[str, Any]:
    """Rita, responsável legal de Lia (menor) e sem papel legal sobre Davi; Nina, aluna menor; Sara, secretária."""
    tenant = tenants[0]
    set_tenant_module(tenant, "portal", enabled=True, reason="teste")
    users = {k: make_member(tenant, roles=()) for k in ("rita", "nina", "sara", "diana")}
    ids: dict[str, Any] = {}
    with schema_context(tenant.schema_name):
        for key, role in (("rita", "guardian"), ("nina", "student"), ("sara", "secretary"), ("diana", "director")):
            assign_role(user_id=users[key].id, role_code=role, unit_id=None, actor_id=None)
        unit = institution.create_unit(
            institution.UnitInput(code="SEDE", name="Sede", kind="school", offers_basic=True), actor_id=uuid.uuid4()
        )
        births = {"lia": date(2018, 3, 1), "davi": date(2016, 5, 2), "nina": date(2012, 7, 9)}
        for key, birth in births.items():
            person = people.create_person(people.PersonInput(full_name=f"{key.title()} Souza", birth_date=birth))
            ids[key] = person.id
            ids[f"{key}_student"] = people.create_student(person.id, people.StudentInput(unit_id=unit.id)).id
        rita = people.create_person(
            people.PersonInput(
                full_name="Rita Souza", birth_date=date(1985, 1, 1), cpf=CPF, email="rita@example.com", rg_state="SP"
            )
        )
        ids["rita"] = rita.id
        people.link_guardian(
            ids["lia_student"], rita.id, people.LinkInput(relationship="mother", is_legal_guardian=True)
        )
        people.link_guardian(ids["davi_student"], rita.id, people.LinkInput(relationship="other"))
        for key in ("rita", "nina"):
            Person.objects.filter(id=ids[key]).update(user_id=users[key].id)
    return {"api": api, "tenant": tenant, "users": users, **ids}


def _as(w: dict[str, Any], who: str) -> None:
    tokens = w.setdefault("tokens", {})
    if who not in tokens:
        w["host"] = _session(w["api"], w["tenant"], w["users"][who])
        tokens[who] = w["api"]._credentials["HTTP_AUTHORIZATION"]
    w["api"].credentials(HTTP_AUTHORIZATION=tokens[who])


def _call(w: dict[str, Any], who: str, method: str, path: str, body: Any = None, fmt: str = "json") -> Any:
    _as(w, who)
    kwargs = {} if method == "get" else {"format": fmt}
    return getattr(w["api"], method)(f"{BASE}{path}", body or {}, HTTP_HOST=w["host"], **kwargs)


def _ask(w: dict[str, Any], person: str, body: dict[str, Any], who: str = "rita") -> Any:
    return _call(w, who, "post", f"/portal/{w[person]}/changes/", body, "multipart")


def _schema(w: dict[str, Any]) -> Any:
    return schema_context(w["tenant"].schema_name)


def test_quem_altera_os_dados_de_quem(w: dict[str, Any]) -> None:
    rows = _call(w, "rita", "get", "/portal/").json()
    assert [(r["name"], r["is_self"]) for r in rows] == [("Rita Souza", True), ("Lia Souza", False)]
    # Davi tem vínculo sem papel legal; Nina é de outra família: ninguém confirma que existem.
    for person in ("davi", "nina"):
        assert _call(w, "rita", "get", f"/portal/{w[person]}/").status_code == 404
        assert _call(w, "rita", "put", f"/portal/{w[person]}/address/", HOME).status_code == 404
        assert _ask(w, person, {"full_name": "Outro Nome"}).status_code == 404
    # O aluno menor não altera sozinho.
    assert _call(w, "nina", "get", "/portal/").json() == []
    assert _call(w, "nina", "get", f"/portal/{w['nina']}/").status_code == 404
    # Guarda restrita por decisão: some na hora.
    with _schema(w):
        GuardianshipLink.objects.filter(guardian_id=w["rita"], student_id=w["lia_student"]).update(
            access_restricted=True, restriction_document_id=uuid.uuid4()
        )
    assert _call(w, "rita", "get", f"/portal/{w['lia']}/").status_code == 404


def test_contatos_mudam_na_hora_com_auditoria(w: dict[str, Any]) -> None:
    mine = _call(w, "rita", "get", f"/portal/{w['rita']}/")
    assert mine["Cache-Control"] == "no-store"
    assert mine.json()["contacts"] == [{"kind": "email", "value": "rita@example.com", "is_primary": True}]

    url = f"/portal/{w['rita']}/contacts/"
    email = {"kind": "email", "value": "nova@example.com", "is_primary": True}
    without_phone = _call(w, "rita", "put", url, {"contacts": [email]})
    assert without_phone.status_code == 422 and without_phone.json()["code"] == "phone_required"
    saved = _call(w, "rita", "put", url, {"contacts": [email, {"kind": "mobile", "value": "(11) 98888-7777"}]})
    assert saved.status_code == 200, saved.json()
    assert {c["value"] for c in saved.json()["contacts"]} == {"nova@example.com", "11988887777"}
    with _schema(w):
        assert Person.objects.get(id=w["rita"]).email == "nova@example.com"
        entry = AuditEntry.objects.filter(entity_id=w["rita"], changes__has_key="contacts").get()
        assert entry.actor_id == w["users"]["rita"].id
    too_many = [{"kind": "mobile", "value": "11988887777"}] * 11
    assert _call(w, "rita", "put", url, {"contacts": too_many}).status_code == 400


def test_endereco_da_familia_de_uma_vez(w: dict[str, Any]) -> None:
    with _schema(w):
        people.set_addresses(
            w["rita"],
            [
                people.AddressInput("04538133", "Rua Antiga", "1", "Itaim", "São Paulo", "SP", zone="urban",
                                    is_primary=True),
                people.AddressInput("04538133", "Rua do Boleto", "2", "Itaim", "São Paulo", "SP", kind="billing"),
            ],
        )  # fmt: skip
    saved = _call(w, "rita", "put", f"/portal/{w['rita']}/address/", {**HOME, "also_for": [str(w["lia"])]})
    assert saved.status_code == 200, saved.json()
    assert saved.json()["address"]["street"] == "Avenida Paulista"
    with _schema(w):
        rita = Person.objects.get(id=w["rita"])
        home = rita.addresses.get(is_primary=True)
        assert (home.kind, home.zone, home.state, home.postal_code) == ("residential", "urban", "SP", "01310100")
        assert rita.addresses.get(kind="billing").street == "Rua do Boleto"
        assert Person.objects.get(id=w["lia"]).addresses.get().street == "Avenida Paulista"
    # Um alvo fora do alcance desfaz tudo.
    other = {**HOME, "street": "Rua Nova", "also_for": [str(w["davi"])]}
    assert _call(w, "rita", "put", f"/portal/{w['rita']}/address/", other).status_code == 404
    with _schema(w):
        assert Person.objects.get(id=w["rita"]).addresses.get(is_primary=True).street == "Avenida Paulista"


def test_contato_de_emergencia_e_cep(w: dict[str, Any], settings: Any) -> None:
    settings.ADDRESS_LOOKUP_PROVIDER = "fake"
    row = {"name": "Ana", "relationship": "Avó", "phone": "11977776666"}
    saved = _call(w, "rita", "put", f"/portal/{w['lia']}/emergency-contacts/", {"contacts": [row]})
    assert saved.json()["emergency_contacts"] == [row] and saved.json()["is_student"] is True
    assert _call(w, "rita", "get", "/portal/address-lookup/01310100/").json()["street"] == "Avenida Paulista"
    assert _call(w, "rita", "get", "/portal/address-lookup/99999999/").status_code == 404


def test_campo_critico_espera_a_secretaria(w: dict[str, Any]) -> None:
    proof = SimpleUploadedFile("certidao.png", PNG, content_type="image/png")
    asked = _ask(
        w, "lia",
        {"full_name": "Lia  Souza Prado", "birth_date": "2018-03-01", "proof_kind": "birth_certificate", "file": proof},
    )  # fmt: skip
    assert asked.status_code == 201, asked.json()
    body = asked.json()
    # O nascimento veio igual ao da ficha: não entra no pedido.
    assert body["pending_change"]["values"] == [{"field": "full_name", "value": "Lia Souza Prado"}]
    assert body["pending_change"]["has_proof"] is True and body["identity"]["full_name"] == "Lia Souza"
    again = _ask(w, "lia", {"mother_name": "Rita Souza"})
    assert again.status_code == 409 and again.json()["code"] == "change_request_pending"

    # Direção consulta pessoas, mas não altera o cadastro: não vê a fila.
    assert _call(w, "diana", "get", "/change-requests/").status_code == 403
    assert _call(w, "sara", "get", "/change-requests/summary/").json()["pending"] == 1
    row = _call(w, "sara", "get", "/change-requests/").json()["results"][0]
    assert (row["person_name"], row["requester_name"], row["is_self"]) == ("Lia Souza", "Rita Souza", False)
    assert row["registration_number"] and row["field_names"] == ["full_name"]
    detail = _call(w, "sara", "get", f"/change-requests/{row['id']}/").json()
    assert detail["values"] == [{"field": "full_name", "current": "Lia Souza", "requested": "Lia Souza Prado"}]
    assert detail["document"]["kind"] == "birth_certificate" and detail["requester_is_entitled"] is True

    done = _call(w, "sara", "post", f"/change-requests/{row['id']}/approve/")
    assert done.status_code == 200, done.json()
    assert done.json()["status"] == "approved" and done.json()["values"] == []
    twice = _call(w, "sara", "post", f"/change-requests/{row['id']}/approve/")
    assert twice.status_code == 409 and twice.json()["code"] == "change_request_closed"
    with _schema(w):
        # O aviso sai pelo evento, sem dizer de quem nem o quê.
        assert Person.objects.get(id=w["lia"]).full_name == "Lia Souza Prado"
        assert PersonChangeRequest.objects.get().changes == {}
        assert OutboxEvent.objects.filter(event_type="PersonChangeReviewed").count() == 1
        mail = EmailDelivery.objects.get()
        assert mail.user_id == w["users"]["rita"].id and "Lia" not in f"{mail.subject}{mail.body}"
    last = _call(w, "rita", "get", f"/portal/{w['lia']}/").json()["last_decision"]
    assert last["status"] == "approved" and last["fields_changed"] == ["full_name"]


def test_recusa_com_motivo_e_cancelamento(w: dict[str, Any]) -> None:
    assert _ask(w, "rita", {"full_name": "Rita Souza"}).json()["code"] == "nothing_changed"
    assert _ask(w, "rita", {"cpf": "11111111111"}).json()["code"] == "invalid_cpf"
    assert _ask(w, "rita", {"rg_state": "ZZ"}).json()["errors"]["rg_state"]
    no_kind = {"rg_number": "123", "file": SimpleUploadedFile("rg.png", PNG)}
    assert _ask(w, "rita", no_kind).status_code == 400
    assert _ask(w, "rita", {**no_kind, "file": SimpleUploadedFile("rg.png", PNG), "proof_kind": "medical_report"}).status_code == 400  # fmt: skip  # noqa: E501

    assert _ask(w, "rita", {"rg_number": "12.345", "rg_issuer": "SSP"}).status_code == 201
    pending = _call(w, "sara", "get", "/change-requests/").json()["results"][0]
    assert pending["is_self"] is True and pending["wards"] == ["Davi Souza", "Lia Souza"]
    reject = f"/change-requests/{pending['id']}/reject/"
    assert _call(w, "sara", "post", reject, {"reason": "não"}).status_code == 422
    refused = _call(w, "sara", "post", reject, {"reason": "Envie a foto do RG."})
    assert refused.json()["status"] == "rejected" and refused.json()["decided_by_name"]
    last = _call(w, "rita", "get", f"/portal/{w['rita']}/").json()["last_decision"]
    assert last["rejection_reason"] == "Envie a foto do RG."

    proof = SimpleUploadedFile("rg.png", PNG)
    created = _ask(w, "rita", {"rg_number": "12.345", "proof_kind": "rg", "file": proof}).json()["pending_change"]
    cancel = f"/portal/changes/{created['id']}/cancel/"
    assert _call(w, "nina", "post", cancel).status_code == 404
    assert _call(w, "rita", "post", cancel).status_code == 204
    assert _call(w, "rita", "post", cancel).status_code == 409
    with _schema(w):
        assert Person.objects.get(id=w["rita"]).rg_number == "" and not PersonDocument.objects.exists()
    assert _call(w, "sara", "get", "/change-requests/").json()["count"] == 0
    # O cancelado não foi decisão da escola: fica fora dos encerrados.
    assert _call(w, "sara", "get", "/change-requests/?status=closed").json()["count"] == 1


def test_cpf_de_outra_pessoa_so_aparece_para_a_secretaria(w: dict[str, Any]) -> None:
    with _schema(w):
        people.create_person(people.PersonInput(full_name="Outra Pessoa", cpf=OTHER_CPF))
    assert _ask(w, "rita", {"cpf": OTHER_CPF}).status_code == 201
    item = _call(w, "sara", "get", "/change-requests/").json()["results"][0]
    blocked = _call(w, "sara", "post", f"/change-requests/{item['id']}/approve/")
    assert blocked.status_code == 409 and blocked.json()["code"] == "person_cpf_exists"
    assert _call(w, "sara", "get", "/change-requests/summary/").json()["pending"] == 1


def test_guarda_que_mudou_e_dados_do_titular(w: dict[str, Any]) -> None:
    assert _ask(w, "lia", {"social_name": "Li"}).status_code == 201
    with _schema(w):
        GuardianshipLink.objects.filter(student_id=w["lia_student"]).update(valid_until=date(2020, 1, 1))
        item = PersonChangeRequest.objects.get()
    detail = _call(w, "sara", "get", f"/change-requests/{item.id}/").json()
    assert detail["requester_is_entitled"] is False
    with _schema(w):
        subject = data_subject(w["lia"])
        assert subject is not None
        report = str(personal_data.collect(subject))
        assert "Alterações pedidas no portal" in report and "Nome social" in report
        Student.objects.filter(id=w["lia_student"]).update(status="inactive")
        people.anonymize_person(w["lia"], reason="Pedido do titular, protocolo 1")
        assert not PersonChangeRequest.objects.exists()
