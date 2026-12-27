"""Notas, fechamento e reabertura da etapa (HU-ACA-003; RF-ACA-002, 004, 005, 006; RN-ACA-005/006/007; ADR-0037).

Nota de diário fechado não muda: a Direção reabre com justificativa, o diário é corrigido e fechado de novo.
No novo fechamento, o que mudou é auditado e avisado à família (RN-ACA-007).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, ClassVar

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.academic import calc, diary, results, schemes
from apps.academic.diary import Author, _invalid
from apps.academic.models import (
    Assessment,
    Attendance,
    DiaryClosure,
    GradingScheme,
    Lesson,
    Score,
    StageResult,
)
from apps.audit.interfaces import AuditAction, record
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import SectionInfo, lock_class_group, sections_in
from apps.enrollment.interfaces import SectionMember, class_enrollments, section_members
from apps.institution.interfaces import StageInfo, period_info, period_stages, stages_by_period

ZERO = Decimal("0")
REPORT_MAX = 5000
ASSESSMENT_MAX = 20
Kind = GradingScheme.Kind
Status = DiaryClosure.Status
RECOVERY = Assessment.Kind.RECOVERY


@dataclass(frozen=True, kw_only=True)
class StageGradesChanged(DomainEvent):
    """O resultado de uma etapa já fechada mudou depois da reabertura (RN-ACA-007)."""

    event_type: ClassVar[str] = "StageGradesChanged"
    aggregate_type: ClassVar[str] = "enrollment.SectionEnrollment"
    student_id: uuid.UUID
    unit_id: uuid.UUID
    subject_name: str
    stage_name: str


@dataclass(frozen=True, kw_only=True)
class ReportCardAvailable(DomainEvent):
    """Todas as disciplinas da turma fecharam a etapa: o boletim está completo (HU-ACA-005)."""

    event_type: ClassVar[str] = "ReportCardAvailable"
    aggregate_type: ClassVar[str] = "enrollment.Enrollment"
    student_id: uuid.UUID
    unit_id: uuid.UUID
    stage_name: str


@dataclass(frozen=True, slots=True)
class AssessmentInput:
    name: str
    weight: Decimal = Decimal("1")
    max_score: Decimal | None = None
    date: date | None = None
    kind: str = "regular"


@dataclass(frozen=True, slots=True)
class ScoreEntry:
    """``value`` vazio e sem dispensa apaga a nota."""

    assessment_id: uuid.UUID
    section_enrollment_id: uuid.UUID
    value: Decimal | None = None
    is_exempt: bool = False


@dataclass(frozen=True, slots=True)
class RecordEntry:
    """Conceito ou parecer do aluno na etapa."""

    section_enrollment_id: uuid.UUID
    concept: str = ""
    report: str = ""


@dataclass(slots=True)
class Row:
    member: SectionMember
    #: O aluno está na turma na data de referência: precisa de resultado para fechar.
    is_required: bool
    scores: dict[uuid.UUID, Score] = field(default_factory=dict)
    average: Decimal | None = None
    recovery_score: Decimal | None = None
    final_average: Decimal | None = None
    concept: str = ""
    report: str = ""
    missing: int = 0
    is_below: bool = False


@dataclass(slots=True)
class Sheet:
    section: SectionInfo
    stage: StageInfo
    status: str
    scheme: GradingScheme | None
    assessments: list[Assessment]
    rows: list[Row]
    missing: int
    #: O que impede o fechamento, em texto pronto para a tela.
    pending: list[str]


def get_stage(section: SectionInfo, stage_id: uuid.UUID) -> StageInfo:
    stage = next((s for s in period_stages(section.academic_period_id) if s.id == stage_id), None)
    if stage is None:
        raise NotFoundError("Etapa não encontrada neste período letivo.", code="stage_not_found")
    if stage.is_final_assessment:
        raise _invalid("stage_id", "A recuperação final é lançada na apuração do resultado.", code="final_stage")
    return stage


def _stage_members(members: Iterable[SectionMember], stage: StageInfo) -> list[tuple[SectionMember, bool]]:
    """Quem passou pela turma na etapa, e se ainda está nela na data de referência."""
    ref = diary.stage_reference(stage)
    return [
        (m, m.is_member_on(ref))
        for m in members
        if m.start_date <= stage.end_date and (m.end_date is None or m.end_date > stage.start_date)
    ]


def _fill(row: Row, assessments: list[Assessment], scheme: GradingScheme, rules: calc.Rules) -> None:
    if scheme.kind == Kind.NUMERIC:
        items = []
        for a in assessments:
            score = row.scores.get(a.id)
            if a.kind == RECOVERY:
                row.recovery_score = score.value if score else None
            elif score is None:
                row.missing += 1
            elif score.value is not None:
                items.append(calc.Item(score.value, a.max_score, a.weight))
        row.average = calc.stage_average(rules, items)
        row.final_average = calc.with_recovery(rules, row.average, row.recovery_score)
        row.is_below = row.final_average is not None and row.final_average < scheme.passing_grade
    elif scheme.kind == Kind.CONCEPT:
        row.missing = 0 if row.concept else 1
        row.is_below = any(c.code == row.concept and not c.is_passing for c in scheme.concepts.all())
    else:
        row.missing = 0 if row.report else 1


def sheets(sections: list[SectionInfo], stages: dict[uuid.UUID, StageInfo]) -> list[Sheet]:
    """Grades de várias turmas-disciplina, cada uma na etapa indicada em ``stages`` (turma → etapa)."""
    sections = [s for s in sections if s.id in stages]
    ids, stage_ids = [s.id for s in sections], {st.id for st in stages.values()}
    closures = {
        (c.section_id, c.grading_period_id): c
        for c in DiaryClosure.objects.filter(section_id__in=ids, grading_period_id__in=stage_ids)
        .select_related("scheme")
    }  # fmt: skip
    current = schemes.schemes_for(sections)
    members: dict[uuid.UUID, list[SectionMember]] = defaultdict(list)
    for m in section_members(ids):
        members[m.section_id].append(m)
    assessments: dict[tuple[uuid.UUID, uuid.UUID], list[Assessment]] = defaultdict(list)
    for a in Assessment.objects.filter(section_id__in=ids, grading_period_id__in=stage_ids).order_by(
        "kind", "date", "created_at"
    ):
        assessments[a.section_id, a.grading_period_id].append(a)
    scores: dict[uuid.UUID, dict[uuid.UUID, Score]] = defaultdict(dict)
    wanted = [a.id for group in assessments.values() for a in group]
    for sc in Score.objects.filter(assessment_id__in=wanted):
        scores[sc.section_enrollment_id][sc.assessment_id] = sc
    everyone = [m.id for group in members.values() for m in group]
    saved_results = {
        (r.section_enrollment_id, r.grading_period_id): r
        for r in StageResult.objects.filter(section_enrollment_id__in=everyone, grading_period_id__in=stage_ids)
    }
    lessons: dict[uuid.UUID, list[tuple[date, bool]]] = defaultdict(list)
    for section_id, on, taken in Lesson.objects.filter(section_id__in=ids).values_list(
        "section_id", "date", "attendance_taken_at"
    ):
        lessons[section_id].append((on, taken is not None))
    rules = {s.id: schemes.rules_of(s) for s in {*current.values(), *(c.scheme for c in closures.values() if c.scheme)}}
    today = timezone.localdate()
    out = []
    for section in sections:
        stage = stages[section.id]
        closure = closures.get((section.id, stage.id))
        is_closed = closure is not None and closure.status == Status.CLOSED
        scheme = closure.scheme if closure and is_closed else current.get(section.id)
        group = sorted(assessments[section.id, stage.id], key=lambda a: a.kind == RECOVERY)
        rows = []
        for member, is_required in _stage_members(members[section.id], stage):
            row = Row(member, is_required, scores=scores.get(member.id, {}))
            if saved := saved_results.get((member.id, stage.id)):
                row.concept, row.report = saved.concept, saved.report
            if scheme:
                _fill(row, group, scheme, rules[scheme.id])
            rows.append(row)
        in_stage = [x for x in lessons[section.id] if stage.start_date <= x[0] <= stage.end_date]
        missing = sum(r.missing for r in rows if r.is_required)
        out.append(
            Sheet(
                section, stage, closure.status if closure else Status.OPEN, scheme, group, rows, missing,
                [] if is_closed else _pending(section, scheme, group, rows, in_stage, today),
            )
        )  # fmt: skip
    return out


def sheet(section: SectionInfo, stage: StageInfo) -> Sheet:
    return sheets([section], {section.id: stage})[0]


def _pending(
    section: SectionInfo,
    scheme: GradingScheme | None,
    assessments: list[Assessment],
    rows: list[Row],
    lessons: list[tuple[date, bool]],
    today: date,
) -> list[str]:
    out = []
    if untaken := sum(on <= today and not taken for on, taken in lessons):
        out.append(f"{untaken} aula(s) sem chamada.")
    if planned := sum(on > today for on, _ in lessons):
        out.append(f"{planned} aula(s) planejada(s) para depois de hoje. Dê a aula ou exclua o plano.")
    if section.assessment_type == "none":
        return out
    if scheme is None:
        return [*out, "Nenhum sistema de avaliação vale para esta série. A Direção precisa configurar."]
    if scheme.kind == Kind.NUMERIC:
        regular = [a for a in assessments if a.kind != RECOVERY]
        if not regular:
            return [*out, "Nenhuma avaliação cadastrada na etapa."]
        total = sum((a.max_score for a in regular), ZERO)
        if scheme.stage_formula == "sum" and total != scheme.max_value:
            out.append(f"As avaliações somam {total.normalize():f} pontos; precisam somar {scheme.max_value:g}.")
    word = {Kind.NUMERIC: "nota(s)", Kind.CONCEPT: "conceito(s)", Kind.DESCRIPTIVE: "parecer(es)"}[Kind(scheme.kind)]
    if missing := sum(r.missing for r in rows if r.is_required):
        out.append(f"{missing} {word} por lançar.")
    if scheme.kind == Kind.NUMERIC and (n := sum(r.is_required and not r.missing and r.average is None for r in rows)):
        out.append(f"{n} aluno(s) dispensado(s) de todas as avaliações.")
    return out


# --------------------------------------------------------------------------- lançamento


def _audit(action: str, model: Any, entity_id: uuid.UUID, unit_id: uuid.UUID, changes: Any, reason: str) -> None:
    record(
        action, entity_type=model._meta.label, entity_id=entity_id, unit_id=unit_id, changes=changes, reason=reason
    )  # fmt: skip


def _numeric_scheme(section: SectionInfo) -> GradingScheme:
    scheme = schemes.schemes_for([section]).get(section.id)
    if scheme is None or scheme.kind != Kind.NUMERIC:
        raise ConflictError("Esta disciplina não usa notas por avaliação.", code="grading_scheme_not_numeric")
    return scheme


def get_assessment(assessment_id: uuid.UUID) -> Assessment:
    found: Assessment | None = Assessment.objects.filter(id=assessment_id).first()
    if found is None:
        raise NotFoundError("Avaliação não encontrada.", code="assessment_not_found")
    return found


@transaction.atomic
def save_assessment(
    section: SectionInfo, stage: StageInfo, data: AssessmentInput, author: Author, item: Assessment | None = None
) -> Assessment:
    reason = diary.authorize_stage(section, stage, author)
    scheme = _numeric_scheme(section)
    is_recovery = (item.kind if item else data.kind) == RECOVERY
    if is_recovery and scheme.recovery_policy == GradingScheme.Recovery.NONE:
        raise ConflictError("O sistema de avaliação não prevê recuperação na etapa.", code="recovery_not_allowed")
    name = "Recuperação" if is_recovery else data.name.strip()
    if not name:
        raise _invalid("name", "Informe o nome.")
    max_score = data.max_score if data.max_score is not None and not is_recovery else scheme.max_value
    if max_score <= 0 or data.weight <= 0:
        raise _invalid("max_score" if max_score <= 0 else "weight", "Informe um valor maior que zero.")
    if data.date and not stage.start_date <= data.date <= stage.end_date:
        raise _invalid("date", f"A data precisa ficar na etapa {stage.name}.")
    others = Assessment.objects.filter(section_id=section.id, grading_period_id=stage.id)
    if item:
        others = others.exclude(id=item.id)
    if others.filter(name__iexact=name).exists():
        raise ConflictError("Já existe uma avaliação com este nome na etapa.", code="assessment_duplicate")
    if item is None and others.count() >= ASSESSMENT_MAX:
        raise ConflictError(f"Use até {ASSESSMENT_MAX} avaliações por etapa.", code="assessment_limit")
    if item and item.scores.filter(value__gt=max_score).exists():
        raise _invalid("max_score", "Há notas lançadas acima deste valor.")
    new = {"name": name, "weight": data.weight, "max_score": max_score, "date": data.date}
    action = AuditAction.UPDATE if item else AuditAction.CREATE
    if item is None:
        item = Assessment(
            section_id=section.id, grading_period_id=stage.id, unit_id=section.unit_id,
            kind=RECOVERY if is_recovery else Assessment.Kind.REGULAR,
        )  # fmt: skip
        changes = {f: [None, str(v)] for f, v in new.items()}
    else:
        changes = {f: [str(getattr(item, f)), str(v)] for f, v in new.items() if getattr(item, f) != v}
    for f, v in new.items():
        setattr(item, f, v)
    item.save()
    if changes:
        _audit(action, Assessment, item.id, section.unit_id, changes, reason)
    return item


@transaction.atomic
def delete_assessment(section: SectionInfo, stage: StageInfo, item: Assessment, author: Author) -> None:
    reason = diary.authorize_stage(section, stage, author)
    changes = {"name": [item.name, None], "scores": [item.scores.count(), None]}
    _audit(AuditAction.DELETE, Assessment, item.id, section.unit_id, changes, reason)
    item.delete()


def _shown(score: Score | None) -> str | None:
    if score is None:
        return None
    return "dispensado" if score.is_exempt else str(score.value)


@transaction.atomic
def save_grades(
    section: SectionInfo, stage: StageInfo, scores: list[ScoreEntry], records: list[RecordEntry], author: Author
) -> None:
    """Grava só as células enviadas; as demais ficam como estão."""
    reason = diary.authorize_stage(section, stage, author)
    members = {m.id for m, _ in _stage_members(section_members([section.id]), stage)}
    sent = {x.section_enrollment_id for x in scores} | {r.section_enrollment_id for r in records}
    if sent - members:
        raise _invalid("scores", "A lista de alunos mudou. Recarregue a página.", code="roster_changed")
    if scores:
        _save_scores(section, stage, scores, reason)
    if records:
        _save_records(section, stage, records, reason)


def _save_scores(section: SectionInfo, stage: StageInfo, entries: list[ScoreEntry], reason: str) -> None:
    _numeric_scheme(section)
    found = {a.id: a for a in Assessment.objects.filter(section_id=section.id, grading_period_id=stage.id)}
    if {e.assessment_id for e in entries} - found.keys():
        raise _invalid("scores", "Uma avaliação foi excluída. Recarregue a página.", code="assessments_changed")
    current = {(x.assessment_id, x.section_enrollment_id): x for x in Score.objects.filter(assessment_id__in=found)}
    changes: dict[uuid.UUID, dict[str, Any]] = defaultdict(dict)
    for e in entries:
        item, old = found[e.assessment_id], current.get((e.assessment_id, e.section_enrollment_id))
        value = None if e.is_exempt else e.value
        if value is not None and not ZERO <= value <= item.max_score:
            raise _invalid("scores", f"{item.name}: a nota precisa ficar entre 0 e {item.max_score:g}.")
        before = _shown(old)
        if value is None and not e.is_exempt:
            if old:
                old.delete()
            after = None
        else:
            row = old or Score(assessment=item, section_enrollment_id=e.section_enrollment_id)
            row.value, row.is_exempt = value, e.is_exempt
            after = _shown(row)
            if old is None or before != after:
                row.save()
                current[e.assessment_id, e.section_enrollment_id] = row
        if before != after:
            changes[item.id][str(e.section_enrollment_id)] = [before, after]
    for item_id, diff in changes.items():
        _audit(AuditAction.UPDATE, Assessment, item_id, section.unit_id, {"scores": diff}, reason)


def _save_records(section: SectionInfo, stage: StageInfo, entries: list[RecordEntry], reason: str) -> None:
    scheme = schemes.schemes_for([section]).get(section.id)
    if scheme is None or scheme.kind == Kind.NUMERIC:
        raise ConflictError("Esta disciplina não usa conceito nem parecer.", code="grading_scheme_numeric")
    codes = {c.code for c in scheme.concepts.all()}
    for e in entries:
        concept, report = e.concept.strip(), e.report.strip()
        if scheme.kind == Kind.CONCEPT and concept and concept not in codes:
            raise _invalid("records", "Escolha um conceito da escala.")
        if len(report) > REPORT_MAX:
            raise _invalid("records", f"Use até {REPORT_MAX} caracteres no parecer.")
        row, _ = StageResult.objects.get_or_create(
            section_enrollment_id=e.section_enrollment_id, grading_period_id=stage.id
        )
        changes: dict[str, Any] = {}
        if scheme.kind == Kind.CONCEPT and row.concept != concept:
            changes["concept"] = [row.concept, concept]
            row.concept = concept
        if row.report != report:
            # O texto pode citar saúde: a auditoria registra só que mudou.
            changes["report"] = ["preenchido" if row.report else "", "alterado" if report else ""]
            row.report = report
        if changes:
            row.save()
            _audit(AuditAction.UPDATE, StageResult, row.id, section.unit_id, changes, reason)


# --------------------------------------------------------------------------- fechamento


def hours_of(members: list[uuid.UUID], stage: StageInfo) -> dict[uuid.UUID, tuple[Decimal, Decimal]]:
    """Horas-aula dadas e de falta de cada aluno na etapa."""
    rows = (
        Attendance.objects.filter(
            section_enrollment_id__in=members, lesson__date__gte=stage.start_date, lesson__date__lte=stage.end_date
        )
        .values("section_enrollment_id")
        .annotate(given=Sum("lesson__class_hours"), absent=Sum("absent_hours"))
    )
    return {r["section_enrollment_id"]: (r["given"], r["absent"]) for r in rows}


@transaction.atomic
def close_stage(section: SectionInfo, stage: StageInfo, author: Author) -> DiaryClosure:
    """Congela os resultados da etapa e bloqueia aulas, chamada e notas (RF-ACA-002)."""
    reason = diary.authorize_stage(section, stage, author)
    closure = diary.lock_closure(section, stage)
    data = sheet(section, stage)
    if data.pending:
        raise ConflictError(
            "Resolva as pendências antes de fechar.", code="closing_pending", errors={"pending": data.pending}
        )
    was_closed_before = closure.closed_at is not None
    now = timezone.now()
    ids = [r.member.id for r in data.rows]
    hours = hours_of(ids, stage)
    saved = {
        r.section_enrollment_id: r
        for r in StageResult.objects.filter(section_enrollment_id__in=ids, grading_period_id=stage.id)
    }
    changed: dict[str, Any] = {}
    for row in data.rows:
        result = saved.get(row.member.id) or StageResult(
            section_enrollment_id=row.member.id, grading_period_id=stage.id
        )
        before = (result.final_average, result.closed_concept, result.closed_report)
        after = (row.final_average, row.concept, row.report)
        given, absent = hours.get(row.member.id, (ZERO, ZERO))
        result.average, result.recovery_score, result.final_average = row.average, row.recovery_score, row.final_average
        result.concept, result.report = row.concept, row.report
        result.closed_concept, result.closed_report = row.concept, row.report
        result.given_hours, result.absent_hours, result.closed_at = given, absent, now
        result.save()
        if was_closed_before and before != after:
            shown = [f"{grade:.2f}" if grade is not None else concept for grade, concept, _ in (before, after)]
            changed[str(row.member.id)] = shown if shown[0] != shown[1] else ["parecer", "parecer alterado"]
            publish(
                StageGradesChanged(
                    aggregate_id=row.member.id, student_id=row.member.student_id, unit_id=section.unit_id,
                    subject_name=section.subject_name, stage_name=stage.name,
                )
            )  # fmt: skip
    old = closure.status
    closure.status, closure.closed_at, closure.scheme = Status.CLOSED, now, data.scheme
    closure.save()
    reason = reason or (closure.reopen_reason if was_closed_before else "")
    changes = {"status": [old, Status.CLOSED.value], **changed}
    _audit(AuditAction.UPDATE, DiaryClosure, closure.id, section.unit_id, changes, reason)
    if not was_closed_before:
        _announce_report_card(section, stage)
    return closure


def _announce_report_card(section: SectionInfo, stage: StageInfo) -> None:
    """Avisa uma única vez, quando a última disciplina da turma fecha a etapa."""
    if section.class_group_id is None:
        return
    # Dois professores fechando ao mesmo tempo: o segundo espera e enxerga o fechamento do primeiro.
    lock_class_group(section.class_group_id)
    ids = {s.id for s in sections_in(None, class_group_id=section.class_group_id)}
    closed = DiaryClosure.objects.filter(section_id__in=ids, grading_period_id=stage.id, closed_at__isnull=False)
    if closed.count() < len(ids):
        return
    for e in class_enrollments([section.class_group_id]):
        publish(
            ReportCardAvailable(
                aggregate_id=e.id, student_id=e.student_id, unit_id=section.unit_id, stage_name=stage.name
            )
        )


@transaction.atomic
def reopen_stage(section: SectionInfo, stage: StageInfo, author: Author) -> DiaryClosure:
    """Só quem corrige diários (Direção), com justificativa (RF-ACA-002, RN-ACA-007)."""
    if not author.can_override:
        raise PermissionDeniedError("Só a Direção pode reabrir o diário.", code="reopen_not_allowed")
    reason = author.reason.strip()
    if not reason or len(reason) > diary.REASON_MAX:
        raise _invalid("reason", "Informe a justificativa da reabertura.", code="reason_required")
    period = period_info(section.academic_period_id)
    if period is None or period.status == diary.CLOSED or stage.is_closed:
        raise ConflictError("A etapa ou o período letivo está encerrado.", code="stage_closed")
    results.ensure_not_published(section)
    closure = diary.lock_closure(section, stage)
    if closure.status != Status.CLOSED:
        raise ConflictError("O diário não está fechado.", code="diary_not_closed")
    closure.status, closure.reopened_at, closure.reopen_reason = Status.REOPENED, timezone.now(), reason
    closure.save()
    changes = {"status": [Status.CLOSED.value, Status.REOPENED.value]}
    _audit(AuditAction.UPDATE, DiaryClosure, closure.id, section.unit_id, changes, reason)
    return closure


def closed_sections(stages: dict[uuid.UUID, StageInfo]) -> set[uuid.UUID]:
    """Turmas-disciplina com o diário fechado na etapa indicada para cada uma."""
    rows = DiaryClosure.objects.filter(
        section_id__in=list(stages), grading_period_id__in={x.id for x in stages.values()}, status=Status.CLOSED
    ).values_list("section_id", "grading_period_id")
    return {section_id for section_id, stage_id in rows if stages[section_id].id == stage_id}


def closed_pairs(stage_ids: Iterable[uuid.UUID]) -> set[tuple[uuid.UUID, uuid.UUID]]:
    """Pares (turma-disciplina, etapa) com o diário fechado. Filtra pelas etapas: são poucas, e as turmas, milhares."""
    rows = DiaryClosure.objects.filter(grading_period_id__in=list(stage_ids), status=Status.CLOSED)
    return set(rows.values_list("section_id", "grading_period_id"))


def default_stages(
    sections: list[SectionInfo], closed: set[tuple[uuid.UUID, uuid.UUID]] | None = None
) -> dict[uuid.UUID, StageInfo]:
    """Etapa a acompanhar em cada turma: a primeira já iniciada e não fechada; senão, a última iniciada.

    ``closed`` evita repetir a consulta quando quem chama já leu ``closed_pairs``.
    """
    today = timezone.localdate()
    by_period = {
        p: [s for s in found if s.start_date <= today and not s.is_final_assessment]
        for p, found in stages_by_period({x.academic_period_id for x in sections}).items()
    }
    if closed is None:
        closed = closed_pairs(s.id for stages in by_period.values() for s in stages)
    out = {}
    for x in sections:
        started = by_period[x.academic_period_id]
        if started:
            out[x.id] = next((s for s in started if (x.id, s.id) not in closed and not s.is_closed), started[-1])
    return out
