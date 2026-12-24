"""Porta ``PaymentGateway``: boleto e PIX (ADR-0009, ADR-0017) e adaptador falso.

O domínio conversa só com esta porta; nenhum tipo do fornecedor atravessa a fronteira.
"""

from __future__ import annotations

import hmac
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from apps.finance.calc import ZERO, LateTerms


class GatewayError(Exception):
    """Falha passageira do provedor: vale tentar de novo."""


class GatewayRejectedError(GatewayError):
    """O provedor recusou o pedido (dados ou credencial). Repetir não resolve."""


class WebhookInvalidError(Exception):
    """Aviso sem a autenticação esperada ou fora do formato."""


class GatewayStatus(StrEnum):
    OPEN = "open"
    PAID = "paid"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


@dataclass(frozen=True, slots=True)
class Payer:
    """Só o que o registro do boleto exige (minimização, LGPD)."""

    ref: str
    name: str
    cpf: str


@dataclass(frozen=True, slots=True)
class ChargeRequest:
    """Pedido de cobrança. ``external_ref`` é o id interno, usado para não cobrar duas vezes."""

    external_ref: str
    payer: Payer
    amount: Decimal
    due_date: date
    description: str
    terms: LateTerms
    pix_only: bool = False


@dataclass(frozen=True, slots=True)
class GatewayCharge:
    external_id: str
    status: GatewayStatus
    pix_payload: str = ""
    digitable_line: str = ""
    bank_slip_url: str = ""
    paid_on: date | None = None
    paid_amount: Decimal = ZERO
    method: str = ""


class PaymentGateway(Protocol):
    def create(self, request: ChargeRequest) -> GatewayCharge:
        """Emite a cobrança. Se ``external_ref`` já existe no provedor, devolve a existente."""
        ...

    def find(self, external_ref: str) -> str:
        """Id externo da cobrança com o nosso id; vazio se ela não foi criada."""
        ...

    def get(self, external_id: str) -> GatewayCharge: ...

    def cancel(self, external_id: str) -> None: ...

    def parse_webhook(self, body: bytes, headers: Mapping[str, str]) -> str:
        """Autentica o aviso e devolve o id externo da cobrança; vazio se o aviso é de outro assunto."""
        ...


FAKE_HEADER = "X-Fake-Gateway-Token"
FAKE_SECRET = "fake-gateway-secret"  # noqa: S105 (segredo apenas do adaptador falso)


@dataclass
class FakeGateway:
    """Gateway em memória para testes, desenvolvimento e demonstração. O PIX e o boleto não são pagáveis."""

    charges: dict[str, GatewayCharge] = field(default_factory=dict)
    requests: dict[str, ChargeRequest] = field(default_factory=dict)
    by_ref: dict[str, str] = field(default_factory=dict)
    # Próxima chamada falha com este erro (testes de indisponibilidade).
    fail_with: Exception | None = None

    def reset(self) -> None:
        self.charges.clear()
        self.requests.clear()
        self.by_ref.clear()
        self.fail_with = None

    def _check(self) -> None:
        if self.fail_with is not None:
            raise self.fail_with

    def create(self, request: ChargeRequest) -> GatewayCharge:
        self._check()
        if request.external_ref in self.by_ref:
            return self.charges[self.by_ref[request.external_ref]]
        external_id = f"fake_{uuid.uuid4().hex}"
        charge = GatewayCharge(
            external_id,
            GatewayStatus.OPEN,
            pix_payload=f"DEMONSTRACAO-PIX-SEM-VALOR-{external_id}",
            digitable_line="" if request.pix_only else "00000.00000 00000.000000 00000.000000 0 00000000000000",
        )
        self.charges[external_id] = charge
        self.requests[external_id] = request
        self.by_ref[request.external_ref] = external_id
        return charge

    def find(self, external_ref: str) -> str:
        self._check()
        return self.by_ref.get(external_ref, "")

    def get(self, external_id: str) -> GatewayCharge:
        self._check()
        if external_id not in self.charges:
            raise GatewayError("Cobrança desconhecida.")
        return self.charges[external_id]

    def cancel(self, external_id: str) -> None:
        self.charges[external_id] = replace(self.get(external_id), status=GatewayStatus.CANCELLED)

    def parse_webhook(self, body: bytes, headers: Mapping[str, str]) -> str:
        if not hmac.compare_digest(headers.get(FAKE_HEADER, "").encode(), FAKE_SECRET.encode()):
            raise WebhookInvalidError("Autenticação do aviso inválida.")
        return str(json.loads(body)["id"])

    # ------------------------------------------------------------------ simulação do pagador e do provedor

    def pay(self, external_id: str, amount: Decimal, on: date, method: str = "pix") -> None:
        self.charges[external_id] = replace(
            self.charges[external_id], status=GatewayStatus.PAID, paid_on=on, paid_amount=amount, method=method
        )

    def refund(self, external_id: str) -> None:
        self.charges[external_id] = replace(self.charges[external_id], status=GatewayStatus.REFUNDED)
