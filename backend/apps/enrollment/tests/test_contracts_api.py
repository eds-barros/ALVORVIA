"""Exigências da matrícula: documentos, contrato e webhook (HU-MAT-003, RF-MAT-006, RN-MAT-006)."""

from __future__ import annotations

import json
import uuid
from datetime import timedelta
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.core.models import IntegrationConfig, OutboxEvent
from apps.documents.interfaces import UploadedFile, read_document, versions_of
from apps.enrollment import contracts, tasks
from apps.enrollment.adapters.registry import active_config, fake_provider, provider_for
from apps.enrollment.adapters.signature import SIGNATURE_HEADER, SignatureError
from apps.enrollment.adapters.zapsign import ZapSignProvider
from apps.enrollment.models import Contract, EnrollmentDocumentCheck
from apps.enrollment.tests.test_enrollment_api import (  # noqa: F401
    ACTOR,
    BASE,
    _enroll,
    _member,
    _post,
    _session,
    world,
)
from apps.institution import services as institution
from apps.people import services as people
from apps.people.models import Person, Student

pytestmark = pytest.mark.postgres

BODY = (
    "# Partes\n{{instituicao_razao_social}} e {{responsavel_nome}}, CPF {{responsavel_cpf}}.\n\n"
    "Turma {{ turma }}, R$ 10."
)
PDF = b"%PDF-1.7 assinado"


@pytest.fixture
def ready(api: Any, world: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    """Mundo com exigências ligadas, modelo publicado, provedor falso e matrícula pendente."""
    tenant = world["tenant"]
    fake_provider().__init__()  # type: ignore[misc]
    call_command("configure_signature", schema=tenant.schema_name)
    with schema_context(tenant.schema_name):
        for code in ("enrollment.require_documents", "enrollment.require_contract"):
            institution.set_parameter(code, True, unit_id=None, actor_id=ACTOR)
        Person.objects.filter(id=world["mother"]).update(cpf="52998224725", email="rita@example.com")
        child_person = Student.objects.get(id=world["child"]).person_id
    host = _session(api, tenant, _member(tenant, make_member, "director"))
    published = _post(api, host, "/contract-template/", {"title": "Contrato", "body": BODY})
    assert published.status_code == 201, published.json()
    enrollment = _enroll(api, host, world, "child", "mother").json()
    return {**world, "host": host, "enrollment": enrollment["id"], "child_person": child_person}


def _reqs(api: Any, w: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = api.get(f"{BASE}/enrollments/{w['enrollment']}/requirements/", HTTP_HOST=w["host"]).json()
    return body


def _contract(api: Any, w: dict[str, Any], *, electronic: bool) -> str:
    created = _post(api, w["host"], f"/enrollments/{w['enrollment']}/contract/", {"electronic": electronic})
    assert created.status_code == 201, created.json()
    return str(created.json()["contracts"][0]["id"])


def _upload(api: Any, w: dict[str, Any], contract_id: str, data: bytes = PDF) -> Any:
    return api.post(
        f"{BASE}/contracts/{contract_id}/sign-on-paper/",
        {"file": SimpleUploadedFile("c.pdf", data)},
        format="multipart",
        HTTP_HOST=w["host"],
    )


def test_documentos_exigidos_conferidos_ou_dispensados(api: Any, ready: dict[str, Any], make_member: Any) -> None:
    host, tenant = ready["host"], ready["tenant"]
    kinds = [k["value"] for k in api.get(f"{BASE}/document-requirements/", HTTP_HOST=host).json()["kinds"]]
    assert "rg" in kinds and "medical_report" not in kinds
    for kind, holder in (("birth_certificate", "student"), ("cpf", "financial_guardian")):
        assert _post(api, host, "/document-requirements/", {"kind": kind, "holder": holder}).status_code == 201
    duplicate = _post(api, host, "/document-requirements/", {"kind": "cpf", "holder": "financial_guardian"})
    assert (duplicate.status_code, duplicate.json()["code"]) == (409, "requirement_duplicate")
    sensitive = _post(api, host, "/document-requirements/", {"kind": "medical_report", "holder": "student"})
    assert sensitive.status_code == 422
    ghost = {"kind": "rg", "holder": "student", "program_id": str(uuid.uuid4())}
    assert _post(api, host, "/document-requirements/", ghost).status_code == 422
    _upload(api, ready, _contract(api, ready, electronic=False))

    docs = _reqs(api, ready)["documents"]
    assert [(d["kind"], d["person_name"], d["status"]) for d in docs] == [
        ("birth_certificate", "Lia Souza", "missing"),
        ("cpf", "Rita Souza", "missing"),
    ]
    blocked = _post(api, host, f"/enrollments/{ready['enrollment']}/confirm/")
    assert (blocked.status_code, blocked.json()["code"]) == (409, "enrollment_requirements_pending")
    assert len(blocked.json()["errors"]["requirements"]) == 2

    with schema_context(tenant.schema_name):
        item = people.add_person_document(
            ready["child_person"], people.PersonDocumentInput(kind="birth_certificate"), UploadedFile("c.pdf", PDF)
        )
    assert _reqs(api, ready)["documents"][0]["status"] == "pending"
    with schema_context(tenant.schema_name):
        people.review_document(item.id, approve=True, reason="", actor_id=ACTOR)
        type(item).objects.filter(id=item.id).update(expires_on=timezone.localdate() - timedelta(days=1))
    assert _reqs(api, ready)["documents"][0]["status"] == "expired"
    with schema_context(tenant.schema_name):
        type(item).objects.filter(id=item.id).update(expires_on=None)

    waiver = f"/enrollments/{ready['enrollment']}/requirements/{docs[1]['requirement_id']}/waiver/"
    assert _post(api, host, waiver, {"reason": "x"}).status_code == 422
    secretary = _session(api, tenant, _member(tenant, make_member, "secretary"))
    assert _post(api, secretary, waiver, {"reason": "Entrega em mãos"}).status_code == 403
    ready["host"] = host = _session(api, tenant, _member(tenant, make_member, "director"))
    waived = _post(api, host, waiver, {"reason": "Entrega em mãos"})
    assert waived.status_code == 200 and waived.json()["pending"] == []
    assert _post(api, host, waiver, {"reason": "Entrega em mãos"}).status_code == 409
    assert api.delete(f"{BASE}{waiver}", HTTP_HOST=host).status_code == 204
    assert api.delete(f"{BASE}{waiver}", HTTP_HOST=host).status_code == 404
    assert _reqs(api, ready)["pending"] == ["CPF (Rita Souza)"]
    _post(api, host, waiver, {"reason": "Entrega em mãos"})

    assert _post(api, host, f"/enrollments/{ready['enrollment']}/confirm/").status_code == 200
    # Mudar a configuração depois não altera o retrato da matrícula efetivada.
    removed = f"{BASE}/document-requirements/{docs[0]['requirement_id']}/"
    assert api.delete(removed, HTTP_HOST=host).status_code == 204
    assert api.delete(removed, HTTP_HOST=host).status_code == 404
    assert sorted(d["status"] for d in _reqs(api, ready)["documents"]) == ["verified", "waived"]
    with schema_context(tenant.schema_name):
        assert EnrollmentDocumentCheck.objects.get(status="verified").person_document_id == item.id


def test_assinatura_eletronica_pelo_webhook(api: Any, ready: dict[str, Any]) -> None:
    host, tenant = ready["host"], ready["tenant"]
    contract_id = _contract(api, ready, electronic=True)
    again = _post(api, host, f"/enrollments/{ready['enrollment']}/contract/", {"electronic": True})
    assert (again.status_code, again.json()["code"]) == (409, "contract_exists")
    assert _reqs(api, ready)["contracts"][0]["status"] == "sent"

    with schema_context(tenant.schema_name):
        contract = Contract.objects.get(id=contract_id)
        token = IntegrationConfig.objects.get(is_active=True).webhook_token
        assert b"%PDF-" in read_document(contract.document_id, version=1)[:10]
    provider = fake_provider()
    signer = provider.get_envelope(contract.external_id).signers[0]
    assert signer.email == "rita@example.com"
    provider.outbox.clear()
    provider.sign(contract.external_id, signer.signer_id)
    body, headers = provider.outbox[-1]

    def hook(path: str, signature: str, payload: bytes = body) -> int:
        api.credentials()
        response = api.generic(
            "POST", f"/api/v1/webhooks/{path}/", payload, content_type="application/json", HTTP_HOST=host,
            headers={SIGNATURE_HEADER: signature},
        )  # fmt: skip
        return int(response.status_code)

    good = headers[SIGNATURE_HEADER]
    assert hook("fake/errado", good) == 404
    assert hook(f"clicksign/{token}", good) == 404
    assert hook(f"fake/{token}", "0" * 64) == 401
    with schema_context(tenant.schema_name):
        assert Contract.objects.get(id=contract_id).status == "sent"
    assert hook(f"fake/{token}", good) == 200
    assert hook(f"fake/{token}", good) == 200  # entrega repetida não duplica nada
    with schema_context(tenant.schema_name):
        contract.refresh_from_db()
        assert contract.status == "signed" and contract.evidence["envelope_id"] == contract.external_id
        versions = versions_of(contract.document_id)
        assert [v.version for v in versions] == [2, 1]
        assert versions[0].document.owner_id == ready["child"]
        event = OutboxEvent.objects.get(event_type="ContractSigned")
        assert "rita" not in str(event.payload).lower()


def test_simulacao_recusa_e_efetivacao(api: Any, ready: dict[str, Any], settings: Any) -> None:
    host = ready["host"]
    first = _contract(api, ready, electronic=True)
    _post(api, host, f"/contracts/{first}/simulate/", {"refuse": True})
    assert _reqs(api, ready)["contracts"][0]["status"] == "refused"
    assert _post(api, host, f"/contracts/{first}/simulate/").status_code == 409
    blocked = _post(api, host, f"/enrollments/{ready['enrollment']}/confirm/")
    assert blocked.json()["errors"]["requirements"] == ["Assinatura do contrato"]

    second = _contract(api, ready, electronic=True)
    fake_provider().__init__()  # type: ignore[misc]  # reinício da API perde a memória do adaptador
    assert _post(api, host, f"/contracts/{second}/simulate/").status_code == 200
    listed = api.get(f"{BASE}/enrollments/", HTTP_HOST=host).json()["results"]
    assert listed[0]["contract_status"] == "signed"
    link = _post(api, host, f"/contracts/{second}/download/").json()
    assert "contrato-assinado" in link["filename"]
    assert _post(api, host, f"/enrollments/{ready['enrollment']}/confirm/").status_code == 200
    late = _post(api, host, f"/contracts/{second}/cancel/", {"reason": "Tarde"})
    assert (late.status_code, late.json()["code"]) == (409, "enrollment_not_pending")

    settings.SIGNATURE_ALLOW_FAKE = False
    assert _post(api, host, f"/contracts/{second}/simulate/").status_code == 404
    assert _reqs(api, ready)["electronic_available"] is False
    with pytest.raises(CommandError):
        call_command("configure_signature", schema=ready["tenant"].schema_name)


def test_provedor_fora_do_ar_tenta_de_novo_e_avisa(
    api: Any, ready: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    host, tenant = ready["host"], ready["tenant"]

    def down(request: Any) -> None:
        raise SignatureError("fora do ar")

    monkeypatch.setattr(fake_provider(), "create_envelope", down)
    contract_id = _contract(api, ready, electronic=True)
    with schema_context(tenant.schema_name):
        contract = Contract.objects.get(id=contract_id)
        assert (contract.status, contract.attempts) == ("queued", 1)
        assert contract.next_attempt_at is not None and contract.next_attempt_at > timezone.now()
        assert contracts.due_contracts() == []
        for _ in range(contracts.MAX_ATTEMPTS - 1):
            Contract.objects.update(next_attempt_at=timezone.now())
            assert contracts.due_contracts() == [contract.id]
            contracts.process(contract.id)
        contract.refresh_from_db()
        assert (contract.status, contract.last_error) == ("failed", "SignatureError")
        assert contracts.due_contracts() == []
    assert _post(api, host, f"/contracts/{contract_id}/simulate/").status_code == 409
    monkeypatch.undo()
    assert _post(api, host, f"/contracts/{contract_id}/resend/").status_code == 200
    assert _reqs(api, ready)["contracts"][0]["status"] == "sent"
    assert _post(api, host, f"/contracts/{contract_id}/resend/").status_code == 409


def test_varredura_consulta_quando_o_aviso_se_perde(api: Any, ready: dict[str, Any]) -> None:
    tenant = ready["tenant"]
    contract_id = _contract(api, ready, electronic=True)
    with schema_context(tenant.schema_name):
        contract = Contract.objects.get(id=contract_id)
        fake_provider().sign(
            contract.external_id, fake_provider().get_envelope(contract.external_id).signers[0].signer_id
        )
        # Documento trocado no provedor não é aceito.
        Contract.objects.update(document_sha256="0" * 64)
        assert contracts.process(contract.id) == "sent"
        contract.refresh_from_db()
        assert contract.last_error == "SignatureError"
        original = fake_provider().get_envelope(contract.external_id).document_sha256
        Contract.objects.update(document_sha256=original, next_attempt_at=timezone.now())
    tasks.process_contracts_all_tenants()
    with schema_context(tenant.schema_name):
        contract.refresh_from_db()
        assert contract.status == "signed"
        # Vale a data da assinatura, não a da consulta.
        assert contract.signed_at == fake_provider().get_envelope(contract.external_id).signers[0].signed_at


def test_papel_exige_arquivo_e_cancelamentos(api: Any, ready: dict[str, Any]) -> None:
    host, tenant = ready["host"], ready["tenant"]
    paper = _contract(api, ready, electronic=False)
    assert _upload(api, ready, paper, b"MZ executavel").status_code == 422
    assert _reqs(api, ready)["contracts"][0]["status"] == "sent"
    assert _upload(api, ready, paper).status_code == 200
    assert _upload(api, ready, paper).status_code == 409
    # Assinado por engano: cancela, com motivo, e gera outro.
    assert _post(api, host, f"/contracts/{paper}/cancel/", {"reason": "Arquivo errado"}).status_code == 200
    assert _post(api, host, f"/contracts/{paper}/cancel/", {"reason": "Arquivo errado"}).status_code == 409

    electronic = _contract(api, ready, electronic=True)
    assert _upload(api, ready, electronic).status_code == 409
    cancelled = _post(api, host, f"/enrollments/{ready['enrollment']}/cancel/", {"reason": "Desistência"})
    assert cancelled.status_code == 200
    with schema_context(tenant.schema_name):
        contract = Contract.objects.get(id=electronic)
        assert (contract.status, contract.provider_cancel_pending) == ("cancelled", False)
        assert fake_provider().get_envelope(contract.external_id).status == "cancelled"
        assert contracts.process(uuid.UUID(paper)) == "cancelled"
        assert AuditEntry.objects.filter(entity_id=electronic).count() == 3
    closed = _post(api, host, f"/enrollments/{ready['enrollment']}/contract/", {"electronic": False})
    assert closed.json()["code"] == "enrollment_not_pending"


def test_modelo_e_dados_obrigatorios(api: Any, ready: dict[str, Any]) -> None:
    host, tenant = ready["host"], ready["tenant"]
    for body in ("{{campo_inexistente}}", "{{aluno_nome"):
        bad = _post(api, host, "/contract-template/", {"title": "x", "body": body})
        assert (bad.status_code, bad.json()["code"]) == (422, "contract_template_invalid")
    second = _post(api, host, "/contract-template/", {"title": "Contrato", "body": "{{responsavel_endereco}}"})
    assert second.json()["version"] == 2
    path = f"/enrollments/{ready['enrollment']}/contract/"
    missing = _post(api, host, path, {"electronic": False})
    assert (missing.status_code, missing.json()["code"]) == (422, "contract_data_missing")
    assert "Endereço" in missing.json()["detail"]

    _post(api, host, "/contract-template/", {"title": "Contrato", "body": BODY})
    with schema_context(tenant.schema_name):
        Person.objects.filter(id=ready["mother"]).update(email="")
    assert _post(api, host, path, {"electronic": True}).json()["code"] == "contract_signer_email_missing"
    with schema_context(tenant.schema_name):
        IntegrationConfig.objects.update(is_active=False)
    assert _post(api, host, path, {"electronic": True}).json()["code"] == "signature_provider_missing"


def test_escopo_e_permissoes(api: Any, ready: dict[str, Any], make_member: Any) -> None:
    tenant = ready["tenant"]
    contract_id = _contract(api, ready, electronic=False)
    host = _session(api, tenant, _member(tenant, make_member, "secretary", unit_id=ready["other"]))
    assert _post(api, host, f"/contracts/{contract_id}/download/").status_code == 404
    assert api.get(f"{BASE}/enrollments/{ready['enrollment']}/requirements/", HTTP_HOST=host).status_code == 404
    assert api.get(f"{BASE}/contract-template/", HTTP_HOST=host).status_code == 403
    host = _session(api, tenant, _member(tenant, make_member, "counselor"))
    assert api.get(f"{BASE}/enrollments/{ready['enrollment']}/requirements/", HTTP_HOST=host).status_code == 200
    assert _post(api, host, f"/contracts/{contract_id}/download/").status_code == 403


def test_aluno_adulto_responde_por_si_uma_vez(api: Any, ready: dict[str, Any]) -> None:
    host = ready["host"]
    for holder in ("student", "financial_guardian"):
        _post(api, host, "/document-requirements/", {"kind": "rg", "holder": holder})
    enrollment = _enroll(api, host, ready, "adult", "adult_person", over_capacity_reason="Teste").json()
    docs = _reqs(api, {**ready, "enrollment": enrollment["id"]})["documents"]
    assert [(d["kind"], d["person_name"]) for d in docs] == [("rg", "Caio Adulto")]


def test_mostra_o_email_que_recebe_o_contrato(api: Any, ready: dict[str, Any]) -> None:
    signer = _reqs(api, ready)["signer"]
    assert (signer["name"], signer["email"]) == ("Rita Souza", "rita@example.com")
    # O e-mail dos contatos tem prioridade sobre o de Dados pessoais, na tela e no envio.
    with schema_context(ready["tenant"].schema_name):
        people.set_contacts(ready["mother"], [people.ContactInput("email", "contato@example.com", True)])
    assert _reqs(api, ready)["signer"]["email"] == "contato@example.com"
    contract_id = _contract(api, ready, electronic=True)
    with schema_context(ready["tenant"].schema_name):
        external_id = Contract.objects.get(id=contract_id).external_id
    assert fake_provider().get_envelope(external_id).signers[0].email == "contato@example.com"


def test_prazo_vencido_encerra_nos_dois_lados(api: Any, ready: dict[str, Any]) -> None:
    contract_id = _contract(api, ready, electronic=True)
    with schema_context(ready["tenant"].schema_name):
        contract = Contract.objects.get(id=contract_id)
        Contract.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        assert contracts.process(contract.id) == "expired"
        assert fake_provider().get_envelope(contract.external_id).status == "cancelled"
    assert _contract(api, ready, electronic=True) != contract_id


def test_configura_a_zapsign_sem_expor_a_chave(
    api: Any, ready: dict[str, Any], settings: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    schema = ready["tenant"].schema_name
    settings.ALVORVIA_PUBLIC_SCHEME = "http"  # endereço local: nada é cadastrado na ZapSign
    with pytest.raises(CommandError):
        call_command("configure_signature", schema=schema, provider="zapsign", token_env="SEM_CHAVE")
    monkeypatch.setenv("CHAVE_ZAPSIGN", "chave-de-teste")
    with pytest.raises(CommandError):
        call_command(
            "configure_signature", schema=schema, provider="zapsign", token_env="CHAVE_ZAPSIGN", production=True
        )
    call_command("configure_signature", schema=schema, provider="zapsign", token_env="CHAVE_ZAPSIGN")
    assert "chave-de-teste" not in capsys.readouterr().out
    with schema_context(schema):
        assert provider_for("zapsign").api_token == "chave-de-teste"  # type: ignore[attr-defined]
        IntegrationConfig.objects.filter(is_active=True).update(is_sandbox=False)
        assert active_config() is None  # produção bloqueada até a homologação


def test_configurar_cadastra_o_aviso_e_troca_o_anterior(
    ready: dict[str, Any], settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    schema, calls = ready["tenant"].schema_name, []
    ids = iter((1, 2))

    def register(self: Any, url: str) -> int:
        calls.append(url)
        return next(ids)

    monkeypatch.setattr(ZapSignProvider, "register_webhook", register)
    monkeypatch.setattr(ZapSignProvider, "remove_webhook", lambda self, item: calls.append(item))
    monkeypatch.setenv("CHAVE_ZAPSIGN", "chave-de-teste")
    settings.ALVORVIA_PUBLIC_SCHEME = "https"

    def configure() -> IntegrationConfig:
        call_command("configure_signature", schema=schema, provider="zapsign", token_env="CHAVE_ZAPSIGN")
        with schema_context(schema):
            return IntegrationConfig.objects.get(is_active=True, kind="signature")

    first = configure()
    assert calls[0].startswith("https://") and calls[0].endswith(f"/api/v1/webhooks/zapsign/{first.webhook_token}/")
    second = configure()
    assert calls[2] == 1 and json.loads(second.encrypted_credentials)["webhook_id"] == 2

    def refuse(self: Any, url: str) -> int:
        raise SignatureError("http_403")

    monkeypatch.setattr(ZapSignProvider, "register_webhook", refuse)
    with pytest.raises(CommandError, match="Nada foi alterado"):
        configure()
    with schema_context(schema):
        assert IntegrationConfig.objects.get(is_active=True, kind="signature").id == second.id
