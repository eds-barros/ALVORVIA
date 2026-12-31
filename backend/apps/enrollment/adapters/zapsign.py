"""Adaptador da ZapSign (API v1), conferido no ambiente de testes em 2026-12-29 (ADR-0018).

A produção fica bloqueada em ``settings.SIGNATURE_ALLOW_PRODUCTION`` até a homologação.
Detalhes e diferenças em relação à documentação: docs/arquitetura/integracoes/zapsign.md.
"""

from __future__ import annotations

import base64
import hmac
import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

from django.conf import settings

from apps.enrollment.adapters.signature import (
    AuthMethod,
    Envelope,
    EnvelopeRequest,
    EnvelopeStatus,
    EventType,
    SignatureError,
    SignedArtifacts,
    SignerRequest,
    SignerState,
    SignerStatus,
    WebhookEvent,
)

SANDBOX_URL = "https://sandbox.api.zapsign.com.br/api/v1"
PRODUCTION_URL = "https://api.zapsign.com.br/api/v1"
WEBHOOK_HEADER = "X-Webhook-Token"
MAX_PDF_BYTES = 30 * 1024 * 1024
# O PDF assinado vem por um link temporário do armazenamento da ZapSign.
_FILE_HOSTS = (".amazonaws.com", ".zapsign.com.br")

_STATUS = {
    "pending": EnvelopeStatus.SENT,
    "signed": EnvelopeStatus.COMPLETED,
    # A API responde "recusado", tanto na recusa quanto no cancelamento; a documentação cita as outras formas.
    "recusado": EnvelopeStatus.REFUSED,
    "refused": EnvelopeStatus.REFUSED,
    "rejected": EnvelopeStatus.REFUSED,
}
_SIGNER_STATUS = {"new": SignerStatus.PENDING, "link-opened": SignerStatus.VIEWED, "signed": SignerStatus.SIGNED}
_EVENTS = {
    "doc_signed": EventType.SIGNED,
    "doc_refused": EventType.REFUSED,
    "doc_expired": EventType.EXPIRED,
}
_AUTH = {
    AuthMethod.EMAIL: "assinaturaTela-tokenEmail",
    AuthMethod.SMS: "assinaturaTela-tokenSms",
    AuthMethod.WHATSAPP: "assinaturaTela-tokenWhatsapp",
    AuthMethod.ICP_BRASIL: "certificadoDigital",
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A chave de acesso vai no cabeçalho: nunca seguir para outro endereço."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def _read(request: urllib.request.Request, limit: int = MAX_PDF_BYTES) -> bytes:
    try:
        with _opener.open(request, timeout=settings.SIGNATURE_TIMEOUT_SECONDS) as response:
            data: bytes = response.read(limit + 1)
    except urllib.error.HTTPError as exc:
        # O texto do erro pode repetir dados do signatário; só o código HTTP segue adiante.
        raise SignatureError(f"http_{exc.code}") from None
    except (urllib.error.URLError, OSError) as exc:
        raise SignatureError(type(exc).__name__) from None
    if len(data) > limit:
        raise SignatureError("response_too_large")
    return data


def _when(value: object) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _envelope(data: Mapping[str, Any]) -> Envelope:
    try:
        status = EnvelopeStatus.CANCELLED if data.get("deleted") else _STATUS[str(data["status"])]
        return Envelope(
            envelope_id=str(data["token"]),
            external_ref=str(data.get("external_id") or ""),
            status=status,
            signers=tuple(
                SignerState(
                    signer_id=str(s["token"]),
                    email=str(s.get("email") or ""),
                    order=int(s.get("order_group") or n),
                    status=_SIGNER_STATUS.get(str(s.get("status")), SignerStatus.PENDING),
                    signed_at=_when(s.get("signed_at")),
                )
                for n, s in enumerate(data["signers"], start=1)
            ),
            document_sha256=str(data.get("original_file_hash") or ""),
        )
    except (KeyError, TypeError, ValueError):
        raise SignatureError("invalid_response") from None


def _signer(signer: SignerRequest) -> dict[str, Any]:
    if len(signer.auth_methods) != 1 or signer.auth_methods[0] not in _AUTH:
        raise SignatureError("Autenticação do signatário não suportada.")
    return {
        "name": signer.name,
        "email": signer.email,
        "auth_mode": _AUTH[signer.auth_methods[0]],
        "order_group": signer.order,
        "send_automatic_email": True,
        # O signatário é o do contrato: não pode trocar o nome nem o e-mail que recebe o código.
        "lock_name": True,
        "lock_email": True,
    }


@dataclass(frozen=True, slots=True, repr=False)
class ZapSignProvider:
    api_token: str
    webhook_secret: str
    is_sandbox: bool

    def _send(self, method: str, path: str, body: dict[str, Any] | None = None) -> bytes:
        base = SANDBOX_URL if self.is_sandbox else PRODUCTION_URL
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "User-Agent": settings.SIGNATURE_USER_AGENT,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        payload = None if body is None else json.dumps(body).encode()
        return _read(urllib.request.Request(f"{base}{path}", data=payload, headers=headers, method=method))  # noqa: S310 (base fixa em https)

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            data = json.loads(self._send(method, path, body))
        except ValueError:
            raise SignatureError("invalid_response") from None
        if not isinstance(data, dict):
            raise SignatureError("invalid_response")
        return data

    def _detail(self, envelope_id: str) -> dict[str, Any]:
        return self._call("GET", f"/docs/{quote(envelope_id, safe='')}/")

    def _existing(self, request: EnvelopeRequest) -> Envelope | None:
        """A API não tem chave de idempotência: depois de um timeout, o documento pode já existir."""
        since = (datetime.now(tz=UTC) - timedelta(days=2)).date().isoformat()
        query = urlencode({"signer_email": request.signers[0].email, "created_from": since, "status": "pending"})
        for row in self._call("GET", f"/docs/?{query}").get("results") or []:
            if row.get("external_id") == request.external_ref and not row.get("deleted"):
                found = _envelope(self._detail(str(row["token"])))
                if found.status == EnvelopeStatus.SENT:
                    return found
        return None

    def create_envelope(self, request: EnvelopeRequest) -> Envelope:
        if not request.signers:
            raise SignatureError("Envelope sem signatários.")
        signers = sorted(request.signers, key=lambda s: s.order)
        body = {
            "name": request.document_name,
            "base64_pdf": base64.b64encode(request.document).decode(),
            "external_id": request.external_ref,
            "date_limit_to_sign": request.expires_at.astimezone(UTC).isoformat(),
            "allow_refuse_signature": True,
            "signature_order_active": len(signers) > 1,
            "lang": "pt-br",
            "signers": [_signer(s) for s in signers],
        }
        return self._existing(request) or _envelope(self._call("POST", "/docs/", body))

    def get_envelope(self, envelope_id: str) -> Envelope:
        return _envelope(self._detail(envelope_id))

    def cancel_envelope(self, envelope_id: str) -> Envelope:
        reason = "Contrato cancelado pela escola."
        self._call("POST", "/refuse/", {"doc_token": envelope_id, "rejected_reason": reason})
        return self.get_envelope(envelope_id)

    def register_webhook(self, url: str) -> int:
        """Cadastra na conta da escola o endereço que recebe os avisos. Tipo vazio: todos os eventos."""
        secret = {"name": WEBHOOK_HEADER, "value": self.webhook_secret}
        data = self._call("POST", "/user/company/webhook/", {"url": url, "type": "", "headers": [secret]})
        try:
            return int(data["id"])
        except (KeyError, TypeError, ValueError):
            raise SignatureError("invalid_response") from None

    def remove_webhook(self, webhook_id: int) -> None:
        self._send("DELETE", "/user/company/webhook/delete/", {"id": webhook_id})

    def parse_webhook(self, body: bytes, headers: Mapping[str, str]) -> WebhookEvent:
        received = headers.get(WEBHOOK_HEADER, "")
        if not self.webhook_secret or not hmac.compare_digest(received.encode(), self.webhook_secret.encode()):
            raise SignatureError("Assinatura do webhook inválida.")
        try:
            data = json.loads(body)
            token, kind = str(data["token"]), str(data.get("event_type"))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise SignatureError("invalid_webhook") from None
        # O aviso só dispara a consulta: um tipo novo não pode virar erro, ou a ZapSign reenviaria sem parar.
        return WebhookEvent(token, _EVENTS.get(kind, EventType.VIEWED), "", datetime.now(tz=UTC))

    def download(self, envelope_id: str) -> SignedArtifacts:
        data = self._detail(envelope_id)
        envelope = _envelope(data)
        if envelope.status != EnvelopeStatus.COMPLETED:
            raise SignatureError("Documento ainda não assinado por todos.")
        url = str(data.get("signed_file") or "")
        parts = urlsplit(url)
        if parts.scheme != "https" or not (parts.hostname or "").endswith(_FILE_HOSTS):
            raise SignatureError("signed_file_unavailable")
        # Sem a chave de acesso: o link já é assinado e aponta para outro servidor.
        pdf = _read(urllib.request.Request(url, headers={"User-Agent": settings.SIGNATURE_USER_AGENT}))  # noqa: S310 (https conferido)
        if not pdf.startswith(b"%PDF"):
            raise SignatureError("signed_file_invalid")
        kept = ("name", "email", "auth_mode", "signed_at", "ip")
        return SignedArtifacts(
            signed_pdf=pdf,
            evidence={
                "envelope_id": envelope_id,
                "document_sha256": envelope.document_sha256,
                "signers": [{k: s.get(k) for k in kept} for s in data["signers"]],
            },
        )
