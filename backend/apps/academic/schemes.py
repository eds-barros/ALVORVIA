"""Sistemas de avaliação e onde cada um vale (HU-ACA-002; RF-ACA-003, RF-ACA-004; ADR-0037)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from django.db import transaction

from apps.academic.calc import Rules
from apps.academic.models import ConceptScaleItem, GradingScheme, GradingSchemeAssignment, GradingSchemeStage
from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.interfaces import SectionInfo, curriculum_options

Kind = GradingScheme.Kind
FIELDS = (
    "name", "kind", "max_value", "decimal_places", "rounding", "passing_grade", "final_passing_grade",
    "stage_formula", "final_formula", "recovery_policy", "final_recovery_policy", "final_recovery_passing_grade",
    "is_active",
)  # fmt: skip
#: Só o nome e a disponibilidade mudam depois que um diário foi fechado com o sistema.
FREE_FIELDS = {"name", "is_active"}
#: Não afetam a etapa fechada: mudam até a primeira apuração de resultado com o sistema.
FINAL_FIELDS = {"final_recovery_policy", "final_recovery_passing_grade"}


@dataclass(frozen=True, slots=True)
class SchemeInput:
    name: str
    kind: str
    max_value: Decimal = Decimal("10")
    decimal_places: int = 1
    rounding: str = "half_up"
    passing_grade: Decimal = Decimal("6")
    final_passing_grade: Decimal = Decimal("6")
    stage_formula: str = "weighted"
    final_formula: str = "arithmetic"
    recovery_policy: str = "replace_if_higher"
    final_recovery_policy: str = "none"
    final_recovery_passing_grade: Decimal = Decimal("6")
    is_active: bool = True
    weights: list[dict[str, Any]] = field(default_factory=list)
    concepts: list[dict[str, Any]] = field(default_factory=list)
    assignments: list[dict[str, Any]] = field(default_factory=list)


def _invalid(name: str, message: str) -> DomainError:
    return DomainError(message, code="validation_error", errors={name: [message]})


def rules_of(scheme: GradingScheme) -> Rules:
    return Rules(
        max_value=scheme.max_value, decimal_places=scheme.decimal_places, rounding=scheme.rounding,
        stage_formula=scheme.stage_formula, final_formula=scheme.final_formula,
        recovery_policy=scheme.recovery_policy, weights={w.sequence: w.weight for w in scheme.weights.all()},
    )  # fmt: skip


def input_rules(data: SchemeInput) -> Rules:
    """Regras de um sistema ainda não salvo (simulador)."""
    return Rules(
        max_value=data.max_value, decimal_places=data.decimal_places, rounding=data.rounding,
        stage_formula=data.stage_formula, final_formula=data.final_formula, recovery_policy=data.recovery_policy,
        weights={w["sequence"]: w["weight"] for w in data.weights},
    )  # fmt: skip


def validate(data: SchemeInput) -> None:
    if not data.name.strip():
        raise _invalid("name", "Informe o nome.")
    if data.kind == Kind.NUMERIC:
        if data.max_value <= 0:
            raise _invalid("max_value", "Informe uma nota máxima maior que zero.")
        if not 0 <= data.passing_grade <= data.max_value:
            raise _invalid("passing_grade", "A nota mínima precisa ficar entre zero e a nota máxima.")
        if data.final_passing_grade < 0:
            raise _invalid("final_passing_grade", "Informe uma nota igual ou maior que zero.")
        if data.final_formula != "sum" and data.final_passing_grade > data.max_value:
            raise _invalid("final_passing_grade", "A nota mínima do ano não pode passar da nota máxima.")
        after_exam = data.final_recovery_passing_grade
        if after_exam < 0 or (data.final_formula != "sum" and after_exam > data.max_value):
            raise _invalid("final_recovery_passing_grade", "Informe uma nota entre zero e a nota máxima.")
    if data.kind == Kind.CONCEPT:
        codes = [c["code"].strip() for c in data.concepts]
        if len(codes) == 1 or not codes or not all(codes) or len(set(codes)) != len(codes):
            raise _invalid("concepts", "Informe ao menos dois conceitos, sem repetir.")
        if not any(c["is_passing"] for c in data.concepts):
            raise _invalid("concepts", "Marque ao menos um conceito como suficiente.")
    sequences = [w["sequence"] for w in data.weights]
    if len(set(sequences)) != len(sequences) or any(w["weight"] <= 0 for w in data.weights):
        raise _invalid("weights", "Informe um peso maior que zero por etapa.")


def get_scheme(scheme_id: uuid.UUID, *, lock: bool = False) -> GradingScheme:
    qs = GradingScheme.objects.select_for_update() if lock else GradingScheme.objects.all()
    scheme: GradingScheme | None = qs.filter(id=scheme_id).first()
    if scheme is None:
        raise NotFoundError("Sistema de avaliação não encontrado.", code="grading_scheme_not_found")
    return scheme


def is_used(scheme: GradingScheme) -> bool:
    """Algum diário já foi fechado com o sistema?"""
    return scheme.closures.exists()


def _set_assignments(scheme: GradingScheme, rows: list[dict[str, Any]]) -> None:
    valid = {(c.id, level_id) for c in curriculum_options() for level_id in [None, *(lv for lv, _ in c.levels)]}
    wanted = {(r["curriculum_id"], r.get("level_id")) for r in rows}
    if wanted - valid - set(scheme.assignments.values_list("curriculum_id", "level_id")):
        raise _invalid("assignments", "Matriz ou série não encontrada.")
    others = GradingSchemeAssignment.objects.filter(kind=scheme.kind).exclude(scheme=scheme).select_related("scheme")
    for other in others:
        if (other.curriculum_id, other.level_id) in wanted:
            raise ConflictError(
                f"O sistema “{other.scheme.name}” já vale para uma das séries escolhidas.",
                code="grading_assignment_conflict",
            )
    scheme.assignments.all().delete()
    GradingSchemeAssignment.objects.bulk_create(
        GradingSchemeAssignment(scheme=scheme, kind=scheme.kind, curriculum_id=c, level_id=lv) for c, lv in wanted
    )


@transaction.atomic
def save_scheme(data: SchemeInput, scheme_id: uuid.UUID | None = None) -> GradingScheme:
    """Cria ou altera. Com diário fechado, as regras de cálculo não mudam: crie outro sistema."""
    validate(data)
    scheme = get_scheme(scheme_id, lock=True) if scheme_id else GradingScheme()
    name = data.name.strip()
    if GradingScheme.objects.filter(name__iexact=name).exclude(id=scheme.id).exists():
        raise ConflictError("Já existe um sistema de avaliação com este nome.", code="grading_scheme_duplicate")
    new = {f: getattr(data, f) for f in FIELDS} | {"name": name}
    changes = {f: [str(getattr(scheme, f)) if scheme_id else None, str(v)] for f, v in new.items()
               if not scheme_id or getattr(scheme, f) != v}  # fmt: skip
    weights = {w["sequence"]: w["weight"] for w in data.weights} if data.kind == Kind.NUMERIC else {}
    concepts = (
        [(c["code"].strip(), c["label"].strip(), c["is_passing"]) for c in data.concepts]
        if data.kind == Kind.CONCEPT
        else []
    )
    if scheme_id:
        old_weights = {w.sequence: w.weight for w in scheme.weights.all()}
        old_concepts = [(c.code, c.label, c.is_passing) for c in scheme.concepts.all()]
        if old_weights != weights:
            changes["weights"] = [str(sorted(old_weights.items())), str(sorted(weights.items()))]
        if old_concepts != concepts:
            changes["concepts"] = [str(old_concepts), str(concepts)]
        is_final_locked = scheme.final_results.exists()
        locked = changes.keys() - FREE_FIELDS - (set() if is_final_locked else FINAL_FIELDS)
        if locked and (is_final_locked or is_used(scheme)):
            raise ConflictError(
                "Há diários fechados com este sistema. Crie outro para mudar as regras.", code="grading_scheme_in_use"
            )
    for f, v in new.items():
        setattr(scheme, f, v)
    scheme.save()
    if not scheme_id or "weights" in changes:
        scheme.weights.all().delete()
        GradingSchemeStage.objects.bulk_create(
            GradingSchemeStage(scheme=scheme, sequence=s, weight=w) for s, w in weights.items()
        )
    if not scheme_id or "concepts" in changes:
        scheme.concepts.all().delete()
        ConceptScaleItem.objects.bulk_create(
            ConceptScaleItem(scheme=scheme, position=i, code=c, label=label, is_passing=ok)
            for i, (c, label, ok) in enumerate(concepts, start=1)
        )
    before = set(scheme.assignments.values_list("curriculum_id", "level_id"))
    _set_assignments(scheme, data.assignments)
    after = set(scheme.assignments.values_list("curriculum_id", "level_id"))
    if before != after:
        changes["assignments"] = [str(len(before)), str(len(after))]
    if changes:
        action = AuditAction.UPDATE if scheme_id else AuditAction.CREATE
        record(action, entity_type=GradingScheme._meta.label, entity_id=scheme.id, changes=changes)
    return scheme


@transaction.atomic
def delete_scheme(scheme_id: uuid.UUID) -> None:
    scheme = get_scheme(scheme_id, lock=True)
    if is_used(scheme):
        raise ConflictError("Há diários fechados com este sistema. Desative-o.", code="grading_scheme_in_use")
    record(
        AuditAction.DELETE, entity_type=GradingScheme._meta.label, entity_id=scheme.id,
        changes={"name": [scheme.name, None]},
    )  # fmt: skip
    scheme.delete()


def schemes_for(sections: list[SectionInfo]) -> dict[uuid.UUID, GradingScheme]:
    """Sistema de cada turma-disciplina: o da série e, na falta dele, o da matriz."""
    rows = GradingSchemeAssignment.objects.filter(
        curriculum_id__in={s.curriculum_id for s in sections}, scheme__is_active=True
    ).select_related("scheme")
    by_key = {(a.curriculum_id, a.level_id, a.kind): a.scheme for a in rows}
    found = {}
    for s in sections:
        scheme = by_key.get((s.curriculum_id, s.level_id, s.assessment_type)) or by_key.get(
            (s.curriculum_id, None, s.assessment_type)
        )
        if scheme:
            found[s.id] = scheme
    return found
