"""Baixa, encargos e estorno (RF-FIN-005, RF-FIN-006; RN-FIN-004, RN-FIN-005, RN-FIN-007; HU-FIN-004)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import ClassVar

from django.db import connection, transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.finance import calc, charges
from apps.finance.discounts import check_reason
from apps.finance.installments import locked, sync
from apps.finance.models import Charge, EnrollmentAccount, Installment, Payment
from apps.finance.plans import late_terms
from apps.platform.interfaces import schema_has_module

Status = Installment.Status


@dataclass(frozen=True, kw_only=True)
class PaymentReceived(DomainEvent):
    """Parcela paga, no balcão ou pelo gateway. Leva só identificadores e o número (zero: saldo importado)."""

    event_type: ClassVar[str] = "PaymentReceived"
    aggregate_type: ClassVar[str] = "finance.Payment"

    installment_id: uuid.UUID
    student_id: uuid.UUID
    payer_person_id: uuid.UUID
    sequence: int


def quote_for(item: Installment, on: date) -> calc.Quote:
    """Valor da parcela para pagamento na data. Exige ``account__plan`` carregado."""
    return calc.quote(item.net_amount, item.due_date, on, late_terms(item.account.plan))


@dataclass(frozen=True)
class PaymentInput:
    paid_on: date
    method: str
    # Total mostrado na tela: se mudou no meio tempo, a baixa é recusada.
    expected_total: Decimal
    waive_charges: bool = False
    note: str = ""


def register(
    item: Installment, due: calc.Quote, *, paid_on: date, method: str, actor_id: uuid.UUID | None,
    waived: Decimal = calc.ZERO, surplus: Decimal = calc.ZERO, note: str = "", charge: Charge | None = None,
) -> Payment:  # fmt: skip
    """Grava a baixa de uma parcela em aberto e já travada."""
    total = due.total + surplus
    payment: Payment = Payment.objects.create(
        installment=item, charge=charge, paid_on=paid_on, method=method, net_amount=due.net,
        punctuality_amount=due.punctuality, fee_amount=due.fee, interest_amount=due.interest, amount=total,
        waived_charges=waived, surplus_amount=surplus, note=note, recorded_by=actor_id,
    )  # fmt: skip
    item.status, item.paid_on, item.paid_amount, item.needs_review = Status.PAID, paid_on, total, surplus > 0
    item.save(update_fields=["status", "paid_on", "paid_amount", "needs_review", "updated_at"])
    record(
        AuditAction.CREATE, entity_type=Payment._meta.label, entity_id=payment.id, unit_id=item.account.unit_id,
        changes={"installment": [None, str(item.id)], "amount": [None, str(total)],
                 "paid_on": [None, str(paid_on)], "method": [None, method],
                 "waived_charges": [None, str(waived)], "charge": [None, str(charge.id) if charge else None]},
        reason=note,
    )  # fmt: skip
    publish(
        PaymentReceived(
            aggregate_id=payment.id, installment_id=item.id, student_id=item.account.student_id,
            payer_person_id=item.account.payer_person_id, sequence=0 if item.description else item.sequence,
        )
    )  # fmt: skip
    charges.follow(item)
    return payment


@transaction.atomic
def receive(installment_id: uuid.UUID, data: PaymentInput, *, actor_id: uuid.UUID) -> Payment:
    """Registra o pagamento integral da parcela. Dispensar multa e juros exige motivo."""
    item = locked(installment_id)
    charges.check_not_in_review(item)
    if data.paid_on > timezone.localdate():
        raise DomainError(
            "A data do pagamento não pode ser futura.", code="validation_error",
            errors={"paid_on": ["A data do pagamento não pode ser futura."]},
        )  # fmt: skip
    due = quote_for(item, data.paid_on)
    waived = calc.ZERO
    note = data.note.strip()
    if data.waive_charges and due.fee + due.interest > 0:
        note = check_reason(note)
        waived = due.fee + due.interest
        due = calc.Quote(due.net, punctuality=due.punctuality)
    if due.total != data.expected_total:
        raise ConflictError("O valor devido mudou. Confira o novo total.", code="amount_changed")
    return register(item, due, paid_on=data.paid_on, method=data.method, actor_id=actor_id, waived=waived, note=note)


@transaction.atomic
def reverse(installment_id: uuid.UUID, reason: str, *, actor_id: uuid.UUID) -> Payment:
    """Estorna o pagamento vigente com um lançamento contrário; a parcela volta a ficar em aberto."""
    reason = check_reason(reason)
    # Mesma ordem de travas de ``sync``: a conta antes da parcela.
    list(EnrollmentAccount.objects.select_for_update().filter(installments__id=installment_id))
    item = (
        Installment.objects.select_for_update(of=("self",)).select_related("account").filter(id=installment_id).first()
    )
    if item is None:
        raise NotFoundError("Parcela não encontrada.", code="installment_not_found")
    paid = Payment.objects.filter(installment=item, reverses__isnull=True, reversal__isnull=True).first()
    if item.status != Status.PAID or paid is None:
        raise ConflictError("A parcela não tem pagamento para estornar.", code="installment_not_paid")
    reversal: Payment = Payment.objects.create(
        installment=item, reverses=paid, paid_on=timezone.localdate(), method=paid.method,
        net_amount=-paid.net_amount, punctuality_amount=-paid.punctuality_amount, fee_amount=-paid.fee_amount,
        interest_amount=-paid.interest_amount, amount=-paid.amount, note=reason, recorded_by=actor_id,
    )  # fmt: skip
    item.status, item.paid_on, item.paid_amount, item.needs_review = Status.OPEN, None, None, False
    item.save(update_fields=["status", "paid_on", "paid_amount", "needs_review", "updated_at"])
    record(
        AuditAction.CREATE, entity_type=Payment._meta.label, entity_id=reversal.id, unit_id=item.account.unit_id,
        changes={"reverses": [None, str(paid.id)], "amount": [None, str(reversal.amount)]}, reason=reason,
    )  # fmt: skip
    # Descontos e movimentações registrados enquanto ela estava paga passam a valer.
    if item.account.enrollment_id is not None:
        sync(item.account.enrollment_id)
    return reversal


class FinancialStanding:
    """Implementa ``core.ports.FinancialStandingPort`` (RN-MAT-003)."""

    def overdue_students(self, student_ids: set[uuid.UUID]) -> set[uuid.UUID]:
        if not schema_has_module(connection.schema_name, "finance"):  # type: ignore[attr-defined]
            return set()
        rows = Installment.objects.filter(
            account__student_id__in=student_ids, status=Status.OPEN, due_date__lt=timezone.localdate()
        )
        return set(rows.values_list("account__student_id", flat=True))
