"""Boleto e PIX, webhook, conferência e portal: HU-FIN-002, HU-FIN-003, HU-POR-002 (RN-FIN-006, RN-FIN-010)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.communication.models import EmailDelivery
from apps.core.models import IntegrationConfig, OutboxEvent
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.enrollment.tests.test_movements_api import _move, active  # noqa: F401
from apps.finance import charges, settlement, tasks
from apps.finance.adapters import registry
from apps.finance.adapters.gateway import FAKE_HEADER, FAKE_SECRET, FakeGateway, GatewayError, GatewayRejectedError
from apps.finance.models import Charge, Installment, Payment
from apps.finance.tests.test_finance_api import _call, _get, _rows, billing  # noqa: F401
from apps.finance.tests.test_payments_api import _as, _as_finance, _discount, _make_late, _pay, owing  # noqa: F401
from apps.people.models import GuardianshipLink, Person
from apps.platform.services.catalog import set_tenant_module

pytestmark = pytest.mark.postgres
S = Charge.Status


@pytest.fixture
def gateway() -> Iterator[FakeGateway]:
    fake = registry.fake_gateway()
    fake.reset()
    yield fake
    fake.reset()


@pytest.fixture
def selling(api: Any, owing: dict[str, Any], gateway: FakeGateway, make_member: Any) -> dict[str, Any]:  # noqa: F811
    """Escola com o gateway falso ativo; quem paga tem CPF."""
    _as(api, owing, make_member, "admin")
    saved = _call(api, owing, "put", "/gateway/", {"provider": "fake", "is_sandbox": True})
    assert saved.status_code == 200, saved.json()
    owing["webhook"] = saved.json()["webhook_path"]
    with schema_context(owing["tenant"].schema_name):
        Person.objects.filter(id=owing["mother"]).update(cpf="52998224725", email="rita@example.com")
        # Longe do fim de semana e do vencimento do mês, para o teste não depender do dia em que roda.
        for i, item in enumerate(Installment.objects.order_by("sequence")):
            due = timezone.localdate() + timedelta(days=5 + 30 * i)
            Installment.objects.filter(id=item.id).update(due_date=due)
    _as_finance(api, owing)
    return owing


def _charges(w: dict[str, Any]) -> list[Charge]:
    with schema_context(w["tenant"].schema_name):
        return list(Charge.objects.select_related("installment").order_by("created_at"))


def _issue(api: Any, w: dict[str, Any], item: Installment) -> Charge:
    response = _call(api, w, "post", f"/installments/{item.id}/charge/")
    assert response.status_code == 200, response.json()
    return _charges(w)[-1]


def _notify(api: Any, w: dict[str, Any], external_id: str, secret: str = FAKE_SECRET) -> Any:
    return api.generic(
        "POST", w["webhook"], json.dumps({"id": external_id}), content_type="application/json",
        HTTP_HOST=w["host"], headers={FAKE_HEADER: secret},
    )  # fmt: skip


def _paid(api: Any, w: dict[str, Any], gateway: FakeGateway, charge: Charge, amount: str, days: int = 0) -> None:
    gateway.pay(charge.external_id, Decimal(amount), timezone.localdate() - timedelta(days=days))
    assert _notify(api, w, charge.external_id).status_code == 200


def _resolve(api: Any, w: dict[str, Any], charge: Charge, accept: bool, reason: str = "Conferido no extrato") -> Any:
    return _call(api, w, "post", f"/charges/{charge.id}/resolution/", {"accept": accept, "reason": reason})


def test_sem_gateway_configurado(api: Any, owing: dict[str, Any]) -> None:  # noqa: F811
    item = _rows(owing)[0]
    denied = _call(api, owing, "post", f"/installments/{item.id}/charge/")
    assert denied.json()["code"] == "gateway_not_configured"
    assert _get(api, owing, "/installments/").json()["results"][0]["can_charge"] is False
    with schema_context(owing["tenant"].schema_name):
        assert charges.issue_upcoming() == 0


def test_configurar_gateway(api: Any, owing: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    assert _get(api, owing, "/gateway/").status_code == 403  # o Financeiro não troca a conta que recebe
    _as(api, owing, make_member, "admin")
    assert _get(api, owing, "/gateway/").json()["provider"] == ""
    body = {"provider": "asaas", "is_sandbox": True, "api_key": "chave-de-teste"}
    first = _call(api, owing, "put", "/gateway/", body).json()
    assert len(first["webhook_secret"]) >= 32
    assert "chave-de-teste" not in json.dumps(first)
    again = _call(api, owing, "put", "/gateway/", {**body, "api_key": "outra-chave"}).json()
    assert (again["webhook_path"], again["webhook_secret"]) == (first["webhook_path"], "")
    with schema_context(owing["tenant"].schema_name):
        config = IntegrationConfig.objects.get(kind="payment_gateway", is_active=True)
        keys = json.loads(config.encrypted_credentials)
        assert keys == {"api_key": "outra-chave", "webhook_secret": first["webhook_secret"]}
        assert "chave" not in str(list(AuditEntry.objects.values_list("changes", flat=True)))
        # O texto no banco está cifrado (RN-FIN-010).
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute("SELECT encrypted_credentials FROM core_integration_config")
            assert all("outra-chave" not in row[0] for row in cursor.fetchall())
    for wrong, field in (
        ({"provider": "outro"}, "provider"),
        ({"api_key": " "}, "api_key"),
        ({"is_sandbox": False}, "is_sandbox"),
    ):
        assert field in _call(api, owing, "put", "/gateway/", {**body, **wrong}).json()["errors"]


def test_emissao_automatica_com_antecedencia(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    with schema_context(selling["tenant"].schema_name):
        assert charges.issue_upcoming() == 1  # só a que vence em até 10 dias
        assert charges.issue_upcoming() == 0
    (charge,) = _charges(selling)
    sent = gateway.requests[charge.external_id]
    assert (charge.status, sent.amount, sent.due_date) == (S.ISSUED, Decimal("250.00"), _rows(selling)[0].due_date)
    assert (sent.payer.cpf, sent.payer.name) == ("52998224725", "Rita Souza")
    assert (sent.terms.fee_pct, sent.terms.interest_pct, sent.terms.punctuality_pct) == (2, 1, 10)
    assert "Lia" not in sent.description  # o nome do aluno não sai do sistema
    row = _get(api, selling, "/installments/").json()["results"][0]
    assert (row["charge"]["status"], row["can_charge"]) == ("issued", False)
    # Pedir de novo devolve a mesma.
    assert _issue(api, selling, _rows(selling)[0]).id == charge.id


def test_webhook_da_baixa_uma_vez(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    charge = _issue(api, selling, _rows(selling)[0])
    api.credentials()
    assert _notify(api, selling, charge.external_id, "errado").status_code == 401
    assert _notify(api, selling, "cobranca-de-fora").status_code == 200
    assert _notify(api, selling, charge.external_id).status_code == 200  # aviso sem pagamento não muda nada
    assert _rows(selling)[0].status == "open"
    _paid(api, selling, gateway, charge, "225.00")  # com os 10% de pontualidade
    assert _notify(api, selling, charge.external_id).status_code == 200
    first = _rows(selling)[0]
    assert (first.status, first.paid_amount) == ("paid", Decimal("225.00"))
    with schema_context(selling["tenant"].schema_name):
        payment = Payment.objects.get()
        assert (payment.punctuality_amount, payment.method, payment.recorded_by) == (Decimal("25.00"), "pix", None)
        assert Charge.objects.get().next_attempt_at is None
        assert OutboxEvent.objects.filter(event_type="PaymentReceived").count() == 1
    wrong = selling["webhook"].replace("/fake/", "/asaas/")
    assert api.post(wrong, {}, format="json", HTTP_HOST=selling["host"]).status_code == 404


def test_aviso_perdido_e_coberto_pela_varredura(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    charge = _issue(api, selling, _rows(selling)[0])
    gateway.pay(charge.external_id, Decimal("225.00"), timezone.localdate(), "bank_slip")
    with schema_context(selling["tenant"].schema_name):
        assert tasks.process_charges() == 0
        Charge.objects.update(next_attempt_at=timezone.now())
    tasks.process_charges_all_tenants()
    assert _rows(selling)[0].status == "paid"
    tasks.issue_charges_all_tenants()


def test_valor_divergente_vai_para_conferencia(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    item = _rows(selling)[0]
    charge = _issue(api, selling, item)
    _paid(api, selling, gateway, charge, "300.00")
    assert _rows(selling)[0].status == "open"
    (row,) = _get(api, selling, "/charges/attention/").json()
    assert (row["review_reason"], row["received_amount"], row["expected_amount"], row["can_accept"]) == (
        "amount", "300.00", "225.00", True,
    )  # fmt: skip
    # Em conferência, nada de outra baixa nem de outra cobrança.
    assert _pay(api, selling, item, "225.00").json()["code"] == "charge_in_review"
    assert _call(api, selling, "post", f"/installments/{item.id}/charge/").json()["code"] == "charge_in_review"
    with schema_context(selling["tenant"].schema_name):
        assert charges.issue_upcoming() == 0
    assert _resolve(api, selling, charge, True, " ").status_code in (400, 422)
    done = _resolve(api, selling, charge, True).json()
    assert (done["status"], done["paid_amount"], done["needs_review"]) == ("paid", "300.00", True)
    assert _resolve(api, selling, charge, True).json()["code"] == "charge_not_in_review"
    with schema_context(selling["tenant"].schema_name):
        assert Payment.objects.get().surplus_amount == Decimal("75.00")
        from apps.finance import installments

        installments.sync(uuid.UUID(str(selling["enrollment"])))
    assert _rows(selling)[0].needs_review is True  # a sincronização não apaga o valor a devolver


def test_valor_menor_nao_vira_baixa_parcial(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    charge = _issue(api, selling, _rows(selling)[0])
    _paid(api, selling, gateway, charge, "100.00")
    assert _get(api, selling, "/charges/attention/").json()[0]["can_accept"] is False
    assert _resolve(api, selling, charge, True).json()["code"] == "amount_below_net"
    assert _resolve(api, selling, charge, False).json()["status"] == "open"
    assert _get(api, selling, "/charges/attention/").json() == []


def test_atraso_pago_no_boleto_original(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    item = _rows(selling)[0]
    charge = _issue(api, selling, item)
    due = timezone.localdate() - timedelta(days=20)
    with schema_context(selling["tenant"].schema_name):
        Installment.objects.filter(id=item.id).update(due_date=due)
        Charge.objects.update(due_date=due)
    # R$ 250 + 2% + 1% ao mês por 10 dias = 255,83; o gateway arredondou para 255,84.
    _paid(api, selling, gateway, charge, "255.84", days=10)
    with schema_context(selling["tenant"].schema_name):
        payment = Payment.objects.get()
        assert (payment.fee_amount, payment.interest_amount) == (Decimal("5.00"), Decimal("0.84"))


def test_faltaram_encargos(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    item = _rows(selling)[0]
    _make_late(selling, item, 20)
    charge = _issue(api, selling, item)
    _paid(api, selling, gateway, charge, "253.00")
    assert _resolve(api, selling, charge, True).json()["status"] == "paid"
    with schema_context(selling["tenant"].schema_name):
        payment = Payment.objects.get()
        # Devido: 250 + 5 + 1,67.
        assert (payment.amount, payment.fee_amount, payment.waived_charges) == (
            Decimal("253.00"), Decimal("3.00"), Decimal("3.67"),
        )  # fmt: skip


def test_vencida_sem_cobranca_ganha_pix_do_dia(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    item = _rows(selling)[0]
    _make_late(selling, item, 10)
    charge = _issue(api, selling, item)
    assert (charge.is_day_only, charge.amount, charge.digitable_line) == (True, Decimal("255.83"), "")
    with schema_context(selling["tenant"].schema_name):
        Charge.objects.update(due_date=timezone.localdate() - timedelta(days=1))
    assert _get(api, selling, "/installments/").json()["results"][0]["can_charge"] is True
    with schema_context(selling["tenant"].schema_name):
        assert settlement.process(charge.id) == S.CANCELLED
    assert gateway.charges[charge.external_id].status == "cancelled"
    assert _issue(api, selling, item).id != charge.id


def test_parcela_muda_e_a_cobranca_acompanha(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    item = _rows(selling)[0]
    old = _issue(api, selling, item)
    assert _discount(api, selling, "10").status_code == 201
    before, after = _charges(selling)
    assert (before.status, before.provider_cancel_pending) == (S.CANCELLED, False)
    assert gateway.charges[old.external_id].status == "cancelled"
    assert (after.status, after.amount) == (S.ISSUED, Decimal("225.00"))

    body = {"due_date": str(item.due_date + timedelta(days=3)), "reason": "Pedido da família"}
    assert _call(api, selling, "post", f"/installments/{item.id}/due-date/", body).status_code == 200
    third = _charges(selling)[-1]
    assert (third.status, third.due_date) == (S.ISSUED, item.due_date + timedelta(days=3))

    total = _get(api, selling, f"/installments/{item.id}/quote/").json()["total"]
    assert _pay(api, selling, item, total).status_code == 200
    assert {c.status for c in _charges(selling)} == {S.CANCELLED}
    assert {c.status for c in gateway.charges.values()} == {"cancelled"}


def test_pagou_duas_vezes(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    item = _rows(selling)[0]
    charge = _issue(api, selling, item)
    # O pagamento caiu no gateway, mas o balcão recebeu antes do aviso.
    gateway.pay(charge.external_id, Decimal("225.00"), timezone.localdate())
    assert _pay(api, selling, item, "225.00").status_code == 200
    (row,) = _get(api, selling, "/charges/attention/").json()
    assert (row["review_reason"], row["can_accept"], row["expected_amount"]) == ("not_open", False, None)
    assert _resolve(api, selling, charge, True).json()["code"] == "installment_not_open"
    assert _resolve(api, selling, charge, False, "Devolvido no gateway").json()["status"] == "paid"
    with schema_context(selling["tenant"].schema_name):
        assert Payment.objects.count() == 1


def test_devolvido_no_gateway_estorna(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    charge = _issue(api, selling, _rows(selling)[0])
    _paid(api, selling, gateway, charge, "225.00")
    gateway.refund(charge.external_id)
    assert _notify(api, selling, charge.external_id).status_code == 200
    assert _get(api, selling, "/charges/attention/").json()[0]["review_reason"] == "refunded"
    assert _resolve(api, selling, charge, True, "Família pediu a devolução").json()["status"] == "open"
    with schema_context(selling["tenant"].schema_name):
        assert Payment.objects.filter(reverses__isnull=False).count() == 1


def test_gateway_fora_do_ar(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    item = _rows(selling)[0]
    gateway.fail_with = GatewayError("timeout")
    charge = _issue(api, selling, item)
    assert (charge.status, charge.attempts) == (S.QUEUED, 1)
    with schema_context(selling["tenant"].schema_name):
        for _ in range(settlement.MAX_ATTEMPTS):
            settlement.process(charge.id)
    assert _charges(selling)[0].last_error == "gateway_unavailable"
    assert _get(api, selling, "/charges/attention/").json()[0]["status"] == "failed"
    # O pedido refeito espera o gateway confirmar que o anterior não ficou valendo.
    again = _issue(api, selling, item)
    assert (again.status, again.external_id) == (S.QUEUED, "")
    gateway.fail_with = None
    with schema_context(selling["tenant"].schema_name):
        assert settlement.process(again.id) == S.ISSUED
    assert len(gateway.charges) == 1


def test_recusa_e_pagador_sem_cpf(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    first, second = _rows(selling)[:2]
    gateway.fail_with = GatewayRejectedError("http_400")
    assert _issue(api, selling, first).last_error == "gateway_rejected"
    gateway.fail_with = None
    with schema_context(selling["tenant"].schema_name):
        Person.objects.filter(id=selling["mother"]).update(cpf="")
    charge = _issue(api, selling, second)
    assert (charge.status, charge.last_error) == (S.FAILED, "payer_without_cpf")


def test_cancelada_no_painel_do_gateway(api: Any, selling: dict[str, Any], gateway: FakeGateway) -> None:
    charge = _issue(api, selling, _rows(selling)[0])
    gateway.cancel(charge.external_id)
    assert _notify(api, selling, charge.external_id).status_code == 200
    assert _charges(selling)[0].status == S.CANCELLED
    gateway.fail_with = GatewayError("timeout")
    assert _notify(api, selling, charge.external_id).status_code == 200
    gateway.fail_with = None


def test_simular_pagamento(api: Any, selling: dict[str, Any], gateway: FakeGateway, settings: Any) -> None:
    charge = _issue(api, selling, _rows(selling)[0])
    path = f"/charges/{charge.id}/simulate/"
    gateway.reset()  # a API reiniciou
    assert _call(api, selling, "post", path, {}).json()["status"] == "paid"
    assert _call(api, selling, "post", path, {}).json()["code"] == "charge_not_issued"
    assert _call(api, selling, "post", f"/charges/{uuid.uuid4()}/simulate/", {}).status_code == 404
    settings.PAYMENT_ALLOW_FAKE = False
    assert _call(api, selling, "post", path, {}).status_code == 404


def test_unidade_do_perfil(api: Any, selling: dict[str, Any], make_member: Any) -> None:
    charge = _issue(api, selling, _rows(selling)[0])
    _as(api, selling, make_member, "secretary")
    assert _call(api, selling, "post", f"/installments/{charge.installment_id}/charge/").status_code == 403
    assert _get(api, selling, "/charges/attention/").status_code == 403


# ------------------------------------------------------------------------------------------ portal


def _portal(api: Any, w: dict[str, Any], make_member: Any, person: Any = None) -> None:
    user = _member(w["tenant"], make_member, "guardian")
    if person:
        with schema_context(w["tenant"].schema_name):
            Person.objects.filter(id=person).update(user_id=user.id)
    w["host"] = _session(api, w["tenant"], user)


def test_portal_de_quem_paga(api: Any, selling: dict[str, Any], make_member: Any, gateway: FakeGateway) -> None:
    set_tenant_module(selling["tenant"], "portal", enabled=True, reason="teste")
    _portal(api, selling, make_member, selling["mother"])
    base = f"/portal/students/{selling['child']}/installments/"
    context = api.get("/api/v1/portal/context/", HTTP_HOST=selling["host"]).json()
    assert context["students"][0]["is_payer"] is True
    rows = _get(api, selling, base).json()
    assert [r["charge_state"] for r in rows] == ["available"] * 4
    assert (rows[0]["due_today"], rows[0]["punctuality_amount"]) == ("225.00", "25.00")
    asked = _call(api, selling, "post", f"/portal/installments/{rows[0]['id']}/charge/").json()
    assert asked["charge_state"] == "queued"  # a emissão acontece na tarefa, depois da resposta
    detail = _get(api, selling, f"/portal/installments/{rows[0]['id']}/").json()
    assert (detail["charge_state"], detail["is_day_only"]) == ("ready", False)
    assert detail["pix_payload"]
    assert detail["pix_qr"].startswith("data:image/svg+xml")
    charge = _charges(selling)[0]
    _paid(api, selling, gateway, charge, "225.00")
    detail = _get(api, selling, f"/portal/installments/{rows[0]['id']}/").json()
    assert (detail["status"], detail["charge_state"], detail["pix_payload"]) == ("paid", "none", "")
    with schema_context(selling["tenant"].schema_name):
        mail = EmailDelivery.objects.get(category="payments")
        assert "parcela 1 de Lia Souza" in mail.body
        # Sem vínculo vigente com o aluno, a área some.
        GuardianshipLink.objects.update(valid_until=timezone.localdate() - timedelta(days=1))
    assert _get(api, selling, base).json() == []
    assert _get(api, selling, f"/portal/installments/{rows[0]['id']}/").status_code == 404


def test_portal_de_quem_nao_paga(api: Any, selling: dict[str, Any], make_member: Any) -> None:
    item = _rows(selling)[1]
    _portal(api, selling, make_member)
    assert _get(api, selling, f"/portal/students/{selling['child']}/installments/").json() == []
    assert _get(api, selling, f"/portal/installments/{item.id}/").status_code == 404
    assert _call(api, selling, "post", f"/portal/installments/{item.id}/charge/").status_code == 404
    assert _charges(selling) == []


def test_portal_mostra_falha_e_conferencia(
    api: Any, selling: dict[str, Any], make_member: Any, gateway: FakeGateway
) -> None:
    first, second = _rows(selling)[:2]
    charge = _issue(api, selling, first)
    _paid(api, selling, gateway, charge, "300.00")
    gateway.fail_with = GatewayRejectedError("http_400")
    _issue(api, selling, second)
    _portal(api, selling, make_member, selling["mother"])
    rows = _get(api, selling, f"/portal/students/{selling['child']}/installments/").json()
    assert [r["charge_state"] for r in rows] == ["review", "failed", "available", "available"]
    with schema_context(selling["tenant"].schema_name):
        IntegrationConfig.objects.filter(kind="payment_gateway").update(is_active=False)
    rows = _get(api, selling, f"/portal/students/{selling['child']}/installments/").json()
    assert rows[2]["charge_state"] == "unavailable"
