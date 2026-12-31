"""Adaptador da ZapSign, sem rede: respostas no formato visto no ambiente de testes (ADR-0018)."""

from __future__ import annotations

import base64
import io
import json
import urllib.error
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from apps.enrollment.adapters import zapsign
from apps.enrollment.adapters.signature import (
    AuthMethod,
    EnvelopeRequest,
    EnvelopeStatus,
    EventType,
    SignatureError,
    SignerRequest,
)

SIGNED_URL = "https://zapsign.s3.amazonaws.com/sandbox/assinado.pdf?X-Amz=1"
provider = zapsign.ZapSignProvider("chave", "segredo", True)
REQUEST = EnvelopeRequest(
    "contrato-1", "contrato.pdf", b"%PDF-1.7", (SignerRequest("Rita Souza", "rita@example.com", 1),),
    datetime.now(tz=UTC) + timedelta(days=7),
)  # fmt: skip


def doc(**changes: Any) -> dict[str, Any]:
    signer = {
        "token": "s-1", "status": "new", "name": "Rita Souza", "email": "rita@example.com", "signed_at": None,
        "auth_mode": "assinaturaTela-tokenEmail", "ip": None, "selfie_photo_url": "",
    }  # fmt: skip
    base = {
        "token": "d-1", "external_id": "contrato-1", "status": "pending", "deleted": False, "signed_file": None,
        "original_file_hash": "abc", "signers": [signer | changes.pop("signer", {})],
    }  # fmt: skip
    return base | changes


class Server:
    def __init__(self, routes: dict[str, Any]) -> None:
        self.routes = routes
        self.sent: list[Any] = []

    def open(self, request: Any, timeout: float) -> Any:
        self.sent.append(request)
        path = request.full_url.removeprefix(zapsign.SANDBOX_URL).split("?")[0]
        answer = self.routes[f"{request.get_method()} {path}"]
        if isinstance(answer, int):
            raise urllib.error.HTTPError(request.full_url, answer, "x", {}, io.BytesIO(b"rita@example.com"))  # type: ignore[arg-type]
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(answer if isinstance(answer, bytes) else json.dumps(answer).encode())


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch) -> Any:
    def start(routes: dict[str, Any]) -> Server:
        server = Server(routes)
        monkeypatch.setattr(zapsign, "_opener", server)
        return server

    return start


def test_envia_com_codigo_por_email_e_dados_travados(serve: Any) -> None:
    server = serve({"GET /docs/": {"results": []}, "POST /docs/": doc()})
    envelope = provider.create_envelope(REQUEST)
    assert (envelope.envelope_id, envelope.status, envelope.document_sha256) == ("d-1", EnvelopeStatus.SENT, "abc")
    body = json.loads(server.sent[-1].data)
    assert base64.b64decode(body["base64_pdf"]) == b"%PDF-1.7"
    signer = body["signers"][0]
    assert signer["auth_mode"] == "assinaturaTela-tokenEmail"
    assert signer["lock_email"] and signer["lock_name"] and signer["send_automatic_email"]
    assert "chave" not in repr(provider)


def test_repetir_o_envio_reaproveita_o_documento(serve: Any) -> None:
    # A listagem não filtra pela referência: outro contrato do mesmo responsável não pode ser confundido.
    rows = [{"token": "d-9", "external_id": "outro"}, {"token": "d-1", "external_id": "contrato-1"}]
    server = serve({"GET /docs/": {"results": rows}, "GET /docs/d-1/": doc()})
    assert provider.create_envelope(REQUEST).envelope_id == "d-1"
    assert [r.method for r in server.sent] == ["GET", "GET"]


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"status": "signed"}, EnvelopeStatus.COMPLETED),
        ({"status": "recusado"}, EnvelopeStatus.REFUSED),
        ({"deleted": True}, EnvelopeStatus.CANCELLED),
    ],
)
def test_situacoes(serve: Any, changes: dict[str, Any], expected: EnvelopeStatus) -> None:
    serve({"GET /docs/d-1/": doc(**changes)})
    assert provider.get_envelope("d-1").status == expected


@pytest.mark.parametrize("answer", [401, 500, TimeoutError(), b"<html>", {"status": "novidade"}, []])
def test_falhas_viram_erro_da_porta_sem_dados_pessoais(serve: Any, answer: Any) -> None:
    serve({"GET /docs/d-1/": answer})
    with pytest.raises(SignatureError) as error:
        provider.get_envelope("d-1")
    assert "rita" not in str(error.value)


def test_cancela(serve: Any) -> None:
    server = serve({"POST /refuse/": {"message": "ok"}, "GET /docs/d-1/": doc(status="recusado")})
    assert provider.cancel_envelope("d-1").status == EnvelopeStatus.REFUSED
    assert json.loads(server.sent[0].data)["doc_token"] == "d-1"


def test_baixa_o_assinado_sem_enviar_a_chave(serve: Any) -> None:
    signed = doc(status="signed", signed_file=SIGNED_URL, signer={"signed_at": "2026-12-29T10:00:00Z", "ip": "1.2.3.4"})
    server = serve({"GET /docs/d-1/": signed, f"GET {SIGNED_URL.split('?')[0]}": b"%PDF-1.7 assinado"})
    artifacts = provider.download("d-1")
    assert artifacts.signed_pdf.endswith(b"assinado")
    signers: Any = artifacts.evidence["signers"]
    assert signers[0]["ip"] == "1.2.3.4" and "selfie_photo_url" not in signers[0]
    assert not server.sent[-1].has_header("Authorization")


@pytest.mark.parametrize(
    "url", [None, "http://zapsign.s3.amazonaws.com/a", "https://169.254.169.254/x", "file:///c:/x"]
)
def test_nao_baixa_de_endereco_estranho(serve: Any, url: str | None) -> None:
    serve({"GET /docs/d-1/": doc(status="signed", signed_file=url)})
    with pytest.raises(SignatureError):
        provider.download("d-1")


def test_cadastra_e_remove_o_aviso(serve: Any) -> None:
    server = serve({"POST /user/company/webhook/": {"id": 7}, "DELETE /user/company/webhook/delete/": b""})
    assert provider.register_webhook("https://a.example/x/") == 7
    provider.remove_webhook(7)
    sent = [json.loads(r.data) for r in server.sent]
    assert sent[0]["headers"] == [{"name": zapsign.WEBHOOK_HEADER, "value": "segredo"}]
    assert (sent[0]["url"], sent[1]) == ("https://a.example/x/", {"id": 7})
    serve({"POST /user/company/webhook/": {}})
    with pytest.raises(SignatureError):
        provider.register_webhook("https://a.example/x/")


def test_aviso_exige_o_segredo() -> None:
    body = json.dumps(doc(status="signed") | {"event_type": "doc_signed"}).encode()
    event = provider.parse_webhook(body, {zapsign.WEBHOOK_HEADER: "segredo"})
    assert (event.envelope_id, event.event) == ("d-1", EventType.SIGNED)
    bad: list[tuple[bytes, dict[str, str]]] = [
        (body, {}), (body, {zapsign.WEBHOOK_HEADER: "errádo"}), (b"[]", {zapsign.WEBHOOK_HEADER: "segredo"}),
    ]  # fmt: skip
    for payload, headers in bad:
        with pytest.raises(SignatureError):
            provider.parse_webhook(payload, headers)
    with pytest.raises(SignatureError):  # sem segredo configurado, nada é aceito
        zapsign.ZapSignProvider("chave", "", True).parse_webhook(body, {})


def test_autenticacao_nao_suportada(serve: Any) -> None:
    serve({})
    signer = SignerRequest("Rita", "rita@example.com", 1, auth_methods=(AuthMethod.SELFIE,))
    with pytest.raises(SignatureError):
        provider.create_envelope(EnvelopeRequest("x", "x", b"", (signer,), REQUEST.expires_at))
