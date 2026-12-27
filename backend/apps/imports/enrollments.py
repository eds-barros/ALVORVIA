"""Validação e gravação das matrículas em vigor no sistema de origem (RF-IMP-006, ADR-0050).

Cada linha põe um aluno já importado na turma em que ele estuda hoje. Sem isso, a rematrícula online não o
encontra. A matrícula nasce ativa, sem contrato e sem parcelas: o contrato é o do sistema anterior, e as
dívidas entram pelos saldos em aberto.
"""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from apps.curriculum.interfaces import ClassGroupInfo, class_groups_for
from apps.enrollment.interfaces import import_current_enrollment, seats_taken, students_enrolled
from apps.imports.balances import Lookup, find_payer, find_student, load
from apps.imports.spreadsheet import Sheet
from apps.imports.validation import RowResult
from apps.institution.interfaces import PeriodInfo, unit_periods


def _key(name: str) -> str:
    return " ".join(name.split()).casefold()


@dataclass
class _Places:
    """Períodos e turmas de cada unidade, lidos uma vez, e as vagas que a planilha vai ocupando."""

    periods: dict[uuid.UUID, dict[str, PeriodInfo]] = field(default_factory=dict)
    groups: dict[uuid.UUID, dict[str, ClassGroupInfo]] = field(default_factory=dict)
    enrolled: dict[uuid.UUID, set[uuid.UUID]] = field(default_factory=dict)
    taken: Counter[uuid.UUID] = field(default_factory=Counter)

    def period(self, unit_id: uuid.UUID, name: str) -> PeriodInfo | None:
        if unit_id not in self.periods:
            self.periods[unit_id] = {_key(p.name): p for p in unit_periods(unit_id) if p.education_level == "basic"}
        return self.periods[unit_id].get(_key(name))

    def group(self, period: PeriodInfo, name: str) -> ClassGroupInfo | None:
        if period.id not in self.groups:
            found = class_groups_for(period.unit_id, period.id)
            self.groups[period.id] = {_key(g.name): g for g in found}
            self.enrolled[period.id] = students_enrolled(period.id)
            self.taken.update(seats_taken([g.id for g in found]))
        return self.groups[period.id].get(_key(name))


def _place(row: RowResult, unit_id: uuid.UUID, places: _Places) -> ClassGroupInfo | None:
    period_name, group_name = row.raw.get("periodo", ""), row.raw.get("turma", "")
    if not period_name:
        row.error("periodo", "Informe o período letivo.")
    if not group_name:
        row.error("turma", "Informe a turma.")
    if not period_name or not group_name:
        return None
    period = places.period(unit_id, period_name)
    if period is None:
        row.error("periodo", "Não há período letivo aberto com este nome na unidade do aluno.")
        return None
    group = places.group(period, group_name)
    if group is None:
        row.error("turma", "Não há turma aberta com este nome no período.")
    return group


def _row(line: int, raw: dict[str, str], ctx: Lookup, places: _Places) -> RowResult:
    row = RowResult(line, raw)
    student = find_student(row, ctx)
    payer = find_payer(row, ctx, student) if student else None
    group = _place(row, student.unit_id, places) if student else None
    if student and not student.is_complete:
        row.error("", "O cadastro do aluno está incompleto. Complete-o antes de importar a matrícula.")
    if student and group:
        enrolled = places.enrolled[group.academic_period_id]
        if student.id in enrolled:
            row.error("periodo", "O aluno já tem matrícula neste período.")
        elif places.taken[group.id] >= group.capacity:
            row.error("turma", "A turma está sem vagas. Aumente a capacidade dela ou confira a planilha.")
        elif row.status != "invalid":
            enrolled.add(student.id)
            places.taken[group.id] += 1
    row.normalized = {
        "student_id": str(student.id) if student else None,
        "student_name": student.name if student else "",
        "unit_name": ctx.units.get(student.unit_id, "") if student else "",
        "payer_person_id": str(payer[0]) if payer else None,
        "payer_name": payer[1] if payer else "",
        "class_group_id": str(group.id) if group else None,
        "class_group_name": group.name if group else "",
    }
    return row


def validate(sheet: Sheet, source_system: str, unit_ids: set[uuid.UUID] | None) -> list[RowResult]:
    """Valida todas as linhas. ``unit_ids``: unidades que o ator alcança (``None`` = todas)."""
    ctx, places = load(sheet, source_system, unit_ids), _Places()
    return [_row(line, raw, ctx, places) for line, raw in sheet.rows]


def save(data: dict[str, Any], source_system: str, actor_id: uuid.UUID | None) -> uuid.UUID:
    return import_current_enrollment(
        uuid.UUID(data["student_id"]), uuid.UUID(data["class_group_id"]), uuid.UUID(data["payer_person_id"]),
        source_system=source_system, actor_id=actor_id,
    )  # fmt: skip
