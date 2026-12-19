"""Regras do núcleo: unidades, períodos letivos, etapas, calendário, parâmetros e RA.

Requisitos: RF-NUC-001 a 007, RN-NUC-001 a 004. Toda alteração é auditada com as diferenças.
"""

from __future__ import annotations

import re
import uuid
import zoneinfo
from dataclasses import dataclass
from datetime import date
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import F, Model, Q

from apps.audit.interfaces import AuditAction, compute_changes, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.core.validators import is_valid_cnpj, normalize_cnpj
from apps.institution.models import (
    AcademicPeriod,
    CalendarEvent,
    EducationLevel,
    GradingPeriod,
    ParameterValue,
    RegistrationSequence,
    Unit,
)
from apps.institution.parameters import get_definition
from apps.institution.selectors import resolve_parameter

_UNIT_CODE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,19}$")
_DIGITS = re.compile(r"\D")
_UF = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
    "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
}  # fmt: skip
MIN_REOPEN_REASON = 10


def _snapshot(obj: Model, fields: tuple[str, ...]) -> dict[str, Any]:
    return {name: getattr(obj, name) for name in fields}


def _audit(
    action: str, obj: Model, unit_id: uuid.UUID | None, before: dict[str, Any] | None, after: dict[str, Any] | None,
    *, reason: str = "",
) -> None:  # fmt: skip
    record(
        action,
        entity_type=obj._meta.label,
        entity_id=obj.pk,
        unit_id=unit_id,
        changes=compute_changes(type(obj), before, after),
        reason=reason,
    )


def _invalid(field_name: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field_name: [message]})


# ------------------------------------------------------------------ unidades (RF-NUC-001, HU-NUC-001)

UNIT_FIELDS = (
    "code", "name", "kind", "offers_basic", "offers_higher", "parent_id", "cnpj", "inep_code", "emec_code",
    "timezone", "postal_code", "street", "number", "complement", "district", "city_ibge_code", "city_name",
    "state", "phone", "email", "is_active",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class UnitInput:
    code: str
    name: str
    kind: str
    offers_basic: bool = False
    offers_higher: bool = False
    parent_id: uuid.UUID | None = None
    cnpj: str = ""
    inep_code: str = ""
    emec_code: str = ""
    timezone: str = "America/Sao_Paulo"
    postal_code: str = ""
    street: str = ""
    number: str = ""
    complement: str = ""
    district: str = ""
    city_ibge_code: str = ""
    city_name: str = ""
    state: str = ""
    phone: str = ""
    email: str = ""
    is_active: bool = True


def _clean_unit(data: UnitInput, unit: Unit | None) -> dict[str, Any]:
    values = {name: getattr(data, name) for name in UNIT_FIELDS}
    values["code"] = data.code.strip().upper()
    values["name"] = data.name.strip()
    if not _UNIT_CODE.match(values["code"]):
        raise _invalid("code", "Use até 20 letras, números, hífen ou sublinhado.")
    if not values["name"]:
        raise _invalid("name", "Informe o nome.")
    if data.kind not in Unit.Kind.values:
        raise _invalid("kind", "Tipo inválido.")
    if data.kind != Unit.Kind.ADMINISTRATIVE and not (data.offers_basic or data.offers_higher):
        raise _invalid("offers_basic", "Informe ao menos um nível de ensino.", "unit_level_required")
    values.update(_clean_unit_codes(data))
    try:
        zoneinfo.ZoneInfo(data.timezone)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        raise _invalid("timezone", "Fuso horário inválido.") from None
    if data.parent_id is not None:
        _check_parent(data.parent_id, unit)
    if unit is not None:
        for level, flag in ((EducationLevel.BASIC, data.offers_basic), (EducationLevel.HIGHER, data.offers_higher)):
            if not flag and AcademicPeriod.objects.filter(unit=unit, education_level=level).exists():
                raise _invalid(
                    "offers_basic" if level == EducationLevel.BASIC else "offers_higher",
                    "A unidade possui períodos letivos deste nível.",
                    "unit_level_in_use",
                )
    return values


def _clean_unit_codes(data: UnitInput) -> dict[str, str]:
    """CNPJ, CEP, INEP, IBGE e UF normalizados e validados."""
    values: dict[str, str] = {}
    if data.cnpj:
        values["cnpj"] = normalize_cnpj(data.cnpj)
        if not is_valid_cnpj(values["cnpj"]):
            raise _invalid("cnpj", "CNPJ inválido.")
    for name, size in (("postal_code", 8), ("inep_code", 8), ("city_ibge_code", 7)):
        raw = getattr(data, name)
        if raw:
            digits = _DIGITS.sub("", raw)
            if len(digits) != size:
                raise _invalid(name, f"Informe {size} dígitos.")
            values[name] = digits
    if data.state:
        values["state"] = data.state.upper()
        if values["state"] not in _UF:
            raise _invalid("state", "UF inválida.")
    return values


def _check_parent(parent_id: uuid.UUID, unit: Unit | None) -> None:
    parent: Unit | None = Unit.objects.filter(id=parent_id).first()
    if parent is None:
        raise _invalid("parent_id", "Unidade vinculadora não encontrada.")
    if unit is None:
        return
    ancestor: Unit | None = parent
    while ancestor is not None:
        if ancestor.id == unit.id:
            raise _invalid("parent_id", "Vínculo circular entre unidades.", "unit_parent_cycle")
        ancestor = ancestor.parent


def _unit_code_taken(code: str, exclude: uuid.UUID | None = None) -> bool:
    return Unit.objects.filter(code=code).exclude(id=exclude).exists()


@transaction.atomic
def create_unit(data: UnitInput, *, actor_id: uuid.UUID) -> Unit:
    """Cadastra unidade (HU-NUC-001)."""
    values = _clean_unit(data, None)
    if _unit_code_taken(values["code"]):
        raise ConflictError("Já existe uma unidade com este código.", code="unit_code_conflict")
    unit: Unit = Unit.objects.create(**values, created_by=actor_id, updated_by=actor_id)
    _audit(AuditAction.CREATE, unit, unit.id, None, _snapshot(unit, UNIT_FIELDS))
    return unit


@transaction.atomic
def update_unit(unit_id: uuid.UUID, data: UnitInput, *, actor_id: uuid.UUID) -> Unit:
    """Altera unidade. Desativar (``is_active=False``) preserva o histórico; não há exclusão."""
    unit: Unit | None = Unit.objects.select_for_update().filter(id=unit_id).first()
    if unit is None:
        raise NotFoundError("Unidade não encontrada.", code="unit_not_found")
    values = _clean_unit(data, unit)
    if _unit_code_taken(values["code"], exclude=unit.id):
        raise ConflictError("Já existe uma unidade com este código.", code="unit_code_conflict")
    before = _snapshot(unit, UNIT_FIELDS)
    for name, value in values.items():
        setattr(unit, name, value)
    unit.updated_by = actor_id
    unit.save()
    _audit(AuditAction.UPDATE, unit, unit.id, before, _snapshot(unit, UNIT_FIELDS))
    return unit


# ------------------------------------------------------------------ períodos letivos (RF-NUC-002, RN-NUC-001/004)

PERIOD_FIELDS = (
    "unit_id", "education_level", "kind", "name", "year", "sequence", "start_date", "end_date", "status",
    "school_weekdays",
)  # fmt: skip
DEFAULT_WEEKDAYS = (1, 2, 3, 4, 5)
ISO_WEEKDAYS = frozenset(range(1, 8))


@dataclass(frozen=True, slots=True)
class PeriodInput:
    unit_id: uuid.UUID
    education_level: str
    kind: str
    name: str
    year: int
    start_date: date
    end_date: date
    sequence: int = 1
    school_weekdays: tuple[int, ...] = DEFAULT_WEEKDAYS


def _lock_unit(unit_id: uuid.UUID) -> Unit:
    """Bloqueia a unidade: serializa criações e alterações de períodos (RN-NUC-001)."""
    unit: Unit | None = Unit.objects.select_for_update().filter(id=unit_id).first()
    if unit is None:
        raise NotFoundError("Unidade não encontrada.", code="unit_not_found")
    return unit


def _clean_period(data: PeriodInput, unit: Unit, period: AcademicPeriod | None) -> dict[str, Any]:
    if data.education_level not in EducationLevel.values:
        raise _invalid("education_level", "Nível de ensino inválido.")
    if not unit.offers(data.education_level):
        raise _invalid("education_level", "A unidade não oferta este nível de ensino.", "unit_level_not_offered")
    if data.kind not in AcademicPeriod.Kind.values:
        raise _invalid("kind", "Periodicidade inválida.")
    name = data.name.strip()
    if not name:
        raise _invalid("name", "Informe o nome.")
    if data.end_date <= data.start_date:
        raise _invalid("end_date", "O fim deve ser posterior ao início.", "invalid_period_dates")
    weekdays = sorted(set(data.school_weekdays))
    if not weekdays or not set(weekdays) <= ISO_WEEKDAYS:
        raise _invalid("school_weekdays", "Informe os dias da semana letivos (1=segunda ... 7=domingo).")
    overlap = AcademicPeriod.objects.filter(
        unit=unit,
        education_level=data.education_level,
        start_date__lte=data.end_date,
        end_date__gte=data.start_date,
    )
    if period is not None:
        overlap = overlap.exclude(id=period.id)
        outside = period.grading_periods.filter(Q(start_date__lt=data.start_date) | Q(end_date__gt=data.end_date))
        if outside.exists():
            raise _invalid("end_date", "Há etapas fora das novas datas do período.", "grading_period_outside")
    if overlap.exists():
        raise ConflictError(
            "Já existe período deste nível com datas sobrepostas nesta unidade.",
            code="period_overlap",
            errors={"start_date": [str(p) for p in overlap.values_list("name", flat=True)]},
        )
    duplicate = AcademicPeriod.objects.filter(
        unit=unit, education_level=data.education_level, year=data.year, sequence=data.sequence
    )
    if period is not None:
        duplicate = duplicate.exclude(id=period.id)
    if duplicate.exists():
        raise ConflictError("Já existe período com este ano e sequência.", code="period_sequence_conflict")
    return {
        "unit_id": unit.id,
        "education_level": data.education_level,
        "kind": data.kind,
        "name": name,
        "year": data.year,
        "sequence": data.sequence,
        "start_date": data.start_date,
        "end_date": data.end_date,
        "school_weekdays": weekdays,
    }


@transaction.atomic
def create_period(data: PeriodInput, *, actor_id: uuid.UUID) -> AcademicPeriod:
    """Cadastra período letivo planejado (HU-NUC-002)."""
    unit = _lock_unit(data.unit_id)
    values = _clean_period(data, unit, None)
    period = AcademicPeriod.objects.create(**values, created_by=actor_id, updated_by=actor_id)
    _audit(AuditAction.CREATE, period, unit.id, None, _snapshot(period, PERIOD_FIELDS))
    return period


def _locked_period(period_id: uuid.UUID) -> AcademicPeriod:
    period = AcademicPeriod.objects.filter(id=period_id).first()
    if period is None:
        raise NotFoundError("Período letivo não encontrado.", code="period_not_found")
    _lock_unit(period.unit_id)
    return AcademicPeriod.objects.select_for_update().get(id=period_id)


def _assert_not_closed(period: AcademicPeriod) -> None:
    if period.status == AcademicPeriod.Status.CLOSED:
        raise DomainError("Período encerrado não aceita alterações. Reabra-o antes.", code="period_closed")


@transaction.atomic
def update_period(period_id: uuid.UUID, data: PeriodInput, *, actor_id: uuid.UUID) -> AcademicPeriod:
    """Altera período não encerrado. Unidade e nível de ensino não mudam após o cadastro."""
    period = _locked_period(period_id)
    _assert_not_closed(period)
    if data.unit_id != period.unit_id or data.education_level != period.education_level:
        raise _invalid("unit_id", "Unidade e nível de ensino não podem ser alterados.", "period_immutable_fields")
    values = _clean_period(data, period.unit, period)
    before = _snapshot(period, PERIOD_FIELDS)
    for name, value in values.items():
        setattr(period, name, value)
    period.updated_by = actor_id
    period.save()
    _audit(AuditAction.UPDATE, period, period.unit_id, before, _snapshot(period, PERIOD_FIELDS))
    return period


_TRANSITIONS = {
    (AcademicPeriod.Status.PLANNED, AcademicPeriod.Status.IN_PROGRESS),
    (AcademicPeriod.Status.IN_PROGRESS, AcademicPeriod.Status.CLOSED),
    (AcademicPeriod.Status.CLOSED, AcademicPeriod.Status.IN_PROGRESS),  # reabertura (RN-NUC-004)
}


def is_reopen(period: AcademicPeriod, target: str) -> bool:
    return period.status == AcademicPeriod.Status.CLOSED and target == AcademicPeriod.Status.IN_PROGRESS


@transaction.atomic
def change_period_status(
    period_id: uuid.UUID, target: str, *, reason: str = "", can_reopen: bool, actor_id: uuid.UUID
) -> AcademicPeriod:
    """Inicia, encerra ou reabre o período (RN-NUC-001, RN-NUC-004).

    A reabertura exige a permissão ``institution.period.reopen`` (``can_reopen``) e justificativa,
    registrada na auditoria.
    """
    period = _locked_period(period_id)
    if (period.status, target) not in _TRANSITIONS:
        raise DomainError("Transição de situação não permitida.", code="invalid_period_transition")
    reason = reason.strip()
    if is_reopen(period, target):
        if not can_reopen:
            raise DomainError("Somente a Direção pode reabrir o período.", code="period_reopen_forbidden")
        if len(reason) < MIN_REOPEN_REASON:
            raise _invalid("reason", f"Informe a justificativa (mínimo {MIN_REOPEN_REASON} caracteres).")
    if target == AcademicPeriod.Status.IN_PROGRESS:
        running = AcademicPeriod.objects.filter(
            unit_id=period.unit_id, education_level=period.education_level, status=AcademicPeriod.Status.IN_PROGRESS
        ).exclude(id=period.id)
        if running.exists():
            raise ConflictError(
                "Já há um período em andamento nesta unidade e nível.", code="period_already_in_progress"
            )
    before = _snapshot(period, ("status",))
    period.status = target
    period.updated_by = actor_id
    try:
        with transaction.atomic():
            period.save(update_fields=["status", "updated_by", "updated_at"])
    except IntegrityError:  # pragma: no cover (corrida coberta pelo bloqueio da unidade)
        raise ConflictError(
            "Já há um período em andamento nesta unidade e nível.", code="period_already_in_progress"
        ) from None
    _audit(AuditAction.UPDATE, period, period.unit_id, before, _snapshot(period, ("status",)), reason=reason)
    return period


# ------------------------------------------------------------------ etapas avaliativas (RF-NUC-003)

GRADING_FIELDS = (
    "sequence", "name", "start_date", "end_date", "entry_deadline", "status", "is_final_assessment",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class GradingPeriodInput:
    sequence: int
    name: str
    start_date: date
    end_date: date
    entry_deadline: date
    is_final_assessment: bool = False
    status: str = GradingPeriod.Status.OPEN


def _clean_grading(data: GradingPeriodInput, period: AcademicPeriod, current: GradingPeriod | None) -> dict[str, Any]:
    name = data.name.strip()
    if not name:
        raise _invalid("name", "Informe o nome.")
    if data.status not in GradingPeriod.Status.values:
        raise _invalid("status", "Situação inválida.")
    if data.end_date < data.start_date:
        raise _invalid("end_date", "O fim deve ser igual ou posterior ao início.")
    if data.start_date < period.start_date or data.end_date > period.end_date:
        raise _invalid("end_date", "A etapa deve estar dentro do período letivo.", "grading_period_outside")
    if data.entry_deadline < data.end_date:
        raise _invalid("entry_deadline", "O prazo de lançamento não pode ser anterior ao fim da etapa.")
    siblings = period.grading_periods.all()
    if current is not None:
        siblings = siblings.exclude(id=current.id)
    if siblings.filter(sequence=data.sequence).exists():
        raise ConflictError("Já existe etapa com esta ordem.", code="grading_period_sequence_conflict")
    if not data.is_final_assessment:
        overlap = siblings.filter(
            is_final_assessment=False, start_date__lte=data.end_date, end_date__gte=data.start_date
        )
        if overlap.exists():
            raise ConflictError("Etapas regulares não podem se sobrepor.", code="grading_period_overlap")
    return {
        "sequence": data.sequence,
        "name": name,
        "start_date": data.start_date,
        "end_date": data.end_date,
        "entry_deadline": data.entry_deadline,
        "status": data.status,
        "is_final_assessment": data.is_final_assessment,
    }


@transaction.atomic
def create_grading_period(period_id: uuid.UUID, data: GradingPeriodInput, *, actor_id: uuid.UUID) -> GradingPeriod:
    """Cadastra etapa dentro do período (HU-NUC-002)."""
    period = _locked_period(period_id)
    _assert_not_closed(period)
    values = _clean_grading(data, period, None)
    grading = GradingPeriod.objects.create(academic_period=period, **values, created_by=actor_id, updated_by=actor_id)
    _audit(AuditAction.CREATE, grading, period.unit_id, None, _snapshot(grading, GRADING_FIELDS))
    return grading


def _locked_grading(grading_id: uuid.UUID) -> tuple[GradingPeriod, AcademicPeriod]:
    grading = GradingPeriod.objects.filter(id=grading_id).first()
    if grading is None:
        raise NotFoundError("Etapa não encontrada.", code="grading_period_not_found")
    period = _locked_period(grading.academic_period_id)
    _assert_not_closed(period)
    return GradingPeriod.objects.select_for_update().get(id=grading_id), period


@transaction.atomic
def update_grading_period(grading_id: uuid.UUID, data: GradingPeriodInput, *, actor_id: uuid.UUID) -> GradingPeriod:
    grading, period = _locked_grading(grading_id)
    values = _clean_grading(data, period, grading)
    before = _snapshot(grading, GRADING_FIELDS)
    for name, value in values.items():
        setattr(grading, name, value)
    grading.updated_by = actor_id
    grading.save()
    _audit(AuditAction.UPDATE, grading, period.unit_id, before, _snapshot(grading, GRADING_FIELDS))
    return grading


@transaction.atomic
def delete_grading_period(grading_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    grading, period = _locked_grading(grading_id)
    before = _snapshot(grading, GRADING_FIELDS)
    _audit(AuditAction.DELETE, grading, period.unit_id, before, None)
    grading.delete()


# ------------------------------------------------------------------ calendário (RF-NUC-004, HU-NUC-003)

EVENT_FIELDS = (
    "unit_id", "academic_period_id", "kind", "title", "description", "start_date", "end_date",
    "suspends_classes", "counts_as_school_day", "is_public",
)  # fmt: skip
SUSPENDING_KINDS = frozenset({CalendarEvent.Kind.HOLIDAY, CalendarEvent.Kind.RECESS, CalendarEvent.Kind.NON_SCHOOL_DAY})


@dataclass(frozen=True, slots=True)
class EventInput:
    unit_id: uuid.UUID
    kind: str
    title: str
    start_date: date
    end_date: date
    academic_period_id: uuid.UUID | None = None
    description: str = ""
    is_public: bool = True


def _clean_event(data: EventInput) -> dict[str, Any]:
    if not Unit.objects.filter(id=data.unit_id).exists():
        raise NotFoundError("Unidade não encontrada.", code="unit_not_found")
    if data.kind not in CalendarEvent.Kind.values:
        raise _invalid("kind", "Tipo de evento inválido.")
    title = data.title.strip()
    if not title:
        raise _invalid("title", "Informe o título.")
    if data.end_date < data.start_date:
        raise _invalid("end_date", "O fim deve ser igual ou posterior ao início.")
    if data.academic_period_id is not None:
        period = AcademicPeriod.objects.filter(id=data.academic_period_id).first()
        if period is None or period.unit_id != data.unit_id:
            raise _invalid("academic_period_id", "Período letivo não pertence à unidade.")
        _assert_not_closed(period)
    return {
        "unit_id": data.unit_id,
        "academic_period_id": data.academic_period_id,
        "kind": data.kind,
        "title": title,
        "description": data.description.strip(),
        "start_date": data.start_date,
        "end_date": data.end_date,
        # Os efeitos no cômputo de dias letivos decorrem do tipo (RN-NUC-002).
        "suspends_classes": data.kind in SUSPENDING_KINDS,
        "counts_as_school_day": data.kind == CalendarEvent.Kind.EXTRA_SCHOOL_DAY,
        "is_public": data.is_public,
    }


def _assert_event_periods_open(event: CalendarEvent) -> None:
    """Eventos que alteram dias letivos não mudam o cômputo de períodos encerrados (RN-NUC-004)."""
    if not (event.suspends_classes or event.counts_as_school_day):
        return
    closed = AcademicPeriod.objects.filter(
        unit_id=event.unit_id,
        status=AcademicPeriod.Status.CLOSED,
        start_date__lte=event.end_date,
        end_date__gte=event.start_date,
    )
    if event.academic_period_id is not None:
        closed = closed.filter(id=event.academic_period_id)
    if closed.exists():
        raise DomainError("O evento altera dias letivos de período encerrado. Reabra-o antes.", code="period_closed")


@transaction.atomic
def create_event(data: EventInput, *, actor_id: uuid.UUID) -> CalendarEvent:
    values = _clean_event(data)
    event = CalendarEvent(**values, created_by=actor_id, updated_by=actor_id)
    _assert_event_periods_open(event)
    event.save()
    _audit(AuditAction.CREATE, event, event.unit_id, None, _snapshot(event, EVENT_FIELDS))
    return event


def _event(event_id: uuid.UUID) -> CalendarEvent:
    event = CalendarEvent.objects.select_for_update().filter(id=event_id).first()
    if event is None:
        raise NotFoundError("Evento não encontrado.", code="event_not_found")
    return event


@transaction.atomic
def update_event(event_id: uuid.UUID, data: EventInput, *, actor_id: uuid.UUID) -> CalendarEvent:
    event = _event(event_id)
    _assert_event_periods_open(event)
    values = _clean_event(data)
    before = _snapshot(event, EVENT_FIELDS)
    for name, value in values.items():
        setattr(event, name, value)
    _assert_event_periods_open(event)
    event.updated_by = actor_id
    event.save()
    _audit(AuditAction.UPDATE, event, event.unit_id, before, _snapshot(event, EVENT_FIELDS))
    return event


@transaction.atomic
def delete_event(event_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    event = _event(event_id)
    _assert_event_periods_open(event)
    _audit(AuditAction.DELETE, event, event.unit_id, _snapshot(event, EVENT_FIELDS), None)
    event.delete()


# ------------------------------------------------------------------ parâmetros (RF-NUC-006, HU-NUC-004)


def _param_scope(unit_id: uuid.UUID | None) -> Q:
    return Q(unit__isnull=True) if unit_id is None else Q(unit_id=unit_id)


@transaction.atomic
def set_parameter(code: str, value: Any, *, unit_id: uuid.UUID | None, actor_id: uuid.UUID) -> ParameterValue:
    """Define o valor do parâmetro na instituição (``unit_id=None``) ou na unidade."""
    definition = get_definition(code)
    if unit_id is not None:
        if not definition.unit_scope:
            raise _invalid("unit_id", "Este parâmetro vale apenas para toda a instituição.", "parameter_scope")
        if not Unit.objects.filter(id=unit_id).exists():
            raise NotFoundError("Unidade não encontrada.", code="unit_not_found")
    stored = definition.to_json(definition.clean(value))
    row = ParameterValue.objects.select_for_update().filter(_param_scope(unit_id), code=code).first()
    before = {"value": row.value} if row is not None else None
    if row is None:
        row = ParameterValue.objects.create(
            code=code, unit_id=unit_id, value=stored, created_by=actor_id, updated_by=actor_id
        )
        action = AuditAction.CREATE
    else:
        row.value = stored
        row.updated_by = actor_id
        row.save(update_fields=["value", "updated_by", "updated_at"])
        action = AuditAction.UPDATE
    record(
        action,
        entity_type=ParameterValue._meta.label,
        entity_id=row.id,
        unit_id=unit_id,
        changes={"code": code, **compute_changes(ParameterValue, before, {"value": stored})},
    )
    return row


@transaction.atomic
def clear_parameter(code: str, *, unit_id: uuid.UUID | None, actor_id: uuid.UUID) -> None:
    """Remove o valor sobrescrito: volta a valer o da instituição ou o padrão."""
    get_definition(code)
    row = ParameterValue.objects.select_for_update().filter(_param_scope(unit_id), code=code).first()
    if row is None:
        return
    record(
        AuditAction.DELETE,
        entity_type=ParameterValue._meta.label,
        entity_id=row.id,
        unit_id=unit_id,
        changes={"code": code, **compute_changes(ParameterValue, {"value": row.value}, None)},
    )
    row.delete()


# ------------------------------------------------------------------ numeração de RA (RF-NUC-007)


@transaction.atomic
def next_registration_number(unit_id: uuid.UUID, year: int) -> str:
    """Próximo RA da unidade no ano, sem duplicidade sob concorrência (``SELECT ... FOR UPDATE``)."""
    unit: Unit | None = Unit.objects.filter(id=unit_id).first()
    if unit is None:
        raise NotFoundError("Unidade não encontrada.", code="unit_not_found")
    RegistrationSequence.objects.get_or_create(unit_id=unit_id, year=year)
    sequence = RegistrationSequence.objects.select_for_update().get(unit_id=unit_id, year=year)
    value = sequence.next_value
    RegistrationSequence.objects.filter(pk=sequence.pk).update(next_value=F("next_value") + 1)
    mask = str(resolve_parameter("registration.number_mask", unit_id))
    return mask.format(year=year, unit_code=unit.code, seq=value)
