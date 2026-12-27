"""Geração e ajuste de parcelas (RF-FIN-002, RF-FIN-014; RN-FIN-002, RN-MAT-005)."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.enrollment.interfaces import EnrollmentInfo, enrollment_info, enrollment_moves
from apps.finance import calc, charges, discounts
from apps.finance.discounts import check_reason
from apps.finance.models import EnrollmentAccount, Installment, Payment
from apps.finance.plans import plan_for, terms

Status = Installment.Status
Source = Installment.CancelSource
# Tipos de movimentação que mexem nas parcelas; a transferência interna só muda a unidade da conta.
MOVES = {
    "lock": calc.LOCK,
    "cancel": calc.EXIT,
    "external_transfer": calc.EXIT,
    "return": calc.RETURN,
}


def _invalid(field: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field: [message]})


def _audit(item: Installment, changes: dict[str, Any], reason: str = "") -> None:
    record(
        AuditAction.UPDATE, entity_type=Installment._meta.label, entity_id=item.id,
        unit_id=item.account.unit_id, changes=changes, reason=reason,
    )  # fmt: skip


def _is_billable(info: EnrollmentInfo | None) -> bool:
    return info is not None and info.status == "active" and info.confirmed_on is not None


@transaction.atomic
def generate(enrollment_id: uuid.UUID, *, start_month: date | None = None) -> EnrollmentAccount | None:
    """Gera as parcelas da matrícula ativa, uma única vez (RN-FIN-002).

    Devolve ``None`` se a matrícula não está ativa, se veio de outro sistema (a dívida dela entra pelos
    saldos, ADR-0050), se não há plano para a série ou se não resta mês a cobrar; nestes dois últimos
    casos, ela segue na lista de matrículas sem parcelas. ``start_month``: primeiro mês cobrado, na
    geração manual.
    """
    existing: EnrollmentAccount | None = EnrollmentAccount.objects.filter(enrollment_id=enrollment_id).first()
    if existing is not None:
        return existing
    info = enrollment_info(enrollment_id)
    if info is None or info.confirmed_on is None or info.imported or not _is_billable(info):
        return None
    plan = plan_for(info)
    if plan is None:
        return None
    rules = terms(plan)
    if start_month is not None:
        rules = replace(rules, only_remaining=True)
    lines = calc.schedule(rules, since=start_month or info.confirmed_on, not_before=timezone.localdate())
    if not lines:
        return None
    account, created = EnrollmentAccount.objects.get_or_create(
        enrollment_id=info.id,
        defaults={
            "student_id": info.student_id, "payer_person_id": info.financial_guardian_id, "unit_id": info.unit_id,
            "plan": plan, "total_amount": sum((x.amount for x in lines), calc.ZERO),
        },
    )  # fmt: skip
    if not created:  # pragma: no cover - corrida entre o evento e a geração manual
        return account
    Installment.objects.bulk_create(
        Installment(
            account=account, sequence=x.sequence, competence=x.competence, due_date=x.due_date,
            original_amount=x.amount, amount=x.amount,
        )
        for x in lines
    )  # fmt: skip
    record(
        AuditAction.CREATE, entity_type=EnrollmentAccount._meta.label, entity_id=account.id, unit_id=account.unit_id,
        changes={"plan": [None, plan.name], "installments": [None, len(lines)],
                 "total_amount": [None, str(account.total_amount)]},
    )  # fmt: skip
    # Na geração tardia, a matrícula já pode ter trancado e voltado.
    sync(enrollment_id)
    return account


@transaction.atomic
def sync(enrollment_id: uuid.UUID) -> int:
    """Ajusta as parcelas ao histórico de movimentações e aos descontos. Devolve quantas mudaram.

    Parcela cancelada pelo Financeiro fica como está. Parcela paga também, mas é marcada para revisão se a
    movimentação reduziu o que era devido (possível devolução).
    """
    info = enrollment_info(enrollment_id)
    if info is not None:
        discounts.follow_unit(enrollment_id, info.unit_id)
    account = (
        EnrollmentAccount.objects.select_for_update(of=("self",))
        .select_related("plan")
        .filter(enrollment_id=enrollment_id)
        .first()
    )
    if account is None or account.plan is None or info is None:
        return 0
    if account.unit_id != info.unit_id:
        record(
            AuditAction.UPDATE, entity_type=EnrollmentAccount._meta.label, entity_id=account.id,
            unit_id=info.unit_id, changes={"unit_id": [str(account.unit_id), str(info.unit_id)]},
        )  # fmt: skip
        account.unit_id = info.unit_id
        account.save(update_fields=["unit_id", "updated_at"])
    moves = [calc.Move(MOVES[m.kind], m.effective_date) for m in enrollment_moves(enrollment_id) if m.kind in MOVES]
    grants = discounts.effective(enrollment_id)
    changed = 0
    for item in account.installments.select_for_update().exclude(cancel_source=Source.MANUAL):
        item.account = account
        target = calc.after_moves(
            item.original_amount, item.competence, moves,
            exit_policy=account.plan.exit_policy, lock_policy=account.plan.lock_policy,
        )  # fmt: skip
        percent = calc.combined_pct(discounts.percents_in(grants, item.competence), account.plan.stacking)
        changed += _review(item, target) if item.status == Status.PAID else _apply(item, target, percent)
    return changed


def _review(item: Installment, target: calc.Charge) -> bool:
    has_surplus = Payment.objects.filter(installment=item, reversal__isnull=True, surplus_amount__gt=0).exists()
    needs_review = target.amount < item.amount or has_surplus
    if needs_review == item.needs_review:
        return False
    item.needs_review = needs_review
    item.save(update_fields=["needs_review", "updated_at"])
    _audit(item, {"needs_review": [not needs_review, needs_review]}, "Movimentação da matrícula")
    return True


def _apply(item: Installment, target: calc.Charge, percent: Decimal) -> bool:
    is_cancelled = target.amount == calc.ZERO and item.original_amount > calc.ZERO
    amount = item.amount if is_cancelled else target.amount
    discount = calc.money(amount * percent / calc.HUNDRED)
    status = Status.CANCELLED if is_cancelled else Status.WAIVED if discount == amount else Status.OPEN
    if (status, amount, discount) == (item.status, item.amount, item.discount_amount):
        return False
    changes: dict[str, Any] = {
        "status": [item.status, status],
        "amount": [str(item.amount), str(amount)],
        "discount_amount": [str(item.discount_amount), str(discount)],
    }
    if item.status == Status.CANCELLED and target.not_before and item.due_date < target.not_before:
        changes["due_date"] = [str(item.due_date), str(target.not_before)]
        item.due_date = target.not_before
    item.status, item.amount, item.discount_amount = status, amount, discount
    item.cancel_source = Source.MOVEMENT if is_cancelled else ""
    item.save()
    _audit(item, changes, "Movimentação da matrícula ou desconto")
    charges.follow(item)
    return True


def locked(installment_id: uuid.UUID) -> Installment:
    item: Installment | None = (
        Installment.objects.select_for_update(of=("self",))
        .select_related("account__plan")
        .filter(id=installment_id)
        .first()
    )  # fmt: skip
    if item is None:
        raise NotFoundError("Parcela não encontrada.", code="installment_not_found")
    if item.status != Status.OPEN:
        raise ConflictError("Só parcelas em aberto podem mudar.", code="installment_not_open")
    return item


@transaction.atomic
def change_due_date(installment_id: uuid.UUID, due_date: date, reason: str) -> Installment:
    reason, item = check_reason(reason), locked(installment_id)
    if due_date < timezone.localdate():
        raise _invalid("due_date", "Use a data de hoje ou uma data futura.")
    before, item.due_date = item.due_date, due_date
    item.save(update_fields=["due_date", "updated_at"])
    _audit(item, {"due_date": [str(before), str(due_date)]}, reason)
    charges.follow(item)
    return item


@transaction.atomic
def cancel(installment_id: uuid.UUID, reason: str) -> Installment:
    reason, item = check_reason(reason), locked(installment_id)
    item.status, item.cancel_source, item.cancel_reason = Status.CANCELLED, Source.MANUAL, reason
    item.save(update_fields=["status", "cancel_source", "cancel_reason", "updated_at"])
    _audit(item, {"status": [Status.OPEN.value, Status.CANCELLED.value]}, reason)
    charges.follow(item)
    return item
