"""Regras da estrutura acadêmica: cursos, disciplinas, matrizes versionadas e salas.

Requisitos: RF-CAD-013 a 015; ADR-0014. Toda alteração é auditada com as diferenças.

Matriz curricular:
- nasce em rascunho, com versão sequencial por curso;
- só o rascunho aceita alterar níveis, disciplinas e requisitos;
- a ativação confere a consistência e calcula a carga horária das obrigatórias;
- uma matriz vigente ou descontinuada não muda: alterações exigem nova versão, criada como
  cópia. Alunos permanecem na versão em que ingressaram.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Max, Model, Sum
from django.utils import timezone

from apps.audit.interfaces import AuditAction, compute_changes, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.models import (
    ComponentRequisite,
    Curriculum,
    CurriculumComponent,
    CurriculumLevel,
    EducationLevel,
    Program,
    ProgramUnit,
    Room,
    Subject,
)
from apps.institution.interfaces import unit_offers

_CODE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
MIN_YEAR, MAX_YEAR = 1900, 2200
MAX_LESSON_MINUTES = 240
MAX_REFERENCE_AGE = 99
MAX_ROOM_CAPACITY = 5000
MAX_RESOURCE_LENGTH = 40


def _snapshot(obj: Model, fields: tuple[str, ...]) -> dict[str, Any]:
    return {name: getattr(obj, name) for name in fields}


def _audit(
    action: str, obj: Model, before: dict[str, Any] | None, after: dict[str, Any] | None,
    *, unit_id: uuid.UUID | None = None,
) -> None:  # fmt: skip
    record(
        action,
        entity_type=obj._meta.label,
        entity_id=obj.pk,
        unit_id=unit_id,
        changes=compute_changes(type(obj), before, after),
    )


def _record(obj: Model, changes: dict[str, Any], action: str = AuditAction.UPDATE) -> None:
    record(action, entity_type=obj._meta.label, entity_id=obj.pk, changes=changes)


def _invalid(field_name: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field_name: [message]})


def _code(value: str, max_length: int) -> str:
    code = value.strip().upper()
    if not _CODE.match(code) or len(code) > max_length:
        raise _invalid("code", f"Use até {max_length} letras, números, ponto, barra, hífen ou sublinhado.")
    return code


def _name(value: str) -> str:
    name = value.strip()
    if not name:
        raise _invalid("name", "Informe o nome.")
    return name


# ------------------------------------------------------------------ cursos (RF-CAD-013, RF-CAD-014)

PROGRAM_FIELDS = (
    "code",
    "name",
    "education_level",
    "stage",
    "degree_type",
    "modality",
    "emec_course_code",
    "is_active",
)


@dataclass(frozen=True, slots=True)
class ProgramInput:
    code: str
    name: str
    education_level: str
    stage: str = ""
    degree_type: str = ""
    modality: str = Program.Modality.IN_PERSON
    emec_course_code: str = ""
    is_active: bool = True


def _clean_program(data: ProgramInput, program: Program | None) -> dict[str, Any]:
    values = {name: getattr(data, name) for name in PROGRAM_FIELDS}
    values["code"] = _code(data.code, 20)
    values["name"] = _name(data.name)
    values["emec_course_code"] = data.emec_course_code.strip()
    if data.education_level not in EducationLevel.values:
        raise _invalid("education_level", "Nível de ensino inválido.")
    if data.education_level == EducationLevel.BASIC:
        if data.stage not in Program.Stage.values:
            raise _invalid("stage", "Informe a etapa da educação básica.")
        values["degree_type"] = ""
    else:
        if data.degree_type not in Program.DegreeType.values:
            raise _invalid("degree_type", "Informe o grau do curso superior.")
        values["stage"] = ""
    if data.modality not in Program.Modality.values:
        raise _invalid("modality", "Modalidade inválida.")
    if program is not None and program.education_level != data.education_level and program.curricula.exists():
        raise _invalid(
            "education_level",
            "O curso já tem matriz curricular; o nível de ensino não pode mudar.",
            "program_level_locked",
        )
    taken = Program.objects.filter(code=values["code"])
    if program is not None:
        taken = taken.exclude(id=program.id)
    if taken.exists():
        raise ConflictError("Já existe um curso com este código.", code="program_code_conflict")
    return values


def get_program(program_id: uuid.UUID, *, for_update: bool = False) -> Program:
    qs = Program.objects.select_for_update() if for_update else Program.objects.all()
    program: Program | None = qs.filter(id=program_id).first()
    if program is None:
        raise NotFoundError("Curso não encontrado.", code="program_not_found")
    return program


def create_program(data: ProgramInput, *, actor_id: uuid.UUID) -> Program:
    """Cadastra curso (HU-CAD-007)."""
    values = _clean_program(data, None)
    program: Program = Program.objects.create(**values, created_by=actor_id, updated_by=actor_id)
    _audit(AuditAction.CREATE, program, None, _snapshot(program, PROGRAM_FIELDS))
    return program


@transaction.atomic
def update_program(program_id: uuid.UUID, data: ProgramInput, *, actor_id: uuid.UUID) -> Program:
    program = get_program(program_id, for_update=True)
    values = _clean_program(data, program)
    before = _snapshot(program, PROGRAM_FIELDS)
    for name, value in values.items():
        setattr(program, name, value)
    program.updated_by = actor_id
    program.save()
    _audit(AuditAction.UPDATE, program, before, _snapshot(program, PROGRAM_FIELDS))
    return program


def changed_units(program_id: uuid.UUID, unit_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    """Unidades que entram ou saem do curso (a API exige escopo de gestão em cada uma)."""
    current = set(ProgramUnit.objects.filter(program_id=program_id).values_list("unit_id", flat=True))
    return current.symmetric_difference(set(unit_ids))


@transaction.atomic
def set_program_units(program_id: uuid.UUID, unit_ids: list[uuid.UUID], *, actor_id: uuid.UUID) -> Program:
    """Define as unidades que ofertam o curso; cada uma precisa ofertar o nível de ensino do curso."""
    program = get_program(program_id, for_update=True)
    wanted = list(dict.fromkeys(unit_ids))
    current = set(ProgramUnit.objects.filter(program=program).values_list("unit_id", flat=True))
    added = [u for u in wanted if u not in current]
    for unit_id in added:
        if not unit_offers(unit_id, program.education_level):
            raise _invalid(
                "unit_ids", "A unidade não existe ou não oferta este nível de ensino.", "unit_level_mismatch"
            )
    removed = current - set(wanted)
    ProgramUnit.objects.filter(program=program, unit_id__in=removed).delete()
    for unit_id in added:
        ProgramUnit.objects.create(program=program, unit_id=unit_id, created_by=actor_id, updated_by=actor_id)
    if removed or added:
        _record(program, {"unit_ids": {"before": sorted(map(str, current)), "after": sorted(map(str, wanted))}})
    return program


# ------------------------------------------------------------------ disciplinas

SUBJECT_FIELDS = ("code", "name", "knowledge_area", "syllabus", "is_active")


@dataclass(frozen=True, slots=True)
class SubjectInput:
    code: str
    name: str
    knowledge_area: str = ""
    syllabus: str = ""
    is_active: bool = True


def _clean_subject(data: SubjectInput, subject: Subject | None) -> dict[str, Any]:
    values = {
        "code": _code(data.code, 20),
        "name": _name(data.name),
        "knowledge_area": data.knowledge_area.strip(),
        "syllabus": data.syllabus.strip(),
        "is_active": data.is_active,
    }
    taken = Subject.objects.filter(code=values["code"])
    if subject is not None:
        taken = taken.exclude(id=subject.id)
    if taken.exists():
        raise ConflictError("Já existe uma disciplina com este código.", code="subject_code_conflict")
    return values


def get_subject(subject_id: uuid.UUID) -> Subject:
    subject: Subject | None = Subject.objects.filter(id=subject_id).first()
    if subject is None:
        raise NotFoundError("Disciplina não encontrada.", code="subject_not_found")
    return subject


def create_subject(data: SubjectInput, *, actor_id: uuid.UUID) -> Subject:
    values = _clean_subject(data, None)
    subject: Subject = Subject.objects.create(**values, created_by=actor_id, updated_by=actor_id)
    _audit(AuditAction.CREATE, subject, None, _snapshot(subject, SUBJECT_FIELDS))
    return subject


@transaction.atomic
def update_subject(subject_id: uuid.UUID, data: SubjectInput, *, actor_id: uuid.UUID) -> Subject:
    subject = get_subject(subject_id)
    values = _clean_subject(data, subject)
    before = _snapshot(subject, SUBJECT_FIELDS)
    for name, value in values.items():
        setattr(subject, name, value)
    subject.updated_by = actor_id
    subject.save()
    _audit(AuditAction.UPDATE, subject, before, _snapshot(subject, SUBJECT_FIELDS))
    return subject


@transaction.atomic
def delete_subject(subject_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    """Exclui disciplina sem uso; a que está em alguma matriz só pode ser desativada."""
    subject = get_subject(subject_id)
    if CurriculumComponent.objects.filter(subject=subject).exists():
        raise ConflictError(
            "A disciplina está em uma matriz curricular. Desative-a em vez de excluir.", code="subject_in_use"
        )
    before = _snapshot(subject, SUBJECT_FIELDS)
    subject.soft_delete(actor_id)
    _audit(AuditAction.DELETE, subject, before, None)


# ------------------------------------------------------------------ matrizes curriculares

CURRICULUM_FIELDS = (
    "code", "valid_from_year", "min_credits_per_period", "max_credits_per_period", "lesson_duration_minutes",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class CurriculumInput:
    code: str
    valid_from_year: int
    lesson_duration_minutes: int = 50
    min_credits_per_period: int | None = None
    max_credits_per_period: int | None = None


def _clean_curriculum(data: CurriculumInput, program: Program) -> dict[str, Any]:
    if not MIN_YEAR <= data.valid_from_year <= MAX_YEAR:
        raise _invalid("valid_from_year", "Ano inválido.")
    if not 1 <= data.lesson_duration_minutes <= MAX_LESSON_MINUTES:
        raise _invalid("lesson_duration_minutes", "Informe a duração da hora-aula entre 1 e 240 minutos.")
    min_c, max_c = data.min_credits_per_period, data.max_credits_per_period
    if program.education_level == EducationLevel.BASIC and (min_c is not None or max_c is not None):
        raise _invalid("min_credits_per_period", "Limites de créditos valem só para a educação superior.")
    if min_c is not None and max_c is not None and max_c < min_c:
        raise _invalid("max_credits_per_period", "O máximo deve ser maior ou igual ao mínimo.")
    return {
        "code": _code(data.code, 30),
        "valid_from_year": data.valid_from_year,
        "lesson_duration_minutes": data.lesson_duration_minutes,
        "min_credits_per_period": min_c,
        "max_credits_per_period": max_c,
    }


def get_curriculum(curriculum_id: uuid.UUID, *, for_update: bool = False) -> Curriculum:
    qs = Curriculum.objects.select_related("program")
    if for_update:
        qs = qs.select_for_update(of=("self",))
    curriculum: Curriculum | None = qs.filter(id=curriculum_id).first()
    if curriculum is None:
        raise NotFoundError("Matriz curricular não encontrada.", code="curriculum_not_found")
    return curriculum


def _draft(curriculum_id: uuid.UUID) -> Curriculum:
    curriculum = get_curriculum(curriculum_id, for_update=True)
    if curriculum.status != Curriculum.Status.DRAFT:
        raise ConflictError(
            "A matriz não está em rascunho. Para alterar, crie uma nova versão.", code="curriculum_not_draft"
        )
    return curriculum


def _next_version(program: Program) -> int:
    return int(program.curricula.aggregate(v=Max("version"))["v"] or 0) + 1


@transaction.atomic
def create_curriculum(program_id: uuid.UUID, data: CurriculumInput, *, actor_id: uuid.UUID) -> Curriculum:
    """Cria matriz em rascunho com a próxima versão do curso (um rascunho por curso)."""
    program = get_program(program_id, for_update=True)
    values = _clean_curriculum(data, program)
    if program.curricula.filter(status=Curriculum.Status.DRAFT).exists():
        raise ConflictError("O curso já tem uma matriz em rascunho.", code="curriculum_draft_exists")
    curriculum: Curriculum = Curriculum.objects.create(
        program=program, version=_next_version(program), **values, created_by=actor_id, updated_by=actor_id
    )
    after = {**_snapshot(curriculum, CURRICULUM_FIELDS), "version": curriculum.version}
    _audit(AuditAction.CREATE, curriculum, None, after)
    return curriculum


@transaction.atomic
def update_curriculum(curriculum_id: uuid.UUID, data: CurriculumInput, *, actor_id: uuid.UUID) -> Curriculum:
    curriculum = _draft(curriculum_id)
    values = _clean_curriculum(data, curriculum.program)
    before = _snapshot(curriculum, CURRICULUM_FIELDS)
    for name, value in values.items():
        setattr(curriculum, name, value)
    curriculum.updated_by = actor_id
    curriculum.save()
    _audit(AuditAction.UPDATE, curriculum, before, _snapshot(curriculum, CURRICULUM_FIELDS))
    return curriculum


@transaction.atomic
def delete_curriculum(curriculum_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    """Exclui matriz em rascunho; a vigente ou descontinuada é histórico."""
    curriculum = _draft(curriculum_id)
    before = {**_snapshot(curriculum, CURRICULUM_FIELDS), "version": curriculum.version}
    _audit(AuditAction.DELETE, curriculum, before, None)
    ComponentRequisite.objects.filter(component__curriculum=curriculum).delete()
    curriculum.components.all().delete()
    curriculum.levels.all().delete()
    curriculum.delete()


def activation_issues(curriculum: Curriculum) -> list[str]:
    """Pendências que impedem ativar a matriz."""
    issues: list[str] = []
    if not curriculum.program.is_active:
        issues.append("O curso está inativo.")
    if not curriculum.levels.exists():
        issues.append("Cadastre ao menos um nível.")
    components = curriculum.components.all()
    if not components.exists():
        issues.append("Cadastre ao menos uma disciplina.")
    if curriculum.program.education_level == EducationLevel.BASIC:
        if components.filter(level__isnull=True).exists():
            issues.append("Na educação básica, toda disciplina precisa de série ou ano.")
    else:
        if components.filter(credits__isnull=True).exists():
            issues.append("No ensino superior, informe os créditos de todas as disciplinas.")
        if components.filter(kind=CurriculumComponent.Kind.MANDATORY, level__isnull=True).exists():
            issues.append("Disciplina obrigatória precisa de período ideal.")
    empty = [level.name for level in curriculum.levels.all() if not level.components.exists()]
    if empty:
        issues.append(f"Níveis sem disciplina: {', '.join(empty)}.")
    return issues


@transaction.atomic
def activate_curriculum(curriculum_id: uuid.UUID, *, actor_id: uuid.UUID) -> Curriculum:
    """Ativa a matriz: valida a consistência e calcula a carga horária das obrigatórias."""
    curriculum = _draft(curriculum_id)
    issues = activation_issues(curriculum)
    if issues:
        raise DomainError("A matriz tem pendências.", code="curriculum_incomplete", errors={"non_field_errors": issues})
    mandatory = curriculum.components.filter(kind=CurriculumComponent.Kind.MANDATORY)
    curriculum.total_hours = mandatory.aggregate(t=Sum("workload_hours"))["t"] or Decimal("0")
    curriculum.status = Curriculum.Status.ACTIVE
    curriculum.activated_at = timezone.now()
    curriculum.updated_by = actor_id
    curriculum.save()
    _record(
        curriculum,
        {"status": {"before": "draft", "after": "active"}, "total_hours": {"after": str(curriculum.total_hours)}},
    )
    return curriculum


@transaction.atomic
def retire_curriculum(curriculum_id: uuid.UUID, *, actor_id: uuid.UUID) -> Curriculum:
    """Descontinua a matriz vigente: deixa de receber ingressantes; quem está nela continua."""
    curriculum = get_curriculum(curriculum_id, for_update=True)
    if curriculum.status != Curriculum.Status.ACTIVE:
        raise ConflictError("Só a matriz vigente pode ser descontinuada.", code="curriculum_not_active")
    curriculum.status = Curriculum.Status.RETIRED
    curriculum.updated_by = actor_id
    curriculum.save()
    _record(curriculum, {"status": {"before": "active", "after": "retired"}})
    return curriculum


@transaction.atomic
def new_version(curriculum_id: uuid.UUID, *, actor_id: uuid.UUID) -> Curriculum:
    """Copia a matriz (níveis, disciplinas e requisitos) para um rascunho com a próxima versão."""
    source = get_curriculum(curriculum_id)
    program = get_program(source.program_id, for_update=True)
    if program.curricula.filter(status=Curriculum.Status.DRAFT).exists():
        raise ConflictError("O curso já tem uma matriz em rascunho.", code="curriculum_draft_exists")
    copy: Curriculum = Curriculum.objects.create(
        program=program,
        version=_next_version(program),
        code=source.code,
        valid_from_year=source.valid_from_year,
        lesson_duration_minutes=source.lesson_duration_minutes,
        min_credits_per_period=source.min_credits_per_period,
        max_credits_per_period=source.max_credits_per_period,
        created_by=actor_id,
        updated_by=actor_id,
    )
    levels: dict[uuid.UUID, CurriculumLevel] = {}
    for level in source.levels.all():
        levels[level.id] = CurriculumLevel.objects.create(
            curriculum=copy, sequence=level.sequence, name=level.name, reference_age=level.reference_age,
            created_by=actor_id, updated_by=actor_id,
        )  # fmt: skip
    components: dict[uuid.UUID, CurriculumComponent] = {}
    for comp in source.components.all():
        components[comp.id] = CurriculumComponent.objects.create(
            curriculum=copy,
            level=levels[comp.level_id] if comp.level_id else None,
            subject_id=comp.subject_id,
            workload_hours=comp.workload_hours,
            credits=comp.credits,
            kind=comp.kind,
            assessment_type=comp.assessment_type,
            counts_for_attendance=comp.counts_for_attendance,
            created_by=actor_id,
            updated_by=actor_id,
        )
    for req in ComponentRequisite.objects.filter(component__curriculum=source):
        ComponentRequisite.objects.create(
            component=components[req.component_id], required=components[req.required_id], kind=req.kind,
            created_by=actor_id, updated_by=actor_id,
        )  # fmt: skip
    _record(copy, {"version": {"after": copy.version}, "copied_from": {"after": str(source.id)}}, AuditAction.CREATE)
    return copy


# ------------------------------------------------------------------ níveis

LEVEL_FIELDS = ("sequence", "name", "reference_age")


@dataclass(frozen=True, slots=True)
class LevelInput:
    sequence: int
    name: str
    reference_age: int | None = None


def _clean_level(data: LevelInput, curriculum: Curriculum, level: CurriculumLevel | None) -> dict[str, Any]:
    if data.sequence < 1:
        raise _invalid("sequence", "A ordem começa em 1.")
    if data.reference_age is not None and not 0 <= data.reference_age <= MAX_REFERENCE_AGE:
        raise _invalid("reference_age", "Idade inválida.")
    taken = CurriculumLevel.objects.filter(curriculum=curriculum, sequence=data.sequence)
    if level is not None:
        taken = taken.exclude(id=level.id)
    if taken.exists():
        raise ConflictError("Já existe um nível com esta ordem.", code="level_sequence_conflict")
    return {"sequence": data.sequence, "name": _name(data.name), "reference_age": data.reference_age}


def get_level(level_id: uuid.UUID) -> CurriculumLevel:
    level: CurriculumLevel | None = CurriculumLevel.objects.filter(id=level_id).first()
    if level is None:
        raise NotFoundError("Nível não encontrado.", code="level_not_found")
    return level


@transaction.atomic
def add_level(curriculum_id: uuid.UUID, data: LevelInput, *, actor_id: uuid.UUID) -> CurriculumLevel:
    curriculum = _draft(curriculum_id)
    values = _clean_level(data, curriculum, None)
    level: CurriculumLevel = CurriculumLevel.objects.create(
        curriculum=curriculum, **values, created_by=actor_id, updated_by=actor_id
    )
    _audit(AuditAction.CREATE, level, None, _snapshot(level, LEVEL_FIELDS))
    return level


@transaction.atomic
def update_level(level_id: uuid.UUID, data: LevelInput, *, actor_id: uuid.UUID) -> CurriculumLevel:
    level = get_level(level_id)
    curriculum = _draft(level.curriculum_id)
    values = _clean_level(data, curriculum, level)
    before = _snapshot(level, LEVEL_FIELDS)
    for name, value in values.items():
        setattr(level, name, value)
    level.updated_by = actor_id
    level.save()
    _audit(AuditAction.UPDATE, level, before, _snapshot(level, LEVEL_FIELDS))
    return level


@transaction.atomic
def delete_level(level_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    level = get_level(level_id)
    _draft(level.curriculum_id)
    if level.components.exists():
        raise ConflictError("O nível tem disciplinas. Remova-as ou mude-as de nível antes.", code="level_in_use")
    _audit(AuditAction.DELETE, level, _snapshot(level, LEVEL_FIELDS), None)
    level.delete()


# ------------------------------------------------------------------ disciplinas da matriz

COMPONENT_FIELDS = (
    "level_id", "subject_id", "workload_hours", "credits", "kind", "assessment_type", "counts_for_attendance",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class ComponentInput:
    subject_id: uuid.UUID
    workload_hours: Decimal
    level_id: uuid.UUID | None = None
    credits: Decimal | None = None
    kind: str = CurriculumComponent.Kind.MANDATORY
    assessment_type: str = CurriculumComponent.AssessmentType.NUMERIC
    counts_for_attendance: bool = True


def _clean_component(
    data: ComponentInput, curriculum: Curriculum, component: CurriculumComponent | None
) -> dict[str, Any]:
    if data.workload_hours <= 0:
        raise _invalid("workload_hours", "A carga horária deve ser maior que zero.")
    if data.credits is not None and data.credits < 0:
        raise _invalid("credits", "Créditos inválidos.")
    if data.kind not in CurriculumComponent.Kind.values:
        raise _invalid("kind", "Tipo inválido.")
    if curriculum.program.education_level == EducationLevel.BASIC and data.kind == CurriculumComponent.Kind.OPTIONAL:
        raise _invalid("kind", "Optativa sem período vale só para a educação superior.")
    if data.assessment_type not in CurriculumComponent.AssessmentType.values:
        raise _invalid("assessment_type", "Forma de avaliação inválida.")
    if data.level_id is not None and not curriculum.levels.filter(id=data.level_id).exists():
        raise _invalid("level_id", "O nível não pertence a esta matriz.")
    subject = Subject.objects.filter(id=data.subject_id).first()
    if subject is None:
        raise _invalid("subject_id", "Disciplina não encontrada.")
    if not subject.is_active and (component is None or component.subject_id != subject.id):
        raise _invalid("subject_id", "A disciplina está inativa.")
    taken = CurriculumComponent.objects.filter(curriculum=curriculum, subject_id=data.subject_id)
    if component is not None:
        taken = taken.exclude(id=component.id)
    if taken.exists():
        raise ConflictError("A disciplina já está nesta matriz.", code="component_subject_conflict")
    return {name: getattr(data, name) for name in COMPONENT_FIELDS}


def get_component(component_id: uuid.UUID) -> CurriculumComponent:
    component: CurriculumComponent | None = CurriculumComponent.objects.filter(id=component_id).first()
    if component is None:
        raise NotFoundError("Disciplina da matriz não encontrada.", code="component_not_found")
    return component


@transaction.atomic
def add_component(curriculum_id: uuid.UUID, data: ComponentInput, *, actor_id: uuid.UUID) -> CurriculumComponent:
    curriculum = _draft(curriculum_id)
    values = _clean_component(data, curriculum, None)
    component: CurriculumComponent = CurriculumComponent.objects.create(
        curriculum=curriculum, **values, created_by=actor_id, updated_by=actor_id
    )
    _audit(AuditAction.CREATE, component, None, _snapshot(component, COMPONENT_FIELDS))
    return component


@transaction.atomic
def update_component(component_id: uuid.UUID, data: ComponentInput, *, actor_id: uuid.UUID) -> CurriculumComponent:
    component = get_component(component_id)
    curriculum = _draft(component.curriculum_id)
    values = _clean_component(data, curriculum, component)
    before = _snapshot(component, COMPONENT_FIELDS)
    for name, value in values.items():
        setattr(component, name, value)
    component.updated_by = actor_id
    component.save()
    _audit(AuditAction.UPDATE, component, before, _snapshot(component, COMPONENT_FIELDS))
    return component


@transaction.atomic
def delete_component(component_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    component = get_component(component_id)
    _draft(component.curriculum_id)
    _audit(AuditAction.DELETE, component, _snapshot(component, COMPONENT_FIELDS), None)
    component.delete()


# ------------------------------------------------------------------ requisitos (superior)


@dataclass(frozen=True, slots=True)
class RequisiteInput:
    required_id: uuid.UUID
    kind: str = ComponentRequisite.Kind.PREREQUISITE


def _creates_cycle(curriculum: Curriculum, component_id: uuid.UUID, required_id: uuid.UUID) -> bool:
    """A disciplina exigida já depende, direta ou indiretamente, da disciplina?"""
    edges: dict[uuid.UUID, list[uuid.UUID]] = {}
    rows = ComponentRequisite.objects.filter(
        component__curriculum=curriculum, kind=ComponentRequisite.Kind.PREREQUISITE
    ).values_list("component_id", "required_id")
    for src, dst in rows:
        edges.setdefault(src, []).append(dst)
    stack, seen = [required_id], set()
    while stack:
        node = stack.pop()
        if node == component_id:
            return True
        if node not in seen:
            seen.add(node)
            stack.extend(edges.get(node, []))
    return False


@transaction.atomic
def add_requisite(component_id: uuid.UUID, data: RequisiteInput, *, actor_id: uuid.UUID) -> ComponentRequisite:
    """Pré-requisito ou correquisito entre disciplinas da mesma matriz do ensino superior."""
    component = get_component(component_id)
    curriculum = _draft(component.curriculum_id)
    if curriculum.program.education_level != EducationLevel.HIGHER:
        raise _invalid("required_id", "Requisitos valem só para a educação superior.", "requisite_not_allowed")
    if data.kind not in ComponentRequisite.Kind.values:
        raise _invalid("kind", "Tipo inválido.")
    if data.required_id == component.id:
        raise _invalid("required_id", "A disciplina não pode exigir a si mesma.")
    if not curriculum.components.filter(id=data.required_id).exists():
        raise _invalid("required_id", "A disciplina exigida não pertence a esta matriz.")
    if ComponentRequisite.objects.filter(component=component, required_id=data.required_id).exists():
        raise ConflictError("Este requisito já existe.", code="requisite_conflict")
    if data.kind == ComponentRequisite.Kind.PREREQUISITE and _creates_cycle(curriculum, component.id, data.required_id):
        raise _invalid("required_id", "O requisito criaria um ciclo entre disciplinas.", "requisite_cycle")
    requisite: ComponentRequisite = ComponentRequisite.objects.create(
        component=component, required_id=data.required_id, kind=data.kind, created_by=actor_id, updated_by=actor_id
    )
    _audit(AuditAction.CREATE, requisite, None, {"required_id": data.required_id, "kind": data.kind})
    return requisite


@transaction.atomic
def delete_requisite(requisite_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    requisite: ComponentRequisite | None = (
        ComponentRequisite.objects.select_related("component").filter(id=requisite_id).first()
    )
    if requisite is None:
        raise NotFoundError("Requisito não encontrado.", code="requisite_not_found")
    _draft(requisite.component.curriculum_id)
    _audit(AuditAction.DELETE, requisite, {"required_id": requisite.required_id, "kind": requisite.kind}, None)
    requisite.delete()


# ------------------------------------------------------------------ salas (RF-CAD-015)

ROOM_FIELDS = ("unit_id", "code", "name", "kind", "capacity", "resources", "is_accessible", "is_active")
MAX_RESOURCES = 20


@dataclass(frozen=True, slots=True)
class RoomInput:
    unit_id: uuid.UUID
    code: str
    name: str
    capacity: int
    kind: str = Room.Kind.CLASSROOM
    resources: list[str] = field(default_factory=list)
    is_accessible: bool = False
    is_active: bool = True


def _clean_room(data: RoomInput, room: Room | None) -> dict[str, Any]:
    if room is not None and room.unit_id != data.unit_id:
        raise _invalid("unit_id", "A sala não pode mudar de unidade.")
    if room is None and not unit_offers(data.unit_id):
        raise _invalid("unit_id", "Unidade não encontrada ou sem oferta de ensino.")
    if not 1 <= data.capacity <= MAX_ROOM_CAPACITY:
        raise _invalid("capacity", "Informe a capacidade entre 1 e 5000.")
    if data.kind not in Room.Kind.values:
        raise _invalid("kind", "Tipo inválido.")
    resources = list(dict.fromkeys(r.strip() for r in data.resources if r.strip()))
    if len(resources) > MAX_RESOURCES or any(len(r) > MAX_RESOURCE_LENGTH for r in resources):
        raise _invalid("resources", f"Até {MAX_RESOURCES} recursos, com até 40 caracteres cada.")
    values = {
        "unit_id": data.unit_id,
        "code": _code(data.code, 20),
        "name": _name(data.name),
        "kind": data.kind,
        "capacity": data.capacity,
        "resources": resources,
        "is_accessible": data.is_accessible,
        "is_active": data.is_active,
    }
    taken = Room.objects.filter(unit_id=data.unit_id, code=values["code"])
    if room is not None:
        taken = taken.exclude(id=room.id)
    if taken.exists():
        raise ConflictError("Já existe uma sala com este código na unidade.", code="room_code_conflict")
    return values


def create_room(data: RoomInput, *, actor_id: uuid.UUID) -> Room:
    values = _clean_room(data, None)
    room: Room = Room.objects.create(**values, created_by=actor_id, updated_by=actor_id)
    _audit(AuditAction.CREATE, room, None, _snapshot(room, ROOM_FIELDS), unit_id=room.unit_id)
    return room


@transaction.atomic
def update_room(room_id: uuid.UUID, data: RoomInput, *, actor_id: uuid.UUID) -> Room:
    room: Room | None = Room.objects.select_for_update().filter(id=room_id).first()
    if room is None:
        raise NotFoundError("Sala não encontrada.", code="room_not_found")
    values = _clean_room(data, room)
    before = _snapshot(room, ROOM_FIELDS)
    for name, value in values.items():
        setattr(room, name, value)
    room.updated_by = actor_id
    room.save()
    _audit(AuditAction.UPDATE, room, before, _snapshot(room, ROOM_FIELDS), unit_id=room.unit_id)
    return room


@transaction.atomic
def delete_room(room_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    """Exclusão lógica; recusada se a sala é padrão de turma ou sala de oferta não encerrada."""
    room: Room | None = Room.objects.filter(id=room_id).first()
    if room is None:
        raise NotFoundError("Sala não encontrada.", code="room_not_found")
    from apps.curriculum.class_services import room_in_use

    if room_in_use(room.id):
        raise ConflictError("A sala está em uso por turma ou oferta não encerrada.", code="room_in_use")
    before = _snapshot(room, ROOM_FIELDS)
    room.soft_delete(actor_id)
    _audit(AuditAction.DELETE, room, before, None, unit_id=room.unit_id)
