"""Contrato da porta ``SignatureProvider`` com o adaptador falso (ADR-0018, spike C3.4)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from apps.enrollment.adapters.signature import (
    SIGNATURE_HEADER,
    AuthMethod,
    EnvelopeRequest,
    EnvelopeStatus,
    EventType,
    FakeSignatureProvider,
    SignatureError,
    SignerRequest,
    SignerStatus,
)


def _request(ref: str = "contrato-1") -> EnvelopeRequest:
    return EnvelopeRequest(
        external_ref=ref,
        document_name="contrato.pdf",
        document=b"%PDF-1.7 contrato",
        signers=(
            SignerRequest(name="Escola", email="direcao@escola.test", order=2),
            SignerRequest(name="Responsável", email="resp@escola.test", order=1, auth_methods=(AuthMethod.WHATSAPP,)),
        ),
        expires_at=datetime.now(tz=UTC) + timedelta(days=7),
    )


def test_fluxo_completo_em_ordem_gera_webhooks_e_artefatos() -> None:
    provider = FakeSignatureProvider()
    envelope = provider.create_envelope(_request())
    first, second = envelope.signers
    assert first.email == "resp@escola.test"

    with pytest.raises(SignatureError):
        provider.sign(envelope.envelope_id, second.signer_id)
    with pytest.raises(SignatureError):
        provider.download(envelope.envelope_id)

    provider.view(envelope.envelope_id, first.signer_id)
    provider.sign(envelope.envelope_id, first.signer_id)
    provider.sign(envelope.envelope_id, second.signer_id)

    final = provider.get_envelope(envelope.envelope_id)
    assert final.status == EnvelopeStatus.COMPLETED
    assert all(s.status == SignerStatus.SIGNED and s.signed_at for s in final.signers)
    events = [provider.parse_webhook(body, headers).event for body, headers in provider.outbox]
    assert events == [EventType.VIEWED, EventType.SIGNED, EventType.SIGNED, EventType.COMPLETED]
    artifacts = provider.download(envelope.envelope_id)
    assert artifacts.evidence["document_sha256"] == envelope.document_sha256
    assert artifacts.signed_pdf.startswith(b"%PDF")


def test_criacao_idempotente_por_referencia_externa() -> None:
    provider = FakeSignatureProvider()
    assert provider.create_envelope(_request()) == provider.create_envelope(_request())
    assert len(provider.envelopes) == 1


def test_webhook_com_assinatura_invalida_e_rejeitado() -> None:
    provider = FakeSignatureProvider()
    envelope = provider.create_envelope(_request())
    provider.view(envelope.envelope_id, envelope.signers[0].signer_id)
    body, _ = provider.outbox[0]
    with pytest.raises(SignatureError):
        provider.parse_webhook(body, {SIGNATURE_HEADER: "0" * 64})
    with pytest.raises(SignatureError):
        provider.parse_webhook(body, {})


def test_recusa_expiracao_e_cancelamento_encerram_envelope() -> None:
    provider = FakeSignatureProvider()
    refused = provider.create_envelope(_request("a"))
    provider.refuse(refused.envelope_id, refused.signers[0].signer_id)
    assert provider.get_envelope(refused.envelope_id).status == EnvelopeStatus.REFUSED
    with pytest.raises(SignatureError):
        provider.sign(refused.envelope_id, refused.signers[0].signer_id)
    with pytest.raises(SignatureError):
        provider.cancel_envelope(refused.envelope_id)

    expired = provider.create_envelope(_request("b"))
    provider.expire(expired.envelope_id)
    assert provider.get_envelope(expired.envelope_id).status == EnvelopeStatus.EXPIRED

    cancelled = provider.create_envelope(_request("c"))
    assert provider.cancel_envelope(cancelled.envelope_id).status == EnvelopeStatus.CANCELLED


def test_validacoes_de_entrada() -> None:
    provider = FakeSignatureProvider()
    with pytest.raises(SignatureError):
        provider.get_envelope("x")
    base = _request()
    with pytest.raises(SignatureError):
        provider.create_envelope(EnvelopeRequest("z", "d", b"", (), base.expires_at))
    dup = (base.signers[0], SignerRequest(name="Outro", email="o@escola.test", order=2))
    with pytest.raises(SignatureError):
        provider.create_envelope(EnvelopeRequest("y", "d", b"", dup, base.expires_at))
    envelope = provider.create_envelope(base)
    with pytest.raises(SignatureError):
        provider.view(envelope.envelope_id, "desconhecido")
