"""Contas do Financeiro em funções puras: divisão, vencimentos e efeito das movimentações (ADR-0039)."""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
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
