"""Porta ``SignatureProvider``: assinatura eletrônica de contratos (ADR-0018, spike C3.4).

O domínio (matrícula, C4) conversa só com esta porta e com os DTOs abaixo; nenhum tipo do
fornecedor atravessa a fronteira (ADR-0009).

O adaptador falso (``FakeSignatureProvider``) é obrigatório para testes, ambiente local e
demonstrações: guarda os envelopes em memória, simula a assinatura em ordem e emite webhooks
assinados por HMAC-SHA256, com a mesma verificação que os adaptadores reais terão de fazer.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol


class SignatureError(Exception):
    """Falha de uso da porta (envelope inexistente, ordem violada, webhook inválido)."""


class EnvelopeStatus(StrEnum):
    SENT = "sent"
    COMPLETED = "completed"
    REFUSED = "refused"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class SignerStatus(StrEnum):
    PENDING = "pending"
    VIEWED = "viewed"
    SIGNED = "signed"
    REFUSED = "refused"


class AuthMethod(StrEnum):
    """Autenticações do signatário além do e-mail (critério E3)."""

    EMAIL = "email"
    SMS = "sms"
    WHATSAPP = "whatsapp"
    SELFIE = "selfie"
    ID_DOCUMENT = "id_document"
    ICP_BRASIL = "icp_brasil"


class EventType(StrEnum):
    """Eventos de webhook exigidos pelo critério E2."""

    VIEWED = "viewed"
    SIGNED = "signed"
    REFUSED = "refused"
    EXPIRED = "expired"
    COMPLETED = "completed"


@dataclass(frozen=True, slots=True)
class SignerRequest:
    name: str
    email: str
    order: int
    auth_methods: tuple[AuthMethod, ...] = (AuthMethod.EMAIL,)
    phone: str = ""


@dataclass(frozen=True, slots=True)
class EnvelopeRequest:
    """Pedido de assinatura. ``external_ref`` é o id interno do contrato (idempotência)."""

    external_ref: str
    document_name: str
    document: bytes
    signers: tuple[SignerRequest, ...]
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class SignerState:
    signer_id: str
    email: str
    order: int
    status: SignerStatus = SignerStatus.PENDING
    signed_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class Envelope:
    envelope_id: str
    external_ref: str
    status: EnvelopeStatus
    signers: tuple[SignerState, ...]
    document_sha256: str


@dataclass(frozen=True, slots=True)
class WebhookEvent:
    envelope_id: str
    event: EventType
    signer_id: str
    occurred_at: datetime


@dataclass(frozen=True, slots=True)
class SignedArtifacts:
    """PDF assinado e log de evidências (critério E4), copiados para o S3 do tenant (ADR-0012)."""

    signed_pdf: bytes
    evidence: dict[str, object]


class SignatureProvider(Protocol):
    def create_envelope(self, request: EnvelopeRequest) -> Envelope: ...

    def get_envelope(self, envelope_id: str) -> Envelope: ...

    def cancel_envelope(self, envelope_id: str) -> Envelope: ...

    def parse_webhook(self, body: bytes, headers: Mapping[str, str]) -> WebhookEvent:
        """``headers`` não diferencia maiúsculas (``request.headers`` do Django)."""
        ...

    def download(self, envelope_id: str) -> SignedArtifacts: ...


SIGNATURE_HEADER = "X-Signature-SHA256"


def sign_payload(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _now() -> datetime:
    return datetime.now(tz=UTC)


@dataclass
class FakeSignatureProvider:
    """Adaptador em memória. ``sign``/``refuse``/``view``/``expire`` simulam o signatário."""

    webhook_secret: str = "fake-secret"  # noqa: S105 (segredo apenas do adaptador falso)
    envelopes: dict[str, Envelope] = field(default_factory=dict)
    documents: dict[str, bytes] = field(default_factory=dict)
    by_ref: dict[str, str] = field(default_factory=dict)
    outbox: list[tuple[bytes, dict[str, str]]] = field(default_factory=list)

    # --- porta ---------------------------------------------------------------------------
    def create_envelope(self, request: EnvelopeRequest) -> Envelope:
        if request.external_ref in self.by_ref:
            return self.envelopes[self.by_ref[request.external_ref]]
        if not request.signers:
            raise SignatureError("Envelope sem signatários.")
        orders = [s.order for s in request.signers]
        if len(set(orders)) != len(orders):
            raise SignatureError("Ordem de assinatura repetida.")
        envelope_id = uuid.uuid4().hex
        envelope = Envelope(
            envelope_id=envelope_id,
            external_ref=request.external_ref,
            status=EnvelopeStatus.SENT,
            signers=tuple(
                SignerState(signer_id=uuid.uuid4().hex, email=s.email, order=s.order)
                for s in sorted(request.signers, key=lambda s: s.order)
            ),
            document_sha256=hashlib.sha256(request.document).hexdigest(),
        )
        self.envelopes[envelope_id] = envelope
        self.documents[envelope_id] = request.document
        self.by_ref[request.external_ref] = envelope_id
        return envelope

    def get_envelope(self, envelope_id: str) -> Envelope:
        try:
            return self.envelopes[envelope_id]
        except KeyError as exc:
            raise SignatureError("Envelope não encontrado.") from exc

    def cancel_envelope(self, envelope_id: str) -> Envelope:
        envelope = self.get_envelope(envelope_id)
        if envelope.status != EnvelopeStatus.SENT:
            raise SignatureError("Só envelopes em andamento podem ser cancelados.")
        return self._store(replace(envelope, status=EnvelopeStatus.CANCELLED))

    def parse_webhook(self, body: bytes, headers: Mapping[str, str]) -> WebhookEvent:
        received = headers.get(SIGNATURE_HEADER, "")
        if not hmac.compare_digest(received, sign_payload(self.webhook_secret, body)):
            raise SignatureError("Assinatura do webhook inválida.")
        data = json.loads(body)
        return WebhookEvent(
            envelope_id=data["envelope_id"],
            event=EventType(data["event"]),
            signer_id=data.get("signer_id", ""),
            occurred_at=datetime.fromisoformat(data["occurred_at"]),
        )

    def download(self, envelope_id: str) -> SignedArtifacts:
        envelope = self.get_envelope(envelope_id)
        if envelope.status != EnvelopeStatus.COMPLETED:
            raise SignatureError("Documento ainda não assinado por todos.")
        return SignedArtifacts(
            signed_pdf=self.documents[envelope_id] + b"\n%FAKE-SIGNED",
            evidence={
                "envelope_id": envelope_id,
                "document_sha256": envelope.document_sha256,
                "signers": [
                    {"email": s.email, "signed_at": s.signed_at.isoformat() if s.signed_at else None, "ip": "127.0.0.1"}
                    for s in envelope.signers
                ],
            },
        )

    # --- simulação do signatário ---------------------------------------------------------
    def view(self, envelope_id: str, signer_id: str) -> None:
        self._update_signer(envelope_id, signer_id, SignerStatus.VIEWED, EventType.VIEWED)

    def sign(self, envelope_id: str, signer_id: str) -> None:
        envelope = self.get_envelope(envelope_id)
        signer = self._signer(envelope, signer_id)
        if any(s.order < signer.order and s.status != SignerStatus.SIGNED for s in envelope.signers):
            raise SignatureError("Há signatário anterior pendente.")
        envelope = self._update_signer(envelope_id, signer_id, SignerStatus.SIGNED, EventType.SIGNED)
        if all(s.status == SignerStatus.SIGNED for s in envelope.signers):
            self._store(replace(envelope, status=EnvelopeStatus.COMPLETED))
            self._emit(envelope_id, EventType.COMPLETED, "")

    def refuse(self, envelope_id: str, signer_id: str) -> None:
        envelope = self._update_signer(envelope_id, signer_id, SignerStatus.REFUSED, EventType.REFUSED)
        self._store(replace(envelope, status=EnvelopeStatus.REFUSED))

    def expire(self, envelope_id: str) -> None:
        envelope = self.get_envelope(envelope_id)
        self._store(replace(envelope, status=EnvelopeStatus.EXPIRED))
        self._emit(envelope_id, EventType.EXPIRED, "")

    # --- internos ------------------------------------------------------------------------
    def _store(self, envelope: Envelope) -> Envelope:
        self.envelopes[envelope.envelope_id] = envelope
        return envelope

    @staticmethod
    def _signer(envelope: Envelope, signer_id: str) -> SignerState:
        for signer in envelope.signers:
            if signer.signer_id == signer_id:
                return signer
        raise SignatureError("Signatário não encontrado.")

    def _update_signer(self, envelope_id: str, signer_id: str, status: SignerStatus, event: EventType) -> Envelope:
        envelope = self.get_envelope(envelope_id)
        if envelope.status != EnvelopeStatus.SENT:
            raise SignatureError("Envelope encerrado.")
        self._signer(envelope, signer_id)
        signed_at = _now() if status == SignerStatus.SIGNED else None
        signers = tuple(
            replace(s, status=status, signed_at=signed_at or s.signed_at) if s.signer_id == signer_id else s
            for s in envelope.signers
        )
        envelope = self._store(replace(envelope, signers=signers))
        self._emit(envelope_id, event, signer_id)
        return envelope

    def _emit(self, envelope_id: str, event: EventType, signer_id: str) -> None:
        body = json.dumps(
            {
                "envelope_id": envelope_id,
                "event": event.value,
                "signer_id": signer_id,
                "occurred_at": _now().isoformat(),
            }
        ).encode()
        self.outbox.append((body, {SIGNATURE_HEADER: sign_payload(self.webhook_secret, body)}))
