"""Contas das parcelas: divisão, vencimentos e efeito das movimentações (RN-FIN-001, RN-FIN-008, RN-MAT-005)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from apps.finance import calc
from apps.finance.calc import CANCEL_FUTURE, EXIT, KEEP, LOCK, PRORATE, RETURN, Move

YEARLY = calc.Terms(total=Decimal("10000"), count=12, first_month=date(2027, 1, 1), due_day=31)
AMOUNT = Decimal("1000.00")


def test_divisao_leva_a_diferenca_para_a_ultima() -> None:
    parts = calc.split(Decimal("10000.00"), 12)
    assert parts == [Decimal("833.33")] * 11 + [Decimal("833.37")]
    assert calc.split(Decimal("100.00"), 3) == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]
    assert calc.split(Decimal("0.05"), 3) == [Decimal("0.02"), Decimal("0.02"), Decimal("0.01")]


@pytest.mark.parametrize("total", ["10000", "9999.99", "0.24", "12345.67"])
@pytest.mark.parametrize("count", [1, 7, 12, 24])
def test_soma_das_parcelas_e_sempre_o_total(total: str, count: int) -> None:
    parts = calc.split(Decimal(total), count)
    assert (len(parts), sum(parts)) == (count, Decimal(total))
    assert min(parts) >= 0


def test_vencimento_no_ultimo_dia_de_mes_curto_e_virada_do_ano() -> None:
    lines = calc.schedule(replace(YEARLY, first_month=date(2027, 11, 1), count=6), since=date(2027, 11, 1),
                          not_before=date(2027, 11, 1))  # fmt: skip
    assert [x.due_date for x in lines] == [
        date(2027, 11, 30), date(2027, 12, 31), date(2028, 1, 31), date(2028, 2, 29), date(2028, 3, 31),
        date(2028, 4, 30),
    ]  # fmt: skip


def test_entrada_no_meio_do_periodo() -> None:
    joined = date(2027, 3, 20)
    terms = replace(YEARLY, due_day=10)
    lines = calc.schedule(terms, since=joined, not_before=joined)
    assert [x.sequence for x in lines] == list(range(3, 13))
    # O dia 10 já passou: a parcela do mês não nasce vencida.
    assert [x.due_date for x in lines[:2]] == [joined, date(2027, 4, 10)]
    everything = calc.schedule(replace(terms, only_remaining=False), since=joined, not_before=joined)
    assert len(everything) == 12
    assert all(x.due_date == joined for x in everything[:3])


def test_primeira_parcela_na_matricula_antes_do_periodo() -> None:
    joined = date(2026, 11, 15)
    lines = calc.schedule(replace(YEARLY, first_on_enrollment=True), since=joined, not_before=joined)
    assert [x.due_date for x in lines[:2]] == [joined, date(2027, 2, 28)]
    assert lines[0].competence == date(2027, 1, 1)


def _year(moves: list[Move], *, exit_policy: str = CANCEL_FUTURE, lock_policy: str = CANCEL_FUTURE) -> list[Decimal]:
    return [
        calc.after_moves(AMOUNT, date(2027, m, 1), moves, exit_policy=exit_policy, lock_policy=lock_policy).amount
        for m in range(1, 13)
    ]


def test_saida_conforme_a_politica() -> None:
    leave = [Move(EXIT, date(2027, 6, 16))]
    assert _year(leave) == [AMOUNT] * 6 + [Decimal(0)] * 6
    assert _year(leave, exit_policy=PRORATE) == [AMOUNT] * 5 + [Decimal("500.00")] + [Decimal(0)] * 6
    assert _year(leave, exit_policy=KEEP) == [AMOUNT] * 12
    # Saída no dia 1: nenhum dia do mês é cobrado no proporcional.
    assert _year([Move(EXIT, date(2027, 6, 1))], exit_policy=PRORATE)[5] == 0


def test_trancamento_e_retorno() -> None:
    moves = [Move(LOCK, date(2027, 4, 11)), Move(RETURN, date(2027, 8, 5))]
    assert _year(moves) == [AMOUNT] * 4 + [Decimal(0)] * 3 + [AMOUNT] * 5
    assert _year(moves, lock_policy=PRORATE)[3] == Decimal("333.33")
    back = calc.after_moves(AMOUNT, date(2027, 8, 1), moves, exit_policy=KEEP, lock_policy=CANCEL_FUTURE)
    assert back.not_before == date(2027, 8, 5)
    # Trancar e voltar no mesmo mês não muda nada.
    same = [Move(LOCK, date(2027, 4, 11)), Move(RETURN, date(2027, 4, 20))]
    assert _year(same, lock_policy=PRORATE) == [AMOUNT] * 12
    # Volta e sai de novo.
    assert (
        _year([*moves, Move(EXIT, date(2027, 9, 9))])
        == [AMOUNT] * 4 + [Decimal(0)] * 3 + [AMOUNT] * 2 + [Decimal(0)] * 3
    )


@pytest.mark.parametrize(("stacking", "expected"), [(calc.HIGHEST, "30"), (calc.SUM, "50"), (calc.CASCADE, "44.00")])
def test_acumulacao_dos_descontos(stacking: str, expected: str) -> None:
    percents = [Decimal("30"), Decimal("20")]
    assert calc.combined_pct(percents, stacking) == Decimal(expected)
    assert calc.combined_pct([], stacking) == 0
    assert calc.combined_pct([Decimal("70"), Decimal("60"), Decimal("100")], stacking) == 100


def test_encargos_e_pontualidade() -> None:
    """Cenários da HU-FIN-004."""
    rules = calc.LateTerms(fee_pct=Decimal("2"), interest_pct=Decimal("1"), punctuality_pct=Decimal("5"))
    due = date(2027, 3, 10)
    late = calc.quote(AMOUNT, due, date(2027, 3, 20), rules)
    assert (late.fee, late.interest, late.punctuality, late.total) == (
        Decimal("20.00"), Decimal("3.33"), 0, Decimal("1023.33"),
    )  # fmt: skip
    assert calc.quote(AMOUNT, due, due, rules).total == Decimal("950.00")
    assert calc.quote(AMOUNT, due, date(2027, 3, 11), calc.LateTerms()).total == AMOUNT
