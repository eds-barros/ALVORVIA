"""Contas do Financeiro em funções puras: divisão, vencimentos e efeito das movimentações (ADR-0039)."""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")

KEEP = "keep"
CANCEL_FUTURE = "cancel_future"
PRORATE = "prorate"

LOCK = "lock"
EXIT = "exit"
RETURN = "return"


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_EVEN)


def split(total: Decimal, count: int) -> list[Decimal]:
    """Divide em parcelas iguais; a diferença do arredondamento vai para a última (RN-FIN-008)."""
    part = money(total / count)
    return [part] * (count - 1) + [total - part * (count - 1)]


def month_of(on: date) -> date:
    return on.replace(day=1)


def add_months(month: date, months: int) -> date:
    index = month.year * 12 + month.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def due_in(month: date, day: int) -> date:
    """Dia do vencimento no mês; em mês mais curto, o último dia."""
    return month.replace(day=min(day, calendar.monthrange(month.year, month.month)[1]))


@dataclass(frozen=True, slots=True)
class Terms:
    """O que do plano define as parcelas."""

    total: Decimal
    count: int
    first_month: date
    due_day: int
    first_on_enrollment: bool = False
    only_remaining: bool = True


@dataclass(frozen=True, slots=True)
class Line:
    sequence: int
    competence: date
    due_date: date
    amount: Decimal


def schedule(terms: Terms, *, since: date, not_before: date) -> list[Line]:
    """Parcelas de uma matrícula.

    ``since``: data da matrícula ou mês escolhido; meses anteriores não são cobrados se o plano cobra só
    as restantes. ``not_before``: nenhuma parcela nasce vencida.
    """
    lines: list[Line] = []
    for i, amount in enumerate(split(terms.total, terms.count)):
        month = add_months(terms.first_month, i)
        if terms.only_remaining and month < month_of(since):
            continue
        due = max(due_in(month, terms.due_day), not_before)
        if terms.first_on_enrollment and not lines:
            due = not_before
        lines.append(Line(i + 1, month, due, amount))
    return lines


@dataclass(frozen=True, slots=True)
class Move:
    """Saída, trancamento ou retorno, com a data de efetivação."""

    kind: str
    on: date


@dataclass(frozen=True, slots=True)
class Charge:
    """Como a parcela fica depois das movimentações; ``amount`` zero = cancelada."""

    amount: Decimal
    not_before: date | None = None


def after_moves(
    amount: Decimal, competence: date, moves: Iterable[Move], *, exit_policy: str, lock_policy: str
) -> Charge:
    """Refaz a parcela a partir de todo o histórico, na ordem das datas (RN-MAT-005).

    Partir do histórico, e não do último evento, dá o mesmo resultado se os eventos chegarem repetidos ou
    fora de ordem.
    """
    current, not_before = amount, None
    for move in moves:
        month = month_of(move.on)
        if competence < month:
            continue
        if move.kind == RETURN:
            if current != amount:
                current, not_before = amount, move.on
            continue
        policy = lock_policy if move.kind == LOCK else exit_policy
        if policy == KEEP:
            continue
        if competence > month:
            current = ZERO
        elif policy == PRORATE:
            days = calendar.monthrange(month.year, month.month)[1]
            current = min(current, money(amount * (move.on.day - 1) / days))
    return Charge(current, not_before)


HIGHEST = "highest"
SUM = "sum"
CASCADE = "cascade"
HUNDRED = Decimal(100)
MONTH_DAYS = 30


def combined_pct(percents: Iterable[Decimal], stacking: str) -> Decimal:
    """Percentual total dos descontos, nunca acima de 100% (RN-FIN-003)."""
    items = list(percents)
    if not items:
        return Decimal(0)
    if stacking == HIGHEST:
        return max(items)
    if stacking == SUM:
        return min(sum(items, Decimal(0)), HUNDRED)
    rest = Decimal(1)
    for item in items:
        rest *= 1 - item / HUNDRED
    return (1 - rest) * HUNDRED


@dataclass(frozen=True, slots=True)
class LateTerms:
    """Encargos e pontualidade do plano, em percentual."""

    fee_pct: Decimal = ZERO
    interest_pct: Decimal = ZERO
    punctuality_pct: Decimal = ZERO


@dataclass(frozen=True, slots=True)
class Quote:
    """Valor para pagar em uma data."""

    net: Decimal
    punctuality: Decimal = ZERO
    fee: Decimal = ZERO
    interest: Decimal = ZERO

    @property
    def total(self) -> Decimal:
        return self.net - self.punctuality + self.fee + self.interest


def quote(net: Decimal, due_date: date, on: date, rules: LateTerms) -> Quote:
    """Até o vencimento, desconto de pontualidade; depois, multa única e juros por dia corrido, mês de 30 dias."""
    if on <= due_date:
        return Quote(net, punctuality=money(net * rules.punctuality_pct / HUNDRED))
    days = (on - due_date).days
    return Quote(
        net,
        fee=money(net * rules.fee_pct / HUNDRED),
        interest=money(net * rules.interest_pct / HUNDRED * days / MONTH_DAYS),
    )


SATURDAY = 5
# Tolerância para a tarefa que não rodou: depois disso, a etapa é perdida, e não enviada com atraso.
CATCH_UP = timedelta(days=3)


def contact_day(due_date: date, offset: int, *, weekdays_only: bool) -> date:
    """Dia do lembrete. No fim de semana, o aviso até o vencimento é adiantado, e o de atraso, adiado."""
    day = due_date + timedelta(days=offset)
    if weekdays_only and day.weekday() >= SATURDAY:
        after = 7 - day.weekday()
        return day + timedelta(days=after - 3 if offset <= 0 else after)
    return day


def is_contact_day(due_date: date, offset: int, today: date, *, weekdays_only: bool) -> bool:
    """O lembrete sai hoje? O de antes do vencimento nunca sai depois dele."""
    if offset <= 0 and today > due_date:
        return False
    day = contact_day(due_date, offset, weekdays_only=weekdays_only)
    return day <= today <= day + CATCH_UP


BUCKETS = (30, 60, 90)


def bucket(days: int) -> int:
    """Faixa do atraso: 0 para 1 a 30 dias, 1 para 31 a 60, 2 para 61 a 90 e 3 acima disso."""
    return sum(1 for limit in BUCKETS if days > limit)
