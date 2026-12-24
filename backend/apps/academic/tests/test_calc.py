"""Médias (HU-ACA-002, HU-ACA-003; RN-ACA-003, RN-ACA-005)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest

from apps.academic.calc import (
    Item,
    Rules,
    final_average,
    full_year_average,
    round_grade,
    stage_average,
    with_recovery,
    year_average,
    year_max,
)

RULES = Rules(
    Decimal(10),
    1,
    "half_up",
    "weighted",
    "weighted",
    "replace_if_higher",
    {1: Decimal(2), 2: Decimal(2), 3: Decimal(3), 4: Decimal(3)},
)


def test_media_ponderada_do_ano() -> None:
    assert year_average(RULES, {1: Decimal(6), 2: Decimal(7), 3: Decimal(8), 4: Decimal(9)}) == Decimal("7.7")
    assert year_average(
        replace(RULES, final_formula="arithmetic"), {1: Decimal(6), 2: Decimal(7), 3: Decimal(8), 4: Decimal(10)}
    ) == Decimal("7.8")
    assert year_average(replace(RULES, final_formula="sum"), {1: Decimal(20), 2: Decimal(15)}) == Decimal(35)
    assert year_average(RULES, {}) is None


def test_media_da_etapa() -> None:
    items = [Item(Decimal(4), Decimal(5), Decimal(3)), Item(Decimal(6), Decimal(10), Decimal(1))]
    assert stage_average(RULES, items) == Decimal("7.5")
    assert stage_average(replace(RULES, stage_formula="arithmetic"), items) == Decimal("7.0")
    assert stage_average(replace(RULES, stage_formula="sum"), items) == Decimal("10.0")
    assert stage_average(RULES, []) is None


@pytest.mark.parametrize(
    ("policy", "recovery", "expected"),
    [
        ("replace_if_higher", Decimal(7), Decimal(7)),
        ("replace_if_higher", Decimal(3), Decimal(5)), ("average", Decimal(8), Decimal("6.5")),
        ("replace", Decimal(3), Decimal(3)), ("none", Decimal(9), Decimal(5)), ("replace", None, Decimal(5)),
    ],
)  # fmt: skip
def test_recuperacao(policy: str, recovery: Decimal | None, expected: Decimal) -> None:
    assert with_recovery(replace(RULES, recovery_policy=policy), Decimal(5), recovery) == expected


@pytest.mark.parametrize(
    ("mode", "value", "expected"),
    [("half_up", "6.65", "6.7"), ("truncate", "6.69", "6.6"), ("half_step", "6.24", "6"), ("half_step", "6.25", "6.5")],
)
def test_arredondamento(mode: str, value: str, expected: str) -> None:
    assert round_grade(Decimal(value), replace(RULES, rounding=mode)) == Decimal(expected)


@pytest.mark.parametrize(
    ("policy", "exam", "expected"),
    [("none", 9, "4"), ("replace_if_higher", 3, "4"), ("replace_if_higher", 7, "7"), ("average", 7, "5.5"),
     ("replace", 3, "3")],
)  # fmt: skip
def test_recuperacao_final(policy: str, exam: int, expected: str) -> None:
    assert final_average(RULES, Decimal(4), Decimal(exam), policy) == Decimal(expected)
    assert final_average(RULES, Decimal(4), None, policy) == Decimal(4)


def test_ano_incompleto() -> None:
    points = replace(RULES, final_formula="sum")
    assert (year_max(RULES, 4), year_max(points, 4)) == (Decimal(10), Decimal(40))
    # Na média, a etapa que o aluno não cursou sai da conta; na soma, os pontos são projetados.
    assert full_year_average(RULES, {3: Decimal(6), 4: Decimal(8)}, 4) == Decimal(7)
    assert full_year_average(points, {3: Decimal(6), 4: Decimal(8)}, 4) == Decimal(28)
    assert full_year_average(points, {}, 4) is None
