"""Turmas, turmas-disciplina e atribuição docente (ADR-0014; HU-CAD-007; RN-MAT-001; RN-ACA-006).

- Educação básica: a turma (``ClassGroup``) pertence a uma série ou ano de matriz vigente, e as
  turmas-disciplina (``Section``) são geradas a partir das disciplinas desse nível.
- Educação superior: a turma-disciplina é criada direto da disciplina da matriz, sem turma-base.
- O professor é alocado na turma-disciplina; as alocações vigentes formam o escopo do professor.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Model, Q, QuerySet

from apps.audit.interfaces import AuditAction, compute_changes, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.models import (
    ClassGroup,
    Curriculum,
    CurriculumComponent,
    CurriculumLevel,
    EducationLevel,
    Room,
    Section,
    Shift,
    TeachingAssignment,
)
from apps.institution.interfaces import PeriodInfo, period_info
from apps.people.interfaces import teacher_is_active

MAX_GROUP_CAPACITY = 500
MAX_SECTION_CAPACITY = 1000
MAX_WEEKLY_HOURS = Decimal("60")
_SLUG = re.compile(r"[^A-Z0-9]+")
_CODE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
_CLOSED_PERIOD = "closed"


def _invalid(field_name: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field_name: [message]})


def _snapshot(obj: Model, fields: tuple[str, ...]) -> dict[str, Any]:
    return {name: getattr(obj, name) for name in fields}


def _audit(action: str, obj: Model, unit_id: uuid.UUID, before: Any, after: Any) -> None:
    record(
        action,
        entity_type=obj._meta.label,
        entity_id=obj.pk,
        unit_id=unit_id,
        changes=compute_changes(type(obj), before, after),
    )


def _period(period_id: uuid.UUID, unit_id: uuid.UUID, level: str) -> PeriodInfo:
    info = period_info(period_id)
    if info is None or info.unit_id != unit_id:
        raise _invalid("academic_period_id", "Período letivo não encontrado nesta unidade.")
    if info.education_level != level:
        raise _invalid("academic_period_id", "O período é de outro nível de ensino.", "period_level_mismatch")
    if info.status == _CLOSED_PERIOD:
        raise _invalid("academic_period_id", "O período letivo está encerrado.", "period_closed")
    return info


def _room(room_id: uuid.UUID | None, unit_id: uuid.UUID, capacity: int | None, field_name: str) -> Room | None:
    if room_id is None:
        return None
    room: Room | None = Room.objects.filter(id=room_id, unit_id=unit_id, is_active=True).first()
    if room is None:
        raise _invalid(field_name, "Sala não encontrada ou indisponível nesta unidade.")
    if capacity is not None and capacity > room.capacity:
        raise _invalid(
            "capacity",
            f"A capacidade ({capacity}) excede a da sala {room.code} ({room.capacity}).",
            "capacity_exceeds_room",
        )
    return room


def _offered(curriculum: Curriculum, unit_id: uuid.UUID) -> None:
    if curriculum.status != Curriculum.Status.ACTIVE:
        raise _invalid("level_id", "A matriz não está vigente.", "curriculum_not_active")
    program = curriculum.program
    if not program.is_active or not program.units.filter(unit_id=unit_id).exists():
        raise _invalid("level_id", "O curso não é ofertado nesta unidade.", "program_not_offered")


def _section_code(group_name: str, subject_code: str) -> str:
    prefix = _SLUG.sub("", group_name.upper())[:12] or "T"
    return f"{prefix}-{subject_code}"[:30]


def _check_shift(shift: str) -> None:
    if shift not in Shift.values:
        raise _invalid("shift", "Turno inválido.")


# ------------------------------------------------------------------ turmas (escola)

GROUP_FIELDS = ("name", "shift", "capacity", "default_room_id", "status")


@dataclass(frozen=True, slots=True)
class ClassGroupInput:
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    level_id: uuid.UUID
    name: str
    shift: str
    capacity: int
    default_room_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class ClassGroupUpdate:
    name: str
    shift: str
    capacity: int
    default_room_id: uuid.UUID | None = None


def _clean_group(name: str, shift: str, capacity: int) -> str:
    clean = name.strip()
    if not clean or len(clean) > 40:  # noqa: PLR2004
        raise _invalid("name", "Informe o nome da turma (até 40 caracteres).")
    _check_shift(shift)
    if not 1 <= capacity <= MAX_GROUP_CAPACITY:
        raise _invalid("capacity", f"Informe as vagas entre 1 e {MAX_GROUP_CAPACITY}.")
    return clean


def _name_taken(unit_id: uuid.UUID, period_id: uuid.UUID, name: str, exclude: uuid.UUID | None = None) -> bool:
    qs = ClassGroup.objects.filter(unit_id=unit_id, academic_period_id=period_id, name__iexact=name)
    if exclude:
        qs = qs.exclude(id=exclude)
    return qs.exists()


def get_class_group(group_id: uuid.UUID, *, for_update: bool = False) -> ClassGroup:
    qs = ClassGroup.objects.select_for_update() if for_update else ClassGroup.objects.all()
    group: ClassGroup | None = qs.filter(id=group_id).first()
    if group is None:
        raise NotFoundError("Turma não encontrada.", code="class_group_not_found")
    return group


@transaction.atomic
def create_class_group(data: ClassGroupInput, *, actor_id: uuid.UUID) -> ClassGroup:
    """Cria a turma e gera uma turma-disciplina para cada disciplina do nível (HU-CAD-007)."""
    name = _clean_group(data.name, data.shift, data.capacity)
    _period(data.academic_period_id, data.unit_id, EducationLevel.BASIC)
    level: CurriculumLevel | None = (
        CurriculumLevel.objects.select_related("curriculum__program").filter(id=data.level_id).first()
    )
    if level is None:
        raise _invalid("level_id", "Série ou ano não encontrado.")
    if level.curriculum.program.education_level != EducationLevel.BASIC:
        raise _invalid("level_id", "Turmas-base existem só na educação básica.", "class_group_not_basic")
    _offered(level.curriculum, data.unit_id)
    _room(data.default_room_id, data.unit_id, data.capacity, "default_room_id")
    if _name_taken(data.unit_id, data.academic_period_id, name):
        raise ConflictError("Já existe uma turma com este nome no período.", code="class_group_name_conflict")
    group: ClassGroup = ClassGroup.objects.create(
        unit_id=data.unit_id,
        academic_period_id=data.academic_period_id,
        level=level,
        name=name,
        shift=data.shift,
        capacity=data.capacity,
        default_room_id=data.default_room_id,
        created_by=actor_id,
        updated_by=actor_id,
    )
    components = CurriculumComponent.objects.filter(level=level).select_related("subject")
    for component in components:
        code = _section_code(name, component.subject.code)
        if Section.objects.filter(academic_period_id=data.academic_period_id, code=code).exists():
            code = f"{code[:21]}-{uuid.uuid4().hex[:8].upper()}"
        Section.objects.create(
            unit_id=data.unit_id,
            academic_period_id=data.academic_period_id,
            component=component,
            class_group=group,
            code=code,
            shift=data.shift,
            created_by=actor_id,
            updated_by=actor_id,
        )
    after = {**_snapshot(group, GROUP_FIELDS), "level_id": level.id, "sections": components.count()}
    _audit(AuditAction.CREATE, group, group.unit_id, None, after)
    return group


@transaction.atomic
def update_class_group(group_id: uuid.UUID, data: ClassGroupUpdate, *, actor_id: uuid.UUID) -> ClassGroup:
    group = get_class_group(group_id, for_update=True)
    if group.status == ClassGroup.Status.CLOSED:
        raise ConflictError("A turma está encerrada.", code="class_group_closed")
    name = _clean_group(data.name, data.shift, data.capacity)
    _room(data.default_room_id, group.unit_id, data.capacity, "default_room_id")
    if _name_taken(group.unit_id, group.academic_period_id, name, exclude=group.id):
        raise ConflictError("Já existe uma turma com este nome no período.", code="class_group_name_conflict")
    before = _snapshot(group, GROUP_FIELDS)
    group.name, group.shift, group.capacity, group.default_room_id = (
        name,
        data.shift,
        data.capacity,
        data.default_room_id,
    )
    group.updated_by = actor_id
    group.save()
    group.sections.exclude(status__in=[Section.Status.CLOSED, Section.Status.CANCELLED]).update(shift=data.shift)
    _audit(AuditAction.UPDATE, group, group.unit_id, before, _snapshot(group, GROUP_FIELDS))
    return group


_GROUP_TRANSITIONS = {
    ClassGroup.Status.PLANNED: {ClassGroup.Status.OPEN},
    ClassGroup.Status.OPEN: {ClassGroup.Status.CLOSED, ClassGroup.Status.PLANNED},
    ClassGroup.Status.CLOSED: set(),
}


@transaction.atomic
def set_class_group_status(group_id: uuid.UUID, status: str, *, actor_id: uuid.UUID) -> ClassGroup:
    """Abrir (disponível para matrícula), voltar a planejada ou encerrar; as turmas-disciplina acompanham."""
    group = get_class_group(group_id, for_update=True)
    if status not in _GROUP_TRANSITIONS.get(ClassGroup.Status(group.status), set()):
        raise ConflictError("Mudança de situação não permitida.", code="invalid_status_transition")
    before = group.status
    group.status = status
    group.updated_by = actor_id
    group.save()
    group.sections.exclude(status=Section.Status.CANCELLED).update(status=status)
    record(
        AuditAction.UPDATE,
        entity_type=ClassGroup._meta.label,
        entity_id=group.id,
        unit_id=group.unit_id,
        changes={"status": {"before": before, "after": status}},
    )
    return group


@transaction.atomic
def delete_class_group(group_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    """Exclui turma planejada, com as turmas-disciplina e alocações dela."""
    group = get_class_group(group_id, for_update=True)
    if group.status != ClassGroup.Status.PLANNED:
        raise ConflictError("Só a turma planejada pode ser excluída.", code="class_group_not_planned")
    TeachingAssignment.objects.filter(section__class_group=group).delete()
    for section in group.sections.all():
        section.soft_delete(actor_id)
    _audit(AuditAction.DELETE, group, group.unit_id, _snapshot(group, GROUP_FIELDS), None)
    group.soft_delete(actor_id)


# ------------------------------------------------------------------ turmas-disciplina

SECTION_FIELDS = ("code", "capacity", "shift", "room_id", "status")


@dataclass(frozen=True, slots=True)
class SectionInput:
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    component_id: uuid.UUID
    code: str
    capacity: int
    shift: str
    room_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class SectionUpdate:
    code: str
    shift: str
    capacity: int | None = None
    room_id: uuid.UUID | None = None


def get_section(section_id: uuid.UUID, *, for_update: bool = False) -> Section:
    qs = Section.objects.select_for_update() if for_update else Section.objects.all()
    section: Section | None = qs.filter(id=section_id).first()
    if section is None:
        raise NotFoundError("Turma-disciplina não encontrada.", code="section_not_found")
    return section


def _clean_code(code: str) -> str:
    clean = code.strip().upper()
    if not _CODE.match(clean) or len(clean) > 30:  # noqa: PLR2004
        raise _invalid("code", "Use até 30 letras, números, ponto, barra, hífen ou sublinhado.")
    return clean


def _code_taken(period_id: uuid.UUID, code: str, exclude: uuid.UUID | None = None) -> bool:
    qs = Section.objects.filter(academic_period_id=period_id, code=code)
    if exclude:
        qs = qs.exclude(id=exclude)
    return qs.exists()


@transaction.atomic
def create_section(data: SectionInput, *, actor_id: uuid.UUID) -> Section:
    """Oferta de disciplina no ensino superior (turma-disciplina sem turma-base)."""
    code = _clean_code(data.code)
    _check_shift(data.shift)
    if not 1 <= data.capacity <= MAX_SECTION_CAPACITY:
        raise _invalid("capacity", f"Informe as vagas entre 1 e {MAX_SECTION_CAPACITY}.")
    _period(data.academic_period_id, data.unit_id, EducationLevel.HIGHER)
    component: CurriculumComponent | None = (
        CurriculumComponent.objects.select_related("curriculum__program").filter(id=data.component_id).first()
    )
    if component is None:
        raise _invalid("component_id", "Disciplina da matriz não encontrada.")
    if component.curriculum.program.education_level != EducationLevel.HIGHER:
        raise _invalid(
            "component_id", "Na educação básica, as turmas-disciplina nascem da turma.", "section_not_higher"
        )
    _offered(component.curriculum, data.unit_id)
    _room(data.room_id, data.unit_id, data.capacity, "room_id")
    if _code_taken(data.academic_period_id, code):
        raise ConflictError("Já existe uma turma-disciplina com este código no período.", code="section_code_conflict")
    section: Section = Section.objects.create(
        unit_id=data.unit_id,
        academic_period_id=data.academic_period_id,
        component=component,
        code=code,
        capacity=data.capacity,
        shift=data.shift,
        room_id=data.room_id,
        created_by=actor_id,
        updated_by=actor_id,
    )
    _audit(AuditAction.CREATE, section, section.unit_id, None, _snapshot(section, SECTION_FIELDS))
    return section


@transaction.atomic
def update_section(section_id: uuid.UUID, data: SectionUpdate, *, actor_id: uuid.UUID) -> Section:
    """Código, vagas, turno e sala. Na escola, vagas nulas seguem a turma e o turno é o da turma."""
    section = get_section(section_id, for_update=True)
    if section.status in {Section.Status.CLOSED, Section.Status.CANCELLED}:
        raise ConflictError("A turma-disciplina está encerrada ou cancelada.", code="section_closed")
    code = _clean_code(data.code)
    _check_shift(data.shift)
    if section.class_group_id is None and data.capacity is None:
        raise _invalid("capacity", "Informe as vagas.")
    if data.capacity is not None and not 1 <= data.capacity <= MAX_SECTION_CAPACITY:
        raise _invalid("capacity", f"Informe as vagas entre 1 e {MAX_SECTION_CAPACITY}.")
    _room(data.room_id, section.unit_id, data.capacity, "room_id")
    if _code_taken(section.academic_period_id, code, exclude=section.id):
        raise ConflictError("Já existe uma turma-disciplina com este código no período.", code="section_code_conflict")
    before = _snapshot(section, SECTION_FIELDS)
    section.code, section.capacity, section.room_id = code, data.capacity, data.room_id
    section.shift = section.class_group.shift if section.class_group_id and section.class_group else data.shift
    section.updated_by = actor_id
    section.save()
    _audit(AuditAction.UPDATE, section, section.unit_id, before, _snapshot(section, SECTION_FIELDS))
    return section


_SECTION_TRANSITIONS = {
    Section.Status.PLANNED: {Section.Status.OPEN, Section.Status.CANCELLED},
    Section.Status.OPEN: {Section.Status.CLOSED, Section.Status.CANCELLED, Section.Status.PLANNED},
    Section.Status.CLOSED: set(),
    Section.Status.CANCELLED: set(),
}


@transaction.atomic
def set_section_status(section_id: uuid.UUID, status: str, *, actor_id: uuid.UUID) -> Section:
    """Na escola, só o cancelamento é individual; as demais mudanças seguem a turma."""
    section = get_section(section_id, for_update=True)
    if section.class_group_id and status != Section.Status.CANCELLED:
        raise ConflictError("A situação segue a da turma.", code="section_follows_group")
    if status not in _SECTION_TRANSITIONS.get(Section.Status(section.status), set()):
        raise ConflictError("Mudança de situação não permitida.", code="invalid_status_transition")
    before = section.status
    section.status = status
    section.updated_by = actor_id
    section.save()
    record(
        AuditAction.UPDATE,
        entity_type=Section._meta.label,
        entity_id=section.id,
        unit_id=section.unit_id,
        changes={"status": {"before": before, "after": status}},
    )
    return section


@transaction.atomic
def delete_section(section_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    """Exclui oferta planejada do superior sem professor; na escola, cancele ou exclua a turma."""
    section = get_section(section_id, for_update=True)
    if section.class_group_id:
        raise ConflictError("Turma-disciplina da escola sai com a turma.", code="section_follows_group")
    if section.status != Section.Status.PLANNED:
        raise ConflictError("Só a oferta planejada pode ser excluída.", code="section_not_planned")
    if section.teaching_assignments.exists():
        raise ConflictError("Remova os professores antes de excluir.", code="section_has_teachers")
    _audit(AuditAction.DELETE, section, section.unit_id, _snapshot(section, SECTION_FIELDS), None)
    section.soft_delete(actor_id)


# ------------------------------------------------------------------ atribuição docente

ASSIGNMENT_FIELDS = ("teacher_id", "role", "valid_from", "valid_until", "weekly_hours")


@dataclass(frozen=True, slots=True)
class AssignmentInput:
    teacher_id: uuid.UUID
    role: str = TeachingAssignment.Role.LEAD
    valid_from: date | None = None
    valid_until: date | None = None
    weekly_hours: Decimal | None = None


def _overlapping(qs: QuerySet[TeachingAssignment], start: date, end: date | None) -> QuerySet[TeachingAssignment]:
    qs = qs.filter(Q(valid_until__isnull=True) | Q(valid_until__gte=start))
    return qs if end is None else qs.filter(valid_from__lte=end)


def _clean_assignment(section: Section, data: AssignmentInput, current: TeachingAssignment | None) -> dict[str, Any]:
    if data.role not in TeachingAssignment.Role.values:
        raise _invalid("role", "Papel inválido.")
    if not teacher_is_active(data.teacher_id):
        raise _invalid("teacher_id", "Professor não encontrado ou inativo.", "teacher_inactive")
    info = period_info(section.academic_period_id)
    if info is None:  # pragma: no cover - período removido
        raise _invalid("valid_from", "Período letivo não encontrado.")
    start = data.valid_from or info.start_date
    end = data.valid_until
    if start < info.start_date or start > info.end_date or (end is not None and end > info.end_date):
        raise _invalid("valid_from", "As datas devem estar dentro do período letivo.", "assignment_outside_period")
    if end is not None and end < start:
        raise _invalid("valid_until", "O fim deve ser igual ou posterior ao início.")
    if data.weekly_hours is not None and not Decimal("0") < data.weekly_hours <= MAX_WEEKLY_HOURS:
        raise _invalid("weekly_hours", "Informe as horas semanais (0 a 60).")
    others = section.teaching_assignments.all()
    if current is not None:
        others = others.exclude(id=current.id)
    if _overlapping(others.filter(teacher_id=data.teacher_id), start, end).exists():
        raise ConflictError(
            "O professor já está alocado nesta turma-disciplina no período.", code="assignment_conflict"
        )
    if data.role == TeachingAssignment.Role.LEAD and _overlapping(others.filter(role="lead"), start, end).exists():
        raise ConflictError(
            "Já há professor titular no intervalo. Encerre a alocação anterior ou use substituto.", code="lead_overlap"
        )
    return {
        "teacher_id": data.teacher_id,
        "role": data.role,
        "valid_from": start,
        "valid_until": end,
        "weekly_hours": data.weekly_hours,
    }


def _open_section(section_id: uuid.UUID) -> Section:
    section = get_section(section_id, for_update=True)
    if section.status in {Section.Status.CLOSED, Section.Status.CANCELLED}:
        raise ConflictError("A turma-disciplina está encerrada ou cancelada.", code="section_closed")
    return section


def get_assignment(assignment_id: uuid.UUID) -> TeachingAssignment:
    assignment: TeachingAssignment | None = (
        TeachingAssignment.objects.select_related("section").filter(id=assignment_id).first()
    )
    if assignment is None:
        raise NotFoundError("Alocação não encontrada.", code="assignment_not_found")
    return assignment


@transaction.atomic
def assign_teacher(section_id: uuid.UUID, data: AssignmentInput, *, actor_id: uuid.UUID) -> TeachingAssignment:
    """Aloca professor na turma-disciplina; um titular por vez (RN-ACA-006 usa estas alocações)."""
    section = _open_section(section_id)
    values = _clean_assignment(section, data, None)
    assignment: TeachingAssignment = TeachingAssignment.objects.create(
        section=section, **values, created_by=actor_id, updated_by=actor_id
    )
    _audit(AuditAction.CREATE, assignment, section.unit_id, None, _snapshot(assignment, ASSIGNMENT_FIELDS))
    return assignment


@transaction.atomic
def update_assignment(assignment_id: uuid.UUID, data: AssignmentInput, *, actor_id: uuid.UUID) -> TeachingAssignment:
    assignment = get_assignment(assignment_id)
    section = _open_section(assignment.section_id)
    values = _clean_assignment(section, data, assignment)
    before = _snapshot(assignment, ASSIGNMENT_FIELDS)
    for name, value in values.items():
        setattr(assignment, name, value)
    assignment.updated_by = actor_id
    assignment.save()
    _audit(AuditAction.UPDATE, assignment, section.unit_id, before, _snapshot(assignment, ASSIGNMENT_FIELDS))
    return assignment


@transaction.atomic
def delete_assignment(assignment_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    """Remove alocação lançada por engano. Para encerrar, informe o fim da alocação."""
    assignment = get_assignment(assignment_id)
    _open_section(assignment.section_id)
    _audit(AuditAction.DELETE, assignment, assignment.section.unit_id, _snapshot(assignment, ASSIGNMENT_FIELDS), None)
    assignment.delete()


def teacher_sections(teacher_id: uuid.UUID, on: date) -> QuerySet[Section]:
    """Turmas-disciplina do professor com alocação vigente na data (escopo do professor, RN-ACA-006)."""
    current = _overlapping(TeachingAssignment.objects.filter(teacher_id=teacher_id), on, on)
    return Section.objects.filter(id__in=current.values("section_id")).exclude(status=Section.Status.CANCELLED)


def room_in_use(room_id: uuid.UUID) -> bool:
    """A sala é padrão de turma ou sala de oferta não encerrada?"""
    active_groups = ClassGroup.objects.filter(default_room_id=room_id).exclude(status=ClassGroup.Status.CLOSED)
    active_sections = Section.objects.filter(room_id=room_id).exclude(
        status__in=[Section.Status.CLOSED, Section.Status.CANCELLED]
    )
    return active_groups.exists() or active_sections.exists()
