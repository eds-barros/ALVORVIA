"""Fluxo de caixa por mês: o que entrou, o que saiu e o que ainda vence (RF-FIN-010, ADR-0052)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import F, Q, Sum
from django.db.models.functions import TruncMonth

from apps.finance import calc
from apps.finance.models import Installment, Payable, PayablePayment, Payment

BEFORE, AFTER = 2, 3


@dataclass(frozen=True, slots=True)
class Month:
    """``to_receive`` e ``to_pay``: vencem no mês e seguem em aberto. Nada é contado duas vezes."""

    month: date
    received: Decimal
    to_receive: Decimal
    paid: Decimal
    to_pay: Decimal

    @property
    def realized(self) -> Decimal:
        return self.received - self.paid

    @property
    def projected(self) -> Decimal:
        return self.realized + self.to_receive - self.to_pay


@dataclass(frozen=True, slots=True)
class CategoryTotal:
    name: str
    amount: Decimal


@dataclass(frozen=True, slots=True)
class Flow:
    months: list[Month]
    categories: list[CategoryTotal]


def flow(units: set[uuid.UUID] | None, today: date, *, before: int = BEFORE, after: int = AFTER) -> Flow:
    """``units`` nulo: todas. Contas aguardando aprovação entram no previsto; recusadas e canceladas, não."""
    first = calc.add_months(calc.month_of(today), -before)
    starts = [calc.add_months(first, i) for i in range(before + after + 1)]
    window = (starts[0], calc.add_months(starts[-1], 1) - timedelta(days=1))
    in_units = Q() if units is None else Q(unit_id__in=units)
    in_accounts = Q() if units is None else Q(account__unit_id__in=units)
    installments = Installment.objects.filter(in_accounts).order_by()
    payables = Payable.objects.filter(in_units).order_by()
    unpaid = payables.filter(status__in=[Payable.Status.PENDING, Payable.Status.OPEN], due_date__range=window)

    def by_month(rows: object) -> dict[date, Decimal]:
        return dict(rows.values_list("month", "total"))  # type: ignore[attr-defined]

    due = TruncMonth("due_date")
    to_receive = by_month(
        installments.filter(status=Installment.Status.OPEN, due_date__range=window)
        .annotate(month=due).values("month").annotate(total=Sum(F("amount") - F("discount_amount")))
    )  # fmt: skip
    received = by_month(
        Payment.objects.filter(installment__in=installments.values("id"), paid_on__range=window).order_by()
        .annotate(month=TruncMonth("paid_on")).values("month").annotate(total=Sum("amount"))
    )  # fmt: skip
    to_pay = by_month(unpaid.annotate(month=due).values("month").annotate(total=Sum("amount")))
    paid = by_month(
        PayablePayment.objects.filter(payable__in=payables.values("id"), paid_on__range=window).order_by()
        .annotate(month=TruncMonth("paid_on")).values("month").annotate(total=Sum("amount"))
    )  # fmt: skip
    months = [
        Month(m, received.get(m, calc.ZERO), to_receive.get(m, calc.ZERO), paid.get(m, calc.ZERO),
              to_pay.get(m, calc.ZERO))
        for m in starts
    ]  # fmt: skip
    valid = [Payable.Status.PENDING, Payable.Status.OPEN, Payable.Status.PAID]
    totals = (
        payables.filter(status__in=valid, competence__range=window)
        .values("category__name").annotate(total=Sum("amount")).order_by("-total", "category__name")
    )  # fmt: skip
    return Flow(months, [CategoryTotal(name, total) for name, total in totals.values_list("category__name", "total")])
