"""Apuração e publicação do resultado final (HU-ACA-004; RF-ACA-006, 007; RN-ACA-001, 002, 004; ADR-0038).

Ordem da apuração (RN-ACA-004): frequência → nota → recuperação final → conselho de classe. A apuração pode ser
refeita até a publicação; publicado, o resultado só muda se a Direção reabrir, com justificativa.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, ClassVar

from django.db import transaction
from django.utils import timezone

from apps.academic import calc, diary, frequency, schemes
from apps.academic.diary import Author, _invalid
from apps.academic.models import (
    ClassResult,
    CouncilDecision,
    DiaryClosure,
    EnrollmentResult,
    FinalResult,
    GradingScheme,
    Outcome,
    StageResult,
)
from apps.audit.interfaces import AuditAction, record
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import ClassGroupInfo, SectionInfo, class_group_info, section_infos, sections_in
from apps.enrollment.interfaces import EnrollmentInfo, SectionMember, class_enrollments, enrollment_members
from apps.institution.interfaces import StageInfo, period_info, period_stages, resolve_parameter, stages_by_period

Kind = GradingScheme.Kind
Status = ClassResult.Status
FAILED = {Outcome.FAILED_GRADE, Outcome.FAILED_ATTENDANCE}
#: Situações que impedem a publicação.
UNDEFINED = {Outcome.IN_RECOVERY, Outcome.MISSING}
NO_RECOVERY = GradingScheme.Recovery.NONE
EARLY_CHILDHOOD = "early_childhood"


@dataclass(frozen=True, kw_only=True)
class FinalResultPublished(DomainEvent):
    """O resultado final do aluno foi publicado ou mudou depois de uma reabertura."""

    event_type: ClassVar[str] = "FinalResultPublished"
    aggregate_type: ClassVar[str] = "enrollment.Enrollment"
    student_id: uuid.UUID
    unit_id: uuid.UUID
    is_correction: bool


@dataclass(frozen=True, slots=True)
class ExamEntry:
    final_result_id: uuid.UUID
    value: Decimal | None


# --------------------------------------------------------------------------- consulta


def get_group(class_group_id: uuid.UUID) -> ClassGroupInfo:
    group = class_group_info(class_group_id)
    if group is None:
        raise NotFoundError("Turma não encontrada.", code="class_group_not_found")
    return group


def regular_stages(period_id: uuid.UUID) -> list[StageInfo]:
    return [s for s in period_stages(period_id) if not s.is_final_assessment]


def final_stage(period_id: uuid.UUID) -> StageInfo | None:
    return next((s for s in period_stages(period_id) if s.is_final_assessment), None)


def pending(group: ClassGroupInfo) -> list[str]:
    """O que impede a apuração, em texto pronto para a tela."""
    return pending_by_group([group], sections_in(None, class_group_id=group.id))[group.id]


def pending_by_group(groups: list[ClassGroupInfo], sections: list[SectionInfo]) -> dict[uuid.UUID, list[str]]:
    """O mesmo que ``pending`` para várias turmas, com o número de consultas independente de quantas são."""
    return pending_by_period({g.id: g.academic_period_id for g in groups}, sections)


def pending_by_period(
    groups: dict[uuid.UUID, uuid.UUID],
    sections: list[SectionInfo],
    closed: set[tuple[uuid.UUID, uuid.UUID]] | None = None,
) -> dict[uuid.UUID, list[str]]:
    """Igual, a partir só do período de cada turma. ``closed`` evita repetir a consulta dos diários fechados."""
    by_group: dict[uuid.UUID | None, list[SectionInfo]] = defaultdict(list)
    for s in sections:
        by_group[s.class_group_id].append(s)
    if closed is None:
        closed = set(
            DiaryClosure.objects.filter(
                section_id__in=[s.id for s in sections], status=DiaryClosure.Status.CLOSED
            ).values_list("section_id", "grading_period_id")
        )
    stages = stages_by_period(set(groups.values()))
    current = schemes.schemes_for(sections)
    return {g: _pending(by_group[g], stages[period], closed, current) for g, period in groups.items()}


def _pending(
    sections: list[SectionInfo],
    all_stages: list[StageInfo],
    closed: set[tuple[uuid.UUID, uuid.UUID]],
    current: dict[uuid.UUID, GradingScheme],
) -> list[str]:
    stages = [st for st in all_stages if not st.is_final_assessment]
    if not stages:
        return ["O período letivo ainda não tem etapas."]
    if not sections:
        return ["A turma não tem disciplinas."]
    out = []
    for s in sections:
        if names := [st.name for st in stages if (s.id, st.id) not in closed]:
            out.append(f"{s.subject_name}: falta fechar {', '.join(names)}.")
    if not any(st.is_final_assessment for st in all_stages):
        used = [current[s.id] for s in sections if s.id in current]
        needs = {x.name for x in used if x.final_recovery_policy != NO_RECOVERY}
        if needs:
            out.append(
                f"O sistema “{min(needs)}” prevê recuperação final, mas o período letivo não tem essa etapa. "
                "Cadastre-a no calendário."
            )
    return out


def can_deliberate(base_status: str, unit_id: uuid.UUID) -> bool:
    """O conselho pode mudar esta situação? (RN-ACA-004)"""
    if base_status == Outcome.FAILED_ATTENDANCE:
        return bool(resolve_parameter("academic.council_overrides_attendance", unit_id))
    return base_status in (Outcome.FAILED_GRADE, Outcome.MISSING)


def is_below_year(item: FinalResult) -> bool:
    """A média do ano ficou abaixo da mínima? Só então a recuperação final conta."""
    scheme = item.scheme
    return scheme is not None and item.year_average is not None and item.year_average < scheme.final_passing_grade


# --------------------------------------------------------------------------- travas


def _ensure_period_open(period_id: uuid.UUID) -> None:
    period = period_info(period_id)
    if period is None or period.status == diary.CLOSED:
        raise ConflictError("O período letivo está encerrado.", code="period_closed")


def _published_error() -> ConflictError:
    return ConflictError(
        "O resultado final da turma já foi publicado. A Direção precisa reabrir o resultado antes.",
        code="result_published",
    )


def lock_result(group: ClassGroupInfo, *, writing: bool = True) -> ClassResult:
    """Linha da apuração, travada até o fim da transação."""
    _ensure_period_open(group.academic_period_id)
    ClassResult.objects.get_or_create(
        class_group_id=group.id,
        defaults={"unit_id": group.unit_id, "academic_period_id": group.academic_period_id},
    )
    item: ClassResult = ClassResult.objects.select_for_update().get(class_group_id=group.id)
    if writing and item.status == Status.PUBLISHED:
        raise _published_error()
    return item


def ensure_not_published(section: SectionInfo) -> None:
    """Diário de turma com resultado publicado não reabre."""
    if section.class_group_id is None:
        return
    found = ClassResult.objects.select_for_update().filter(class_group_id=section.class_group_id).first()
    if found and found.status == Status.PUBLISHED:
        raise _published_error()


def _audit(item: ClassResult, changes: dict[str, Any], reason: str = "") -> None:
    record(
        AuditAction.UPDATE, entity_type=ClassResult._meta.label, entity_id=item.id, unit_id=item.unit_id,
        changes=changes, reason=reason,
    )  # fmt: skip


# --------------------------------------------------------------------------- apuração


@dataclass(slots=True)
class _Data:
    """Tudo o que a apuração da turma consulta, de uma vez."""

    stages: list[StageInfo]
    members: dict[uuid.UUID, list[SectionMember]]
    sections: dict[uuid.UUID, SectionInfo]
    results: dict[tuple[uuid.UUID, uuid.UUID], StageResult]
    tallies: dict[uuid.UUID, frequency.Tally]
    schemes: dict[uuid.UUID, GradingScheme]


def _load(group: ClassGroupInfo, enrollments: list[EnrollmentInfo]) -> _Data:
    members: dict[uuid.UUID, list[SectionMember]] = defaultdict(list)
    for m in sorted(enrollment_members([e.id for e in enrollments]), key=lambda x: x.start_date):
        members[m.enrollment_id].append(m)
    everyone = [m for rows in members.values() for m in rows]
    sections = section_infos({m.section_id for m in everyone})
    stages = regular_stages(group.academic_period_id)
    found = StageResult.objects.filter(
        section_enrollment_id__in=[m.id for m in everyone],
        grading_period_id__in=[s.id for s in stages], closed_at__isnull=False,
    )  # fmt: skip
    return _Data(
        stages, members, sections, {(r.section_enrollment_id, r.grading_period_id): r for r in found},
        frequency.tallies(everyone), schemes.schemes_for(list(sections.values())),
    )  # fmt: skip


def _evaluate(item: FinalResult, rows: dict[int, StageResult], total: int) -> str:
    """Preenche médias e devolve a situação na disciplina. ``rows``: ordem da etapa → resultado."""
    scheme = item.scheme
    item.stages_count = len(rows)
    item.year_average = item.final_average = None
    item.concept = ""
    if scheme is None or scheme.kind == Kind.DESCRIPTIVE:
        return Outcome.COMPLETED
    if scheme.kind == Kind.CONCEPT:
        item.concept = rows[max(rows)].closed_concept if rows else ""
        passing = {c.code: c.is_passing for c in scheme.concepts.all()}
        if item.concept not in passing:
            return Outcome.MISSING
        return Outcome.APPROVED if passing[item.concept] else Outcome.FAILED_GRADE
    grades = {seq: r.final_average for seq, r in rows.items() if r.final_average is not None}
    item.year_average = calc.full_year_average(schemes.rules_of(scheme), grades, total)
    return _grade_status(item, scheme)


def _grade_status(item: FinalResult, scheme: GradingScheme) -> str:
    """Situação por nota, com a recuperação final. A média do ano já está calculada."""
    year = item.final_average = item.year_average
    policy = scheme.final_recovery_policy
    if year is None:
        return Outcome.MISSING
    if year >= scheme.final_passing_grade:
        return Outcome.APPROVED
    if policy != NO_RECOVERY and item.exam_score is None:
        return Outcome.IN_RECOVERY
    final = calc.final_average(schemes.rules_of(scheme), year, item.exam_score, policy)
    item.final_average = final
    ok = policy != NO_RECOVERY and final >= scheme.final_recovery_passing_grade
    return Outcome.APPROVED if ok else Outcome.FAILED_GRADE


def base_status(result: EnrollmentResult, subjects: Iterable[FinalResult], stage: str) -> str:
    """Situação antes do conselho. ``stage``: etapa da educação básica."""
    if stage == EARLY_CHILDHOOD:
        # Sem objetivo de promoção (RN-ACA-002).
        return Outcome.COMPLETED
    if result.attendance_pct is not None and result.attendance_pct < result.min_attendance_pct:
        return Outcome.FAILED_ATTENDANCE
    found = {x.status for x in subjects}
    for status in (Outcome.MISSING, Outcome.IN_RECOVERY, Outcome.FAILED_GRADE):
        if status in found:
            return status
    return Outcome.APPROVED


def _effective(base: str, decision: CouncilDecision | None) -> str:
    if decision is None or decision.previous_status != base:
        return base
    if decision.choice == CouncilDecision.Choice.APPROVE:
        return Outcome.APPROVED_BY_COUNCIL
    return Outcome.FAILED_GRADE if base == Outcome.MISSING else base


def settle(result: EnrollmentResult, subjects: list[FinalResult], stage: str, decision: CouncilDecision | None) -> None:
    result.base_status = base_status(result, subjects, stage)
    result.status = _effective(result.base_status, decision)
    if result.base_status == Outcome.FAILED_ATTENDANCE:
        # Reprovado por frequência não faz recuperação final.
        for x in subjects:
            if x.status == Outcome.IN_RECOVERY:
                x.status = Outcome.FAILED_GRADE


def decisions_of(item: ClassResult) -> dict[uuid.UUID, CouncilDecision]:
    return {d.enrollment_id: d for d in CouncilDecision.objects.filter(council__class_result=item)}


def _subject_rows(data: _Data, enrollment_id: uuid.UUID, old: dict[str, FinalResult]) -> list[FinalResult]:
    """Uma linha por disciplina que o aluno cursa hoje, com o que ele fez em outras turmas."""
    by_subject: dict[str, list[SectionMember]] = defaultdict(list)
    for m in data.members[enrollment_id]:
        if m.section_id in data.sections:
            by_subject[data.sections[m.section_id].subject_name].append(m)
    out = []
    for name, members in by_subject.items():
        current = next((m for m in reversed(members) if m.end_date is None), None)
        if current is None:
            continue
        section = data.sections[current.section_id]
        rows: dict[int, StageResult] = {}
        tally = frequency.Tally()
        for m in members:
            tally.add(data.tallies.get(m.id, frequency.Tally()))
            for st in data.stages:
                found = data.results.get((m.id, st.id))
                # Quem trocou de turma na etapa: vale o resultado da turma nova, se houver.
                if found and (st.sequence not in rows or found.final_average is not None or found.closed_concept):
                    rows[st.sequence] = found
        item = old.get(name) or FinalResult(subject_name=name)
        item.component_id, item.section_id = section.component_id, section.id
        item.workload_hours = section.workload_hours
        item.scheme = data.schemes.get(section.id) if section.assessment_type != "none" else None
        item.given_hours, item.absent_hours = tally.given, tally.absent
        item.status = _evaluate(item, rows, len(data.stages))
        out.append(item)
    return out


def _compute(group: ClassGroupInfo, item: ClassResult) -> list[EnrollmentResult]:
    if blockers := pending(group):
        raise ConflictError(
            "Resolva as pendências antes de apurar.", code="results_pending", errors={"pending": blockers}
        )
    enrollments = class_enrollments([group.id])
    if not enrollments:
        raise ConflictError("A turma não tem alunos com matrícula ativa.", code="class_without_students")
    data = _load(group, enrollments)
    totals = {f.enrollment.id: f for f in frequency.frequencies(enrollments)}
    decisions = decisions_of(item)
    saved = {
        r.enrollment_id: r
        for r in EnrollmentResult.objects.filter(enrollment_id__in=[e.id for e in enrollments]).prefetch_related(
            "subjects"
        )
    }
    item.students.exclude(enrollment_id__in=[e.id for e in enrollments]).delete()
    out = []
    for e in enrollments:
        result = saved.get(e.id) or EnrollmentResult(enrollment_id=e.id, student_id=e.student_id)
        old = {x.subject_name: x for x in result.subjects.all()} if e.id in saved else {}
        total = totals[e.id]
        result.class_result = item
        result.given_hours, result.absent_hours = total.total.given, total.total.absent
        result.attendance_pct, result.min_attendance_pct = _exact_pct(total.total), total.min_pct
        subjects = _subject_rows(data, e.id, old)
        settle(result, subjects, group.stage, decisions.get(e.id))
        result.save()
        kept = {x.subject_name for x in subjects}
        for name, x in old.items():
            if name not in kept:
                x.delete()
        for x in subjects:
            x.result = result
            x.save()
        out.append(result)
    return out


def _exact_pct(tally: frequency.Tally) -> Decimal | None:
    """Duas casas, cortadas: 74,999% não vira 75% e não aprova por arredondamento."""
    if not tally.given:
        return None
    return ((tally.given - tally.absent) * 10000 // tally.given) / 100


@transaction.atomic
def compute(class_group_id: uuid.UUID) -> ClassResult:
    """Apura a turma inteira. Pode ser refeita até a publicação; as notas da recuperação final são mantidas."""
    group = get_group(class_group_id)
    item = lock_result(group)
    rows = _compute(group, item)
    old, item.status, item.computed_at = item.status, Status.COMPUTED, timezone.now()
    item.save()
    _audit(item, {"status": [old, item.status.value], **{str(r.enrollment_id): [None, r.status] for r in rows}})
    return item


# --------------------------------------------------------------------------- recuperação final


def exam_rows(section: SectionInfo) -> list[FinalResult]:
    """Alunos que fazem (ou fizeram) a recuperação final na disciplina."""
    rows = (
        FinalResult.objects.filter(section_id=section.id, scheme__isnull=False)
        .exclude(result__base_status=Outcome.FAILED_ATTENDANCE)
        .exclude(scheme__final_recovery_policy=NO_RECOVERY)
        .select_related("result__class_result", "scheme")
    )
    return [x for x in rows if is_below_year(x)]


def exam_max(item: FinalResult, total: int) -> Decimal:
    assert item.scheme is not None  # noqa: S101 (exam_rows só traz linhas com sistema)
    return calc.year_max(schemes.rules_of(item.scheme), total)


@transaction.atomic
def save_exams(section: SectionInfo, entries: list[ExamEntry], author: Author) -> None:
    """Lança as notas da recuperação final e refaz a situação dos alunos."""
    stage = final_stage(section.academic_period_id)
    if stage is None or section.class_group_id is None:
        raise ConflictError("O período letivo não tem recuperação final.", code="final_stage_missing")
    reason = diary.authorize_stage(section, stage, author)
    group = get_group(section.class_group_id)
    item = lock_result(group)
    rows = {x.id: x for x in exam_rows(section)}
    if {e.final_result_id for e in entries} - rows.keys():
        raise _invalid("scores", "A lista de alunos mudou. Recarregue a página.", code="roster_changed")
    total = len(regular_stages(section.academic_period_id))
    decisions = decisions_of(item)
    changes: dict[str, Any] = {}
    for e in entries:
        x = rows[e.final_result_id]
        limit = exam_max(x, total)
        if e.value is not None and not 0 <= e.value <= limit:
            raise _invalid("scores", f"A nota precisa ficar entre 0 e {limit:g}.")
        if x.exam_score == e.value:
            continue
        changes[str(x.result.enrollment_id)] = [
            f"{x.exam_score:.2f}" if x.exam_score is not None else None,
            f"{e.value:.2f}" if e.value is not None else None,
        ]
        x.exam_score = e.value
        assert x.scheme is not None  # noqa: S101 (exam_rows só traz linhas com sistema)
        x.status = _grade_status(x, x.scheme)
        x.save()
        result = x.result
        subjects = list(result.subjects.all())
        settle(result, subjects, group.stage, decisions.get(result.enrollment_id))
        result.save()
    if changes:
        _audit(item, {"section": [None, section.subject_name], "final_recovery": changes}, reason)


# --------------------------------------------------------------------------- publicação


@transaction.atomic
def publish_result(class_group_id: uuid.UUID) -> ClassResult:
    """Refaz a apuração, congela e avisa as famílias."""
    group = get_group(class_group_id)
    item = lock_result(group)
    if item.status != Status.COMPUTED:
        raise ConflictError("Apure o resultado antes de publicar.", code="result_not_computed")
    rows = _compute(group, item)
    if n := sum(r.status in UNDEFINED for r in rows):
        raise ConflictError(
            f"{n} aluno(s) ainda sem situação definida: em recuperação final ou sem notas.", code="results_undefined"
        )
    item.status, item.published_at = Status.PUBLISHED, timezone.now()
    item.save()
    for r in rows:
        if r.notified_status == r.status:
            continue
        publish(
            FinalResultPublished(
                aggregate_id=r.enrollment_id, student_id=r.student_id, unit_id=item.unit_id,
                is_correction=bool(r.notified_status),
            )
        )  # fmt: skip
        r.notified_status = r.status
        r.save(update_fields=["notified_status", "updated_at"])
    _audit(
        item,
        {"status": [Status.COMPUTED.value, Status.PUBLISHED.value],
         **{str(r.enrollment_id): [None, r.status] for r in rows}},
    )  # fmt: skip
    return item


@transaction.atomic
def reopen_result(class_group_id: uuid.UUID, reason: str, *, can_override: bool) -> ClassResult:
    if not can_override:
        raise PermissionDeniedError("Só a Direção pode reabrir o resultado.", code="reopen_not_allowed")
    reason = reason.strip()
    if not reason or len(reason) > diary.REASON_MAX:
        raise _invalid("reason", "Informe a justificativa da reabertura.", code="reason_required")
    item = lock_result(get_group(class_group_id), writing=False)
    if item.status != Status.PUBLISHED:
        raise ConflictError("O resultado não está publicado.", code="result_not_published")
    item.status, item.reopened_at, item.reopen_reason = Status.COMPUTED, timezone.now(), reason
    item.save()
    _audit(item, {"status": [Status.PUBLISHED.value, Status.COMPUTED.value]}, reason)
    return item


class AcademicOutcome:
    """Porta usada pela rematrícula: quem repete a série (``core.ports.AcademicOutcomePort``)."""

    def retained_enrollments(self, enrollment_ids: set[uuid.UUID]) -> set[uuid.UUID]:
        return set(
            EnrollmentResult.objects.filter(
                enrollment_id__in=enrollment_ids, status__in=FAILED, class_result__status=Status.PUBLISHED
            ).values_list("enrollment_id", flat=True)
        )
