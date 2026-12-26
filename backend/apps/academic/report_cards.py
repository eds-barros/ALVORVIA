"""Boletim por etapa e final (HU-ACA-005; RF-ACA-009, RF-POR-002).

Só entra o que já foi fechado: nota parcial não aparece no portal nem no PDF (UX-Q03, A VALIDAR). O resultado
final aparece depois de publicado. O boletim é gerado na hora e não é arquivado: os dados é que são congelados.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.db import connection
from django.utils import timezone

from apps.academic import pdf, results
from apps.academic.models import ClassResult, EnrollmentResult, FinalResult, Outcome, StageResult
from apps.core.exceptions import ConflictError, NotFoundError
from apps.curriculum.interfaces import class_group_infos, section_infos
from apps.enrollment.interfaces import EnrollmentInfo, SectionMember, enrollment_members
from apps.institution.interfaces import StageInfo, period_names, unit_names
from apps.people.interfaces import student_infos
from apps.platform.interfaces import tenant_legal

ZERO = Decimal("0")


@dataclass(slots=True)
class StageCell:
    stage_id: uuid.UUID
    is_closed: bool = False
    grade: Decimal | None = None
    recovery_score: Decimal | None = None
    concept: str = ""
    report: str = ""
    absent_hours: Decimal | None = None
    is_below: bool = False


@dataclass(slots=True)
class SubjectLine:
    name: str
    stages: list[StageCell]
    final: FinalResult | None = None

    @property
    def exam_score(self) -> Decimal | None:
        """A nota da recuperação final, só quando ela entrou na conta."""
        return self.final.exam_score if self.final and results.is_below_year(self.final) else None


@dataclass(slots=True)
class ReportCard:
    enrollment: EnrollmentInfo
    student_name: str
    registration_number: str
    period_name: str
    class_group_name: str
    level_name: str
    stages: list[StageInfo]
    subjects: list[SubjectLine] = field(default_factory=list)
    #: Só depois de publicado.
    result: EnrollmentResult | None = None

    @property
    def has_content(self) -> bool:
        return any(c.is_closed for s in self.subjects for c in s.stages)


def tenant_id() -> uuid.UUID:
    return uuid.UUID(str(connection.tenant.id))  # type: ignore[attr-defined]


def cards(enrollments: list[EnrollmentInfo]) -> list[ReportCard]:
    """Boletins das matrículas, por nome do aluno."""
    members: dict[uuid.UUID, list[SectionMember]] = defaultdict(list)
    for m in sorted(enrollment_members([e.id for e in enrollments]), key=lambda x: x.start_date):
        members[m.enrollment_id].append(m)
    everyone = [m for rows in members.values() for m in rows]
    sections = section_infos({m.section_id for m in everyone})
    found: dict[tuple[uuid.UUID, uuid.UUID], StageResult] = {
        (r.section_enrollment_id, r.grading_period_id): r
        for r in StageResult.objects.filter(
            section_enrollment_id__in=[m.id for m in everyone], closed_at__isnull=False
        )
    }  # fmt: skip
    published = {
        r.enrollment_id: r
        for r in EnrollmentResult.objects.filter(
            enrollment_id__in=[e.id for e in enrollments], class_result__status=ClassResult.Status.PUBLISHED
        ).prefetch_related("subjects__scheme")
    }
    groups = class_group_infos({e.class_group_id for e in enrollments if e.class_group_id})
    periods = period_names({e.academic_period_id for e in enrollments})
    stages = {p: results.regular_stages(p) for p in periods}
    students = student_infos({e.student_id for e in enrollments})
    out = []
    for e in enrollments:
        student, group = students.get(e.student_id), groups.get(e.class_group_id) if e.class_group_id else None
        card = ReportCard(
            e, student.name if student else "", student.registration_number if student else "",
            periods.get(e.academic_period_id, ""), group.name if group else "", group.level_name if group else "",
            stages.get(e.academic_period_id, []), result=published.get(e.id),
        )  # fmt: skip
        finals = {x.subject_name: x for x in card.result.subjects.all()} if card.result else {}
        lines: dict[str, SubjectLine] = {}
        for m in members[e.id]:
            section = sections.get(m.section_id)
            if section is None:
                continue
            line = lines.setdefault(
                section.subject_name,
                SubjectLine(
                    section.subject_name, [StageCell(s.id) for s in card.stages], finals.get(section.subject_name)
                ),
            )
            for cell in line.stages:
                if row := found.get((m.id, cell.stage_id)):
                    _fill(cell, row)
        card.subjects = sorted(lines.values(), key=lambda x: x.name.casefold())
        out.append(card)
    return sorted(out, key=lambda c: c.student_name.casefold())


@dataclass(frozen=True, slots=True)
class LatestGrade:
    """Último resultado de etapa fechado. O parecer só é indicado: o texto pode citar saúde."""

    subject_name: str
    stage_name: str
    grade: Decimal | None
    concept: str
    closed_on: date


def latest_grade(enrollment: EnrollmentInfo) -> LatestGrade | None:
    """Para o início do portal (RF-POR-002). Como no boletim, nota de etapa aberta não aparece."""
    members = {m.id: m for m in enrollment_members([enrollment.id])}
    stages = {s.id: s.name for s in results.regular_stages(enrollment.academic_period_id)}
    row = (
        StageResult.objects.filter(
            section_enrollment_id__in=list(members), grading_period_id__in=list(stages), closed_at__isnull=False
        )
        .exclude(final_average__isnull=True, closed_concept="", closed_report="")
        .order_by("-closed_at", "id")
        .first()
    )  # fmt: skip
    if row is None or row.closed_at is None:
        return None
    section_id = members[row.section_enrollment_id].section_id
    section = section_infos({section_id}).get(section_id)
    if section is None:
        return None
    return LatestGrade(
        section.subject_name, stages[row.grading_period_id], row.final_average, row.closed_concept,
        timezone.localdate(row.closed_at),
    )  # fmt: skip


def _fill(cell: StageCell, row: StageResult) -> None:
    """Soma as faltas de quem trocou de turma; a nota é a da última turma que lançou."""
    cell.is_closed = True
    cell.absent_hours = (cell.absent_hours or ZERO) + (row.absent_hours or ZERO)
    if row.final_average is not None or row.closed_concept or row.closed_report:
        cell.grade, cell.recovery_score = row.final_average, row.recovery_score
        cell.concept, cell.report = row.closed_concept, row.closed_report


# --------------------------------------------------------------------------- PDF


def number(value: Decimal | None) -> str:
    return "—" if value is None else f"{value.normalize():f}".replace(".", ",")


def grade_text(value: Decimal | None) -> str:
    """Ao menos uma casa: 8 → 8,0; 7,25 → 7,25."""
    if value is None:
        return "—"
    text = f"{value:.2f}"
    return (text[:-1] if text.endswith("0") else text).replace(".", ",")


def _cell(c: StageCell) -> list[str]:
    if not c.is_closed:
        return ["—", "—"]
    text = grade_text(c.grade) if c.grade is not None else c.concept or ("Parecer" if c.report else "—")
    return [text, number(c.absent_hours)]


def _page(card: ReportCard, until: StageInfo | None, unit: str) -> pdf.CardPage:
    stages = [s for s in card.stages if until is None or s.sequence <= until.sequence]
    result = card.result if until is None else None
    rows, reports = [], []
    for line in card.subjects:
        cells = line.stages[: len(stages)]
        row = [line.name, *(x for c in cells for x in _cell(c))]
        if result:
            f = line.final
            row += (
                [grade_text(f.year_average), grade_text(line.exam_score), f.concept or grade_text(f.final_average),
                 number(f.absent_hours), Outcome(f.status).label]
                if f else ["—"] * 5
            )  # fmt: skip
        rows.append(row)
        reports += [(f"{line.name} · {s.name}", c.report) for s, c in zip(stages, cells, strict=True) if c.report]
    if result:
        summary = [
            ("Resultado final", Outcome(result.status).label),
            ("Frequência no ano", f"{number(result.attendance_pct)}%" if result.attendance_pct is not None else "—"),
        ]
    else:
        summary = [("Resultado final", "ainda não publicado")] if until is None else []
        summary.append(("Observação", "“—” indica etapa ainda não fechada. Faltas em horas-aula."))
    return pdf.CardPage(
        head=[
            ("Aluno", card.student_name), ("RA", card.registration_number), ("Unidade", unit),
            ("Turma", f"{card.class_group_name} ({card.level_name})"), ("Período", card.period_name),
        ],
        stages=[s.name for s in stages], rows=rows,
        final_columns=["Média do ano", "Rec. final", "Nota final", "Faltas", "Situação"] if result else [],
        summary=summary, reports=reports,
    )  # fmt: skip


def render(items: list[ReportCard], stage_id: uuid.UUID | None = None) -> bytes:
    """PDF com um boletim por página. Com ``stage_id``, até essa etapa e sem o resultado final."""
    pages = []
    units = unit_names({c.enrollment.unit_id for c in items})
    for card in items:
        until = next((s for s in card.stages if s.id == stage_id), None)
        if stage_id and until is None:
            raise NotFoundError("Etapa não encontrada neste período letivo.", code="stage_not_found")
        if card.has_content:
            pages.append(_page(card, until, units.get(card.enrollment.unit_id, "")))
    if not pages:
        raise ConflictError("Ainda não há etapa fechada para o boletim.", code="report_card_empty")
    legal_name, _ = tenant_legal(tenant_id())
    return pdf.report_cards(legal_name, pages, f"Emitido em {timezone.localdate():%d/%m/%Y}")
