"""Cálculo de médias, sem banco: a mesma conta serve à grade, ao fechamento e ao simulador (RN-ACA-003/005)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

ZERO = Decimal("0")


@dataclass(frozen=True, slots=True)
class Rules:
    max_value: Decimal
    decimal_places: int
    rounding: str
    stage_formula: str
    final_formula: str
    recovery_policy: str
    #: Ordem da etapa → peso; ausente pesa 1.
    weights: Mapping[int, Decimal] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Item:
    """Nota lançada em uma avaliação."""

    value: Decimal
    max_score: Decimal
    weight: Decimal = Decimal("1")


def round_grade(value: Decimal, rules: Rules) -> Decimal:
    if rules.rounding == "half_step":
        return (value * 2).quantize(Decimal("1"), ROUND_HALF_UP) / 2
    mode = ROUND_DOWN if rules.rounding == "truncate" else ROUND_HALF_UP
    return value.quantize(Decimal(1).scaleb(-rules.decimal_places), mode)


def _combine(formula: str, pairs: list[tuple[Decimal, Decimal]]) -> Decimal:
    """``pairs``: (nota, peso)."""
    if formula == "sum":
        return sum((v for v, _ in pairs), ZERO)
    if formula == "arithmetic":
        pairs = [(v, Decimal("1")) for v, _ in pairs]
    return sum((v * w for v, w in pairs), ZERO) / sum((w for _, w in pairs), ZERO)


def stage_average(rules: Rules, items: Iterable[Item]) -> Decimal | None:
    """Média da etapa com o que já foi lançado; ``None`` sem nenhuma nota.

    Nas médias, cada nota é levada à escala do sistema. Na soma, os pontos entram como estão.
    """
    rows = list(items)
    if not rows:
        return None
    is_sum = rules.stage_formula == "sum"
    pairs = [(i.value if is_sum else i.value * rules.max_value / i.max_score, i.weight) for i in rows]
    return round_grade(_combine(rules.stage_formula, pairs), rules)


def with_recovery(rules: Rules, average: Decimal | None, recovery: Decimal | None) -> Decimal | None:
    if average is None or recovery is None or rules.recovery_policy == "none":
        return average
    if rules.recovery_policy == "replace":
        return round_grade(recovery, rules)
    if rules.recovery_policy == "average":
        return round_grade((average + recovery) / 2, rules)
    return max(average, round_grade(recovery, rules))


def year_average(rules: Rules, stages: Mapping[int, Decimal]) -> Decimal | None:
    """Média do ano com as etapas informadas (ordem → média final da etapa)."""
    if not stages:
        return None
    pairs = [(v, rules.weights.get(seq, Decimal("1"))) for seq, v in sorted(stages.items())]
    return round_grade(_combine(rules.final_formula, pairs), rules)
