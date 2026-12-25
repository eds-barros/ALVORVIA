"""Conversa com o gateway e baixa automática (RF-FIN-004, RF-FIN-005; RN-FIN-006; HU-FIN-003; ADR-0041).

O webhook só avisa. A situação e o valor são sempre lidos do gateway, por isso aviso repetido, fora de
ordem ou perdido não muda o resultado.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import structlog
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import ConflictError
from apps.finance import calc, payments
from apps.finance.adapters.gateway import (
    ChargeRequest,
    GatewayCharge,
    GatewayError,
    GatewayRejectedError,
    GatewayStatus,
    Payer,
)
from apps.finance.adapters.registry import fake_gateway, gateway_for
from apps.finance.charges import S, audit, charge_terms, close, get_charge, schedule
from apps.finance.discounts import check_reason
from apps.finance.models import Charge, EnrollmentAccount, Installment
from apps.finance.plans import late_terms
from apps.people.interfaces import contract_party

logger = structlog.get_logger(__name__)

MAX_ATTEMPTS = 5
MAX_BACKOFF_EXPONENT = 10
# O webhook é o caminho normal; a consulta diária cobre aviso perdido sem gastar a cota da API.
CHECK_INTERVAL = timedelta(hours=24)
DAY_ONLY_INTERVAL = timedelta(hours=1)
# O gateway arredonda multa e juros por conta própria.
ROUNDING = Decimal("0.02")
SATURDAY = 5
WITHOUT_CPF = "payer_without_cpf"
Reason = Charge.ReviewReason


def _lock(charge_id: uuid.UUID) -> Charge:
    """Trava na mesma ordem das parcelas: conta, parcela e cobrança."""
    installment_id = get_charge(charge_id).installment_id
    list(EnrollmentAccount.objects.select_for_update().filter(installments__id=installment_id))
    list(Installment.objects.select_for_update().filter(id=installment_id))
    list(Charge.objects.select_for_update().filter(id=charge_id))
    return get_charge(charge_id)


@transaction.atomic
def process(charge_id: uuid.UUID) -> str:
    """Emite, consulta ou cancela a cobrança no gateway, conforme a situação dela."""
    charge = _lock(charge_id)
    if charge.provider_cancel_pending:
        _cancel_at_provider(charge)
    elif charge.status == S.QUEUED:
        _send(charge)
    elif charge.external_id:
        _sync(charge)
    return charge.status


def _backoff(charge: Charge, exc: Exception) -> None:
    charge.attempts += 1
    charge.last_error = "gateway_unavailable"
    charge.next_attempt_at = timezone.now() + timedelta(minutes=2 ** min(charge.attempts, MAX_BACKOFF_EXPONENT))
    logger.warning("charge.gateway_failed", charge_id=str(charge.id), error=str(exc)[:60], attempts=charge.attempts)


def _fail(charge: Charge, code: str) -> None:
    before = charge.status
    charge.status, charge.last_error, charge.next_attempt_at = S.FAILED, code, None
    charge.save()
    audit(charge, {"status": [before, S.FAILED.value], "last_error": [None, code]})


def _send(charge: Charge) -> None:
    item = charge.installment
    if charge.due_date < timezone.localdate():
        close(charge, "O vencimento passou antes da emissão.")
        return
    # A cobrança anterior precisa sair do gateway antes, para a família não ter duas para pagar.
    for old in Charge.objects.select_for_update().filter(installment=item, provider_cancel_pending=True):
        old.installment = item
        _cancel_at_provider(old)
        charge.refresh_from_db(fields=["status"])
        if old.provider_cancel_pending or charge.status != S.QUEUED:
            if charge.status == S.QUEUED:
                charge.next_attempt_at = timezone.now() + timedelta(minutes=2)
                charge.save()
            return
    payer = contract_party(item.account.payer_person_id)
    if payer is None or not payer.cpf:
        _fail(charge, WITHOUT_CPF)
        return
    try:
        issued = gateway_for(charge.provider).create(
            ChargeRequest(
                external_ref=str(charge.id),
                payer=Payer(str(item.account.payer_person_id), payer.full_name, payer.cpf),
                amount=charge.amount,
                due_date=charge.due_date,
                # A descrição importada fica de fora: pode citar o aluno, e o gateway só recebe quem paga.
                description="Saldo anterior" if item.description else item.label.capitalize(),
                terms=charge_terms(charge),
                pix_only=charge.is_day_only,
            )
        )
    except GatewayRejectedError as exc:
        logger.warning("charge.gateway_rejected", charge_id=str(charge.id), error=str(exc)[:60])
        charge.attempts += 1  # parte do pedido pode ter sido aceita: ao refazer, procura no gateway
        _fail(charge, "gateway_rejected")
        return
    except GatewayError as exc:
        _backoff(charge, exc)
        if charge.attempts >= MAX_ATTEMPTS:
            _fail(charge, "gateway_unavailable")
        else:
            charge.save()
        return
    charge.external_id = issued.external_id
    charge.pix_payload, charge.digitable_line = issued.pix_payload, issued.digitable_line
    charge.bank_slip_url = issued.bank_slip_url
    charge.status, charge.issued_at = S.ISSUED, timezone.now()
    charge.attempts, charge.last_error = 0, ""
    charge.next_attempt_at = timezone.now() + (DAY_ONLY_INTERVAL if charge.is_day_only else CHECK_INTERVAL)
    charge.save()
    audit(charge, {"status": [S.QUEUED.value, S.ISSUED.value]})


def _sync(charge: Charge) -> None:
    try:
        state = gateway_for(charge.provider).get(charge.external_id)
    except GatewayError as exc:
        _backoff(charge, exc)
        charge.save()
        return
    charge.attempts, charge.last_error = 0, ""
    if charge.status != S.ISSUED:  # já encerrada aqui; só foi consultada porque chegou um aviso
        charge.next_attempt_at = None
        charge.save()
    if state.status == GatewayStatus.PAID:
        _settle(charge, state)
        return
    if state.status == GatewayStatus.REFUNDED:
        if charge.status == S.PAID:
            _to_review(charge, Reason.REFUNDED)
        return
    if charge.status != S.ISSUED:
        return
    if state.status == GatewayStatus.CANCELLED:
        charge.status, charge.next_attempt_at = S.CANCELLED, None
        charge.save()
        audit(charge, {"status": [S.ISSUED.value, S.CANCELLED.value]}, "Cancelada no gateway.")
    elif charge.is_day_only and charge.due_date < timezone.localdate():
        close(charge, "O valor só valia no dia da emissão.")
    else:
        charge.next_attempt_at = timezone.now() + (DAY_ONLY_INTERVAL if charge.is_day_only else CHECK_INTERVAL)
        charge.save()


def _cancel_at_provider(charge: Charge) -> None:
    try:
        gateway = gateway_for(charge.provider)
        if not charge.external_id:
            charge.external_id = gateway.find(str(charge.id))
        state = gateway.get(charge.external_id) if charge.external_id else None
        if state is not None and state.status == GatewayStatus.OPEN:
            gateway.cancel(charge.external_id)
    except GatewayError as exc:  # sem desistir: enquanto isso, nenhuma outra cobrança é emitida
        _backoff(charge, exc)
        charge.save()
        return
    charge.provider_cancel_pending = False
    charge.attempts, charge.last_error, charge.next_attempt_at = 0, "", None
    charge.save()
    if state is not None and state.status == GatewayStatus.PAID:
        _settle(charge, state)


# ------------------------------------------------------------------------------------------- baixa


def _grace_end(due_date: date) -> date:
    """Vencimento em fim de semana pode ser pago na segunda-feira sem encargos (feriados: conferência manual)."""
    weekday = due_date.weekday()
    return due_date + timedelta(days=7 - weekday) if weekday >= SATURDAY else due_date


def match(net: Decimal, due_date: date, rules: calc.LateTerms, paid_on: date, paid: Decimal) -> calc.Quote | None:
    """Composição do valor pago, se ele é o devido na data. O arredondamento do gateway é absorvido."""
    days = [paid_on]
    if due_date < paid_on <= _grace_end(due_date):
        days.append(due_date)
    for on in days:
        due = calc.quote(net, due_date, on, rules)
        diff = paid - due.total
        if diff == 0:
            return due
        if abs(diff) <= ROUNDING:
            if due.interest + diff > 0 and due.interest > 0:
                return replace(due, interest=due.interest + diff)
            if due.fee + diff > 0 and due.fee > 0:
                return replace(due, fee=due.fee + diff)
            if due.punctuality - diff > 0 and due.punctuality > 0:
                return replace(due, punctuality=due.punctuality - diff)
    return None


def _settle(charge: Charge, state: GatewayCharge) -> None:
    if charge.status in (S.PAID, S.REVIEW, S.DISMISSED) or state.paid_on is None:
        return  # aviso repetido (RN-FIN-006)
    item = charge.installment
    is_live = charge.status == S.ISSUED
    charge.received_on, charge.received_amount, charge.received_method = state.paid_on, state.paid_amount, state.method
    if item.status != Installment.Status.OPEN:
        _to_review(charge, Reason.NOT_OPEN)
        return
    rules = late_terms(item.account.plan)
    due = match(item.net_amount, item.due_date, rules, state.paid_on, state.paid_amount)
    if due is None and is_live:
        due = match(charge.amount, charge.due_date, charge_terms(charge), state.paid_on, state.paid_amount)
    if due is None:
        _to_review(charge, Reason.AMOUNT)
        return
    _close_as_paid(charge)
    payments.register(item, due, paid_on=state.paid_on, method=state.method, actor_id=None, charge=charge)


def _close_as_paid(charge: Charge, resolution: str = "") -> None:
    before = charge.status
    charge.status, charge.next_attempt_at, charge.resolution = S.PAID, None, resolution
    charge.save()
    audit(charge, {"status": [before, S.PAID.value]}, resolution)


def _to_review(charge: Charge, reason: Charge.ReviewReason) -> None:
    before = charge.status
    charge.status, charge.review_reason, charge.next_attempt_at = S.REVIEW, reason, None
    charge.save()
    audit(charge, {"status": [before, S.REVIEW.value], "review_reason": [None, reason.value]})
    # Enquanto não há conferência, a família não pode receber outra cobrança da mesma parcela.
    for other in Charge.objects.select_for_update().filter(installment=charge.installment, status__in=Charge.CURRENT):
        other.installment = charge.installment
        close(other, "Há um pagamento a conferir.")


@transaction.atomic
def resolve(charge_id: uuid.UUID, *, accept: bool, reason: str, actor_id: uuid.UUID) -> Charge:
    """Conferência do Financeiro: dá baixa com o valor recebido (ou estorna o devolvido), ou só encerra."""
    reason = check_reason(reason)
    charge = _lock(charge_id)
    if charge.status != S.REVIEW:
        raise ConflictError("Esta cobrança não está em conferência.", code="charge_not_in_review")
    item = charge.installment
    if not accept:
        _dismiss(charge, reason)
        return charge
    if charge.review_reason == Reason.REFUNDED:
        paid = getattr(charge, "payment", None)
        _dismiss(charge, reason)
        if paid is not None and not hasattr(paid, "reversal"):
            payments.reverse(item.id, reason, actor_id=actor_id)
        return charge
    if item.status != Installment.Status.OPEN:
        raise ConflictError(
            "A parcela não está em aberto. Devolva o valor no gateway e encerre a conferência.",
            code="installment_not_open",
        )
    assert charge.received_on is not None  # noqa: S101 (garantido por ``_settle``)
    assert charge.received_amount is not None  # noqa: S101
    due = payments.quote_for(item, charge.received_on)
    received = charge.received_amount
    if received < due.net - due.punctuality:
        raise ConflictError(
            "O valor recebido é menor que o da parcela, e o sistema não dá baixa parcial.", code="amount_below_net"
        )
    waived = surplus = calc.ZERO
    if received >= due.total:
        surplus = received - due.total
    else:  # faltou parte da multa ou dos juros
        waived = due.total - received
        fee = min(due.fee, received - due.net)
        due = calc.Quote(due.net, fee=fee, interest=received - due.net - fee)
    _close_as_paid(charge, reason)
    payments.register(
        item, due, paid_on=charge.received_on, method=charge.received_method, actor_id=actor_id,
        waived=waived, surplus=surplus, note=reason, charge=charge,
    )  # fmt: skip
    return charge


def _dismiss(charge: Charge, reason: str) -> None:
    charge.status, charge.resolution = S.DISMISSED, reason
    charge.save()
    audit(charge, {"status": [S.REVIEW.value, S.DISMISSED.value]}, reason)


# ------------------------------------------------------------------------------ webhook e simulação


def receive_webhook(provider: str, body: bytes, headers: Mapping[str, str]) -> bool:
    """Autentica o aviso e agenda a consulta. ``False`` se a cobrança não é do ALVORVIA."""
    external_id = gateway_for(provider).parse_webhook(body, headers)
    charge_id = (
        Charge.objects.filter(provider=provider, external_id=external_id).values_list("id", flat=True).first()
        if external_id
        else None
    )
    if charge_id is None:
        return False
    # A tarefa pode falhar por indisponibilidade: a varredura tenta de novo.
    Charge.objects.filter(id=charge_id).update(next_attempt_at=timezone.now())
    schedule(charge_id)
    return True


def simulate_payment(charge_id: uuid.UUID, amount: Decimal | None = None) -> None:
    """Faz o papel do pagador no gateway falso (só desenvolvimento e testes)."""
    charge = get_charge(charge_id)
    gateway = fake_gateway()
    if charge.status != S.ISSUED:
        raise ConflictError("A cobrança não está emitida.", code="charge_not_issued")
    if charge.external_id not in gateway.charges:  # a API reiniciou e a memória se perdeu
        gateway.charges[charge.external_id] = GatewayCharge(charge.external_id, GatewayStatus.OPEN)
    today = timezone.localdate()
    due = calc.quote(charge.amount, charge.due_date, today, charge_terms(charge)).total
    gateway.pay(charge.external_id, amount if amount is not None else due, today)
    process(charge_id)
