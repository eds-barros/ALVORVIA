"""Relatórios de turma: frequência, ata de notas da etapa e ata de resultados finais (RF-BI-002, ADR-0045).

Os números vêm das mesmas apurações das telas e do boletim. Parecer descritivo e motivo do conselho não são
exportados: podem trazer dado sensível.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from apps.academic import frequency, report_cards, results
from apps.academic.models import ClassResult, FinalResult, Outcome
from apps.core.exceptions import ConflictError, NotFoundError
from apps.core.tabular import Column, TableReport
from apps.curriculum.interfaces import ClassGroupInfo
from apps.enrollment.interfaces import class_roster, status_label
from apps.institution.interfaces import period_names, unit_names
from apps.people.interfaces import student_infos

SIGNATURES = ("Secretaria", "Direção")
RA, STUDENT = Column("RA", width=3), Column("Aluno", width=4.8)


def _head(group: ClassGroupInfo) -> list[tuple[str, str]]:
    return [
        ("Unidade", unit_names([group.unit_id]).get(group.unit_id, "")),
        ("Período", period_names([group.academic_period_id]).get(group.academic_period_id, "")),
        ("Turma", f"{group.name} ({group.level_name})"),
    ]


def _by_name(rows: list[list[Any]]) -> list[list[Any]]:
    return sorted(rows, key=lambda r: str(r[1] or "").casefold())


def frequency_report(group: ClassGroupInfo) -> TableReport:
    """Faltas e percentual de presença de cada aluno no período, em horas-aula, até a última chamada."""
    items = frequency.frequencies(class_roster(group.id))
    students = student_infos({x.enrollment.student_id for x in items})
    rows: list[list[Any]] = []
    for x in items:
        student, limit = students.get(x.enrollment.student_id), x.limit_hours if x.limit_hours > 0 else None
        situation = None
        if limit is not None:
            situation = "Acima do limite de faltas" if x.total.absent > limit else "Dentro do limite"
        rows.append(
            [
                student.registration_number if student else None, student.name if student else None,
                status_label(x.enrollment.status), x.total.given, x.total.absent, x.total.justified,
                x.total.attendance_pct, limit, situation,
            ]
        )  # fmt: skip
    columns = [
        RA, STUDENT, Column("Matrícula", width=2), Column("Aulas dadas", "number", 1.7),
        Column("Faltas", "number", 1.5), Column("Justificadas", "number", 1.9), Column("Frequência", "pct", 1.8),
        Column("Limite de faltas", "number", 1.8), Column("Situação", width=3.2),
    ]  # fmt: skip
    minimum = f"{items[0].min_pct.normalize():f}".replace(".", ",") if items else "—"
    notes = [
        "Valores em horas-aula, só das aulas com chamada feita. Falta justificada também conta como falta.",
        f"Limite de faltas: carga horária do período para a frequência mínima de {minimum}%.",
    ]
    return TableReport("Frequência por turma", columns, _by_name(rows), _head(group), notes=notes)


def _subjects(names: set[str]) -> list[str]:
    return sorted(names, key=str.casefold)


def stage_grades_report(group: ClassGroupInfo, stage_id: uuid.UUID) -> TableReport:
    """Notas e faltas de uma etapa. Só entra o que os professores já fecharam."""
    stage = next((s for s in results.regular_stages(group.academic_period_id) if s.id == stage_id), None)
    if stage is None:
        raise NotFoundError("Etapa não encontrada neste período letivo.", code="stage_not_found")
    cards = report_cards.cards(class_roster(group.id))
    subjects = _subjects({line.name for card in cards for line in card.subjects})
    rows: list[list[Any]] = []
    has_closed = False
    for card in cards:
        cells = {line.name: c for line in card.subjects for c in line.stages if c.stage_id == stage.id and c.is_closed}
        has_closed = has_closed or bool(cells)
        absences = [c.absent_hours for c in cells.values() if c.absent_hours is not None]
        rows.append(
            [
                card.registration_number, card.student_name,
                *(_stage_value(cells[n]) if n in cells else None for n in subjects),
                sum(absences, Decimal(0)) if absences else None,
            ]
        )  # fmt: skip
    if not has_closed:
        raise ConflictError("Nenhum diário desta etapa foi fechado.", code="report_empty")
    columns = [RA, STUDENT, *(Column(n, "number", 1.7) for n in subjects), Column("Faltas", "number", 1.5)]
    notes = ["“—” (ou célula vazia no Excel) indica disciplina ainda não fechada ou sem nota. Faltas em horas-aula."]
    filters = [*_head(group), ("Etapa", stage.name)]
    return TableReport("Ata de notas", columns, _by_name(rows), filters, notes=notes, signatures=SIGNATURES)


def _stage_value(cell: report_cards.StageCell) -> Any:
    if cell.grade is not None:
        return cell.grade
    return cell.concept or ("Parecer" if cell.report else None)


def _final_value(item: FinalResult) -> Any:
    return item.concept or item.final_average


def final_results_report(group: ClassGroupInfo) -> TableReport:
    """Nota final por disciplina, frequência e situação de cada aluno, da última apuração."""
    item = ClassResult.objects.filter(class_group_id=group.id).exclude(status=ClassResult.Status.OPEN).first()
    found = list(item.students.prefetch_related("subjects")) if item else []
    if item is None or not found:
        raise ConflictError("O resultado desta turma ainda não foi apurado.", code="report_empty")
    students = student_infos({r.student_id for r in found})
    subjects = _subjects({x.subject_name for r in found for x in r.subjects.all()})
    rows: list[list[Any]] = []
    for r in found:
        student, finals = students.get(r.student_id), {x.subject_name: x for x in r.subjects.all()}
        rows.append(
            [
                student.registration_number if student else None, student.name if student else None,
                *(_final_value(finals[n]) if n in finals else None for n in subjects),
                r.attendance_pct, Outcome(r.status).label,
            ]
        )  # fmt: skip
    columns = [
        RA, STUDENT, *(Column(n, "number", 1.7) for n in subjects), Column("Frequência", "pct", 1.7),
        Column("Resultado", width=2.8),
    ]  # fmt: skip
    is_published = item.status == ClassResult.Status.PUBLISHED
    status = "Publicado" if is_published else "Apurado, ainda não publicado"
    notes = [] if is_published else ["Resultado ainda não publicado: pode mudar até a publicação."]
    return TableReport(
        "Ata de resultados finais", columns, _by_name(rows), [*_head(group), ("Resultado", status)], notes=notes,
        signatures=SIGNATURES,
    )  # fmt: skip
