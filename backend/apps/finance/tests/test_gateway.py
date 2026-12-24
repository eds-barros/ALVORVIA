"""Adaptador do Asaas e regra de conferência, sem rede e sem banco (ADR-0017, RN-FIN-006)."""

from __future__ import annotations

import io
import json
import urllib.error
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from apps.finance import calc
from apps.finance.adapters import asaas
from apps.finance.adapters.gateway import (
    ChargeRequest,
    GatewayError,
    GatewayRejectedError,
    GatewayStatus,
    Payer,
    WebhookInvalidError,
)
from apps.finance.settlement import match

RULES = calc.LateTerms(Decimal(2), Decimal(1), Decimal(10))
REQUEST = ChargeRequest(
    "ref-1", Payer("p-1", "Rita Souza", "52998224725"), Decimal("250.00"), date(2027, 3, 10), "Parcela 3 de 12", RULES
)


class Server:
    """Responde por método e caminho e guarda o que foi enviado."""

    def __init__(self, routes: dict[str, Any]) -> None:
        self.routes, self.sent = routes, []  # type: ignore[var-annotated]

    def open(self, request: Any, timeout: float) -> Any:
        path = request.full_url.removeprefix(asaas.SANDBOX_URL).split("?")[0]
        self.sent.append((request.method, path, json.loads(request.data) if request.data else None, request))
        answer = self.routes[f"{request.method} {path}"]
        if isinstance(answer, int):
            raise urllib.error.HTTPError(request.full_url, answer, "x", {}, io.BytesIO(b"dados do pagador"))  # type: ignore[arg-type]
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(answer if isinstance(answer, bytes) else json.dumps(answer).encode())


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch) -> Any:
    def start(routes: dict[str, Any]) -> Server:
        server = Server(routes)
        monkeypatch.setattr(asaas, "_opener", server)
        return server

    return start


gateway = asaas.AsaasGateway("chave", "segredo-do-webhook", True)
NEW = {
    "GET /payments": {"data": []},
    "GET /customers": {"data": []},
    "POST /customers": {"id": "cus_1"},
    "POST /payments": {"id": "pay_1", "status": "PENDING", "bankSlipUrl": "https://example.com/b.pdf"},
    "GET /payments/pay_1/identificationField": {"identificationField": "00190"},
    "GET /payments/pay_1/pixQrCode": {"payload": "000201"},
}


def test_emite_boleto_com_pix(serve: Any) -> None:
    server = serve(NEW)
    charge = gateway.create(REQUEST)
    assert (charge.external_id, charge.pix_payload, charge.digitable_line) == ("pay_1", "000201", "00190")
    assert charge.bank_slip_url == "https://example.com/b.pdf"
    body = next(b for m, p, b, _ in server.sent if (m, p) == ("POST", "/payments"))
    assert (body["billingType"], body["value"], body["dueDate"], body["externalReference"]) == (
        "BOLETO", 250.0, "2027-03-10", "ref-1",
    )  # fmt: skip
    assert (body["fine"]["value"], body["interest"]["value"], body["discount"]["value"]) == (2.0, 1.0, 10.0)
    customer = next(b for m, p, b, _ in server.sent if (m, p) == ("POST", "/customers"))
    assert set(customer) == {"name", "cpfCnpj", "externalReference", "notificationDisabled"}
    assert server.sent[0][3].get_header("Access_token") == "chave"
    assert "chave" not in repr(gateway)


def test_nao_emite_de_novo_depois_do_timeout(serve: Any) -> None:
    found = {
        "data": [{"id": "pay_0", "deleted": True}, {"id": "pay_1", "status": "PENDING", "bankSlipUrl": "http://x"}]
    }
    server = serve({**NEW, "GET /payments": found})
    charge = gateway.create(REQUEST)
    assert (charge.external_id, charge.bank_slip_url) == ("pay_1", "")  # endereço sem https é descartado
    assert not [m for m, *_ in server.sent if m == "POST"]
    assert gateway.find("ref-1") == "pay_1"


def test_cliente_existente_e_atualizado_e_boleto_sem_pix(serve: Any) -> None:
    customers = {"data": [{"id": "cus_1", "name": "Nome antigo", "cpfCnpj": "52998224725"}]}
    server = serve(
        {**NEW, "GET /customers": customers, "PUT /customers/cus_1": {}, "GET /payments/pay_1/pixQrCode": 400}
    )
    assert gateway.create(REQUEST).pix_payload == ""
    assert "PUT" in [m for m, *_ in server.sent]
    from dataclasses import replace

    with pytest.raises(GatewayRejectedError):
        gateway.create(replace(REQUEST, pix_only=True))


@pytest.mark.parametrize(
    ("data", "status"),
    [
        ({"status": "PENDING"}, GatewayStatus.OPEN),
        ({"status": "OVERDUE"}, GatewayStatus.OPEN),
        ({"status": "REFUNDED"}, GatewayStatus.REFUNDED),
        ({"status": "PENDING", "deleted": True}, GatewayStatus.CANCELLED),
    ],
)
def test_situacoes(serve: Any, data: dict[str, Any], status: GatewayStatus) -> None:
    serve({"GET /payments/pay_1": data})
    assert gateway.get("pay_1").status == status


def test_pago(serve: Any) -> None:
    data = {"status": "RECEIVED", "value": 255.83, "clientPaymentDate": "2027-03-20", "billingType": "PIX"}
    serve({"GET /payments/pay_1": data})
    paid = gateway.get("pay_1")
    assert (paid.paid_amount, paid.paid_on, paid.method) == (Decimal("255.83"), date(2027, 3, 20), "pix")
    serve({"GET /payments/pay_1": {"status": "RECEIVED", "value": 1}})
    with pytest.raises(GatewayError):
        gateway.get("pay_1")


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (400, GatewayRejectedError),
        (401, GatewayRejectedError),
        (302, GatewayRejectedError),
        (429, GatewayError),
        (503, GatewayError),
        (TimeoutError(), GatewayError),
        (b"<html>", GatewayError),
        (b"[]", GatewayError),
    ],
)
def test_erros_nao_levam_dados(serve: Any, answer: Any, error: type[Exception]) -> None:
    serve({"DELETE /payments/pay_1": answer})
    with pytest.raises(GatewayError) as caught:
        gateway.cancel("pay_1")
    assert type(caught.value) is error
    assert "pagador" not in str(caught.value)


def test_webhook() -> None:
    headers = {"asaas-access-token": "segredo-do-webhook"}
    body = json.dumps({"id": "evt", "event": "PAYMENT_RECEIVED", "payment": {"id": "pay_1"}}).encode()
    assert gateway.parse_webhook(body, headers) == "pay_1"
    assert gateway.parse_webhook(b'{"event": "TRANSFER_DONE"}', headers) == ""
    for wrong_body, wrong_headers in ((body, {}), (body, {"asaas-access-token": "x"}), (b"{", headers)):
        with pytest.raises(WebhookInvalidError):
            gateway.parse_webhook(wrong_body, wrong_headers)
    with pytest.raises(WebhookInvalidError):
        asaas.AsaasGateway("chave", "", True).parse_webhook(body, {"asaas-access-token": ""})


@pytest.mark.parametrize(
    ("due", "paid_on", "paid", "expected"),
    [
        (date(2027, 3, 10), date(2027, 3, 10), "225.00", True),
        (date(2027, 3, 10), date(2027, 3, 11), "225.00", False),
        # Vence no sábado e é pago na segunda: sem encargos; na terça, não.
        (date(2027, 3, 13), date(2027, 3, 15), "225.00", True),
        (date(2027, 3, 13), date(2027, 3, 16), "225.00", False),
        (date(2027, 3, 10), date(2027, 3, 20), "255.83", True),
        (date(2027, 3, 10), date(2027, 3, 20), "255.85", True),
        (date(2027, 3, 10), date(2027, 3, 20), "255.86", False),
        (date(2027, 3, 10), date(2027, 3, 10), "225.01", True),
    ],
)
def test_valor_devido(due: date, paid_on: date, paid: str, expected: bool) -> None:
    found = match(Decimal("250.00"), due, RULES, paid_on, Decimal(paid))
    assert (found is not None) is expected
    assert found is None or found.total == Decimal(paid)


def test_arredondamento_so_na_multa_ou_exato() -> None:
    day = date(2027, 3, 11)
    only_fee = match(Decimal("250.00"), date(2027, 3, 10), calc.LateTerms(Decimal(2)), day, Decimal("255.01"))
    assert only_fee is not None
    assert only_fee.fee == Decimal("5.01")
    assert match(Decimal("250.00"), date(2027, 3, 10), calc.LateTerms(), day, Decimal("250.01")) is None
