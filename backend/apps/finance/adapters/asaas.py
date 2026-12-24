"""Adaptador do Asaas (API v3), escrito a partir da documentação pública em 2026-12-24.

**Ainda não homologado em sandbox** (ADR-0017): por isso a produção fica bloqueada em
``settings.PAYMENT_ALLOW_PRODUCTION``. Detalhes em docs/arquitetura/integracoes/asaas.md.
"""

from __future__ import annotations

import hmac
import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

from django.conf import settings

from apps.finance.adapters.gateway import (
    ChargeRequest,
    GatewayCharge,
    GatewayError,
    GatewayRejectedError,
    GatewayStatus,
    Payer,
    WebhookInvalidError,
)

SANDBOX_URL = "https://api-sandbox.asaas.com/v3"
PRODUCTION_URL = "https://api.asaas.com/v3"
WEBHOOK_HEADER = "asaas-access-token"
DESCRIPTION_MAX = 500
# Demais recusas (4xx) não melhoram repetindo.
_RETRYABLE = {408, 429}
_SERVER_ERROR = 500

_PAID = {"RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH", "DUNNING_RECEIVED", "REFUND_REQUESTED", "REFUND_IN_PROGRESS"}
_METHODS = {"BOLETO": "bank_slip", "PIX": "pix", "CREDIT_CARD": "card", "DEBIT_CARD": "card", "TRANSFER": "transfer"}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A chave de acesso vai no cabeçalho: nunca seguir para outro endereço."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def _status(data: Mapping[str, Any]) -> GatewayStatus:
    if data.get("deleted"):
        return GatewayStatus.CANCELLED
    status = str(data.get("status", ""))
    if status in _PAID:
        return GatewayStatus.PAID
    return GatewayStatus.REFUNDED if status == "REFUNDED" else GatewayStatus.OPEN


def _https(url: object) -> str:
    text = str(url or "")
    return text if urlsplit(text).scheme == "https" else ""


@dataclass(frozen=True, slots=True, repr=False)
class AsaasGateway:
    api_key: str
    webhook_secret: str
    is_sandbox: bool

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        base = SANDBOX_URL if self.is_sandbox else PRODUCTION_URL
        headers = {
            "access_token": self.api_key,
            "User-Agent": settings.PAYMENT_USER_AGENT,
            "Accept": "application/json",
        }
        payload = None
        if body is not None:
            payload = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(f"{base}{path}", data=payload, headers=headers, method=method)  # noqa: S310 (base fixa em https)
        try:
            with _opener.open(request, timeout=settings.PAYMENT_TIMEOUT_SECONDS) as response:
                data = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            # O texto do erro pode repetir dados do pagador; só o código HTTP segue adiante.
            if exc.code >= _SERVER_ERROR or exc.code in _RETRYABLE:
                raise GatewayError(f"http_{exc.code}") from None
            raise GatewayRejectedError(f"http_{exc.code}") from None
        except (urllib.error.URLError, OSError) as exc:
            raise GatewayError(type(exc).__name__) from None
        except ValueError:
            raise GatewayError("invalid_response") from None
        if not isinstance(data, dict):
            raise GatewayError("invalid_response")
        return data

    def _first(self, path: str, **query: str) -> dict[str, Any] | None:
        rows = self._call("GET", f"{path}?{urlencode({**query, 'limit': '10'})}").get("data") or []
        return next((r for r in rows if not r.get("deleted")), None)

    def _customer(self, payer: Payer) -> str:
        body = {"name": payer.name, "cpfCnpj": payer.cpf, "externalReference": payer.ref, "notificationDisabled": True}
        found = self._first("/customers", externalReference=payer.ref)
        if found is None:
            return str(self._call("POST", "/customers", body)["id"])
        if (found.get("name"), found.get("cpfCnpj")) != (payer.name, payer.cpf):
            self._call("PUT", f"/customers/{quote(str(found['id']), safe='')}", body)
        return str(found["id"])

    def _details(self, data: Mapping[str, Any], *, pix_only: bool) -> GatewayCharge:
        """Cobrança recém-emitida, com o PIX e a linha digitável."""
        external_id = str(data["id"])
        path = f"/payments/{quote(external_id, safe='')}"
        line = ""
        if not pix_only:
            line = str(self._call("GET", f"{path}/identificationField").get("identificationField") or "")
        try:
            pix = str(self._call("GET", f"{path}/pixQrCode").get("payload") or "")
        except GatewayRejectedError:
            if pix_only:
                raise
            pix = ""  # conta sem PIX habilitado: o boleto continua valendo
        return GatewayCharge(
            external_id,
            _status(data),
            pix_payload=pix,
            digitable_line=line,
            bank_slip_url=_https(data.get("bankSlipUrl")),
        )

    def create(self, request: ChargeRequest) -> GatewayCharge:
        # A API não tem chave de idempotência: depois de um timeout, a cobrança pode já existir.
        data = self._first("/payments", externalReference=request.external_ref)
        if data is None:
            body: dict[str, Any] = {
                "customer": self._customer(request.payer),
                "billingType": "PIX" if request.pix_only else "BOLETO",
                "value": float(request.amount),
                "dueDate": request.due_date.isoformat(),
                "description": request.description[:DESCRIPTION_MAX],
                "externalReference": request.external_ref,
                # Sempre enviados, mesmo zerados, para não valer o padrão da conta.
                "fine": {"value": float(request.terms.fee_pct), "type": "PERCENTAGE"},
                "interest": {"value": float(request.terms.interest_pct)},
                "discount": {
                    "value": float(request.terms.punctuality_pct), "dueDateLimitDays": 0, "type": "PERCENTAGE",
                },
            }  # fmt: skip
            data = self._call("POST", "/payments", body)
        return self._details(data, pix_only=request.pix_only)

    def find(self, external_ref: str) -> str:
        found = self._first("/payments", externalReference=external_ref)
        return str(found["id"]) if found else ""

    def get(self, external_id: str) -> GatewayCharge:
        data = self._call("GET", f"/payments/{quote(external_id, safe='')}")
        status = _status(data)
        if status != GatewayStatus.PAID:
            return GatewayCharge(external_id, status)
        try:
            paid_on = date.fromisoformat(str(data.get("clientPaymentDate") or data["paymentDate"])[:10])
            amount = Decimal(str(data["value"])).quantize(Decimal("0.01"))
        except (KeyError, ValueError, InvalidOperation):
            raise GatewayError("invalid_response") from None
        method = _METHODS.get(str(data.get("billingType", "")), "transfer")
        return GatewayCharge(external_id, status, paid_on=paid_on, paid_amount=amount, method=method)

    def cancel(self, external_id: str) -> None:
        self._call("DELETE", f"/payments/{quote(external_id, safe='')}")

    def parse_webhook(self, body: bytes, headers: Mapping[str, str]) -> str:
        received = headers.get(WEBHOOK_HEADER, "")
        if not self.webhook_secret or not hmac.compare_digest(received.encode(), self.webhook_secret.encode()):
            raise WebhookInvalidError("Autenticação do aviso inválida.")
        try:
            data = json.loads(body)
        except ValueError:
            raise WebhookInvalidError("Aviso fora do formato.") from None
        payment = data.get("payment") if isinstance(data, dict) else None
        return str(payment.get("id") or "") if isinstance(payment, dict) else ""
