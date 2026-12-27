"""Inadimplência por responsável e por faixa de atraso (T-151)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import F, Q, QuerySet, Sum
from django.db.models.functions import TruncMonth

from apps.finance import calc
from apps.finance.models import DunningNotice, Installment, Payment
from apps.finance.payments import quote_for

Status = Installment.Status
RATE_WINDOW = timedelta(days=365)


@dataclass
class Debtor:
    payer_person_id: uuid.UUID
    student_ids: set[uuid.UUID] = field(default_factory=set)
    installments: int = 0
    amount: Decimal = calc.ZERO
    updated_amount: Decimal = calc.ZERO
    max_delay: int = 0


@dataclass(frozen=True)
class Bucket:
    amount: Decimal
    installments: int


@dataclass(frozen=True)
class Report:
    debtors: list[Debtor]
    buckets: list[Bucket]

    @property
    def amount(self) -> Decimal:
        return sum((b.amount for b in self.buckets), calc.ZERO)

    @property
    def updated_amount(self) -> Decimal:
        return sum((d.updated_amount for d in self.debtors), calc.ZERO)

    @property
    def installments(self) -> int:
        return sum(b.installments for b in self.buckets)


def report(scope: QuerySet[Installment], today: date) -> Report:
    """Agrupa por quem paga as parcelas vencidas, da maior dívida para a menor. As faixas não têm encargos."""
    debtors: dict[uuid.UUID, Debtor] = {}
    amounts, counts = [calc.ZERO] * (len(calc.BUCKETS) + 1), [0] * (len(calc.BUCKETS) + 1)
    overdue = scope.filter(status=Status.OPEN, due_date__lt=today).select_related("account__plan")
    for item in overdue.iterator():
        delay = (today - item.due_date).days
        row = debtors.setdefault(item.account.payer_person_id, Debtor(item.account.payer_person_id))
        row.student_ids.add(item.account.student_id)
        row.installments += 1
        row.amount += item.net_amount
        row.updated_amount += quote_for(item, today).total
        row.max_delay = max(row.max_delay, delay)
        amounts[calc.bucket(delay)] += item.net_amount
        counts[calc.bucket(delay)] += 1
    ordered = sorted(debtors.values(), key=lambda d: (-d.updated_amount, str(d.payer_person_id)))
    return Report(ordered, [Bucket(a, c) for a, c in zip(amounts, counts, strict=True)])


def rate(scope: QuerySet[Installment], today: date) -> Decimal | None:
    """Percentual vencido e não pago do que venceu nos últimos 12 meses; nulo se nada venceu.

    Os saldos importados ficam de fora: só trazem o que não foi pago e inflariam o resultado.
    """
    is_open = Q(status=Status.OPEN)
    totals = scope.filter(
        account__enrollment_id__isnull=False, status__in=[Status.OPEN, Status.PAID], due_date__lt=today,
        due_date__gte=today - RATE_WINDOW,
    ).aggregate(
        due=Sum(F("amount") - F("discount_amount")), late=Sum(F("amount") - F("discount_amount"), filter=is_open)
    )  # fmt: skip
    if not totals["due"]:
        return None
    return Decimal((totals["late"] or calc.ZERO) * calc.HUNDRED / totals["due"]).quantize(Decimal("0.1"))


@dataclass(frozen=True, slots=True)
class Month:
    month: date
    expected: Decimal
    received: Decimal


def monthly(scope: QuerySet[Installment], today: date, months: int = 6) -> list[Month]:
    """Previsto (parcelas que vencem no mês) e recebido (pagamentos do mês, menos estornos), até o mês atual."""
    index = today.year * 12 + today.month - 1
    starts = [date(i // 12, i % 12 + 1, 1) for i in range(index - months + 1, index + 2)]
    window = (starts[0], starts[-1] - timedelta(days=1))
    expected = (
        scope.filter(status__in=[Status.OPEN, Status.PAID], due_date__range=window)
        .order_by().annotate(month=TruncMonth("due_date")).values("month")
        .annotate(total=Sum(F("amount") - F("discount_amount"))).values_list("month", "total")
    )  # fmt: skip
    received = (
        Payment.objects.filter(installment__in=scope.order_by().values("id"), paid_on__range=window)
        .order_by().annotate(month=TruncMonth("paid_on")).values("month")
        .annotate(total=Sum("amount")).values_list("month", "total")
    )  # fmt: skip
    due, paid = dict(expected), dict(received)
    return [Month(m, due.get(m, calc.ZERO), paid.get(m, calc.ZERO)) for m in starts[:-1]]


def last_notices(payer_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, DunningNotice]:
    """Último lembrete de cada responsável, enviado ou não."""
    rows = (
        DunningNotice.objects.filter(installment__account__payer_person_id__in=list(payer_ids))
        .annotate(payer=F("installment__account__payer_person_id"))
        .order_by("payer", "-created_at")
        .distinct("payer")
    )
    return {n.payer: n for n in rows}
