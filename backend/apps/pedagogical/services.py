"""Registro, análise, comunicação e ciência das ocorrências (RF-EAD-002, ADR-0054)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, time, timedelta
from typing import ClassVar

from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.enrollment.interfaces import student_enrollments
from apps.institution.interfaces import resolve_parameter, units_periods
from apps.pedagogical.models import Occurrence, OccurrenceAcknowledgement, OccurrenceType
from apps.people.interfaces import student_info

Status = Occurrence.Status
Measure = Occurrence.Measure
Channel = OccurrenceAcknowledgement.Channel
MIN_TEXT = 10


@dataclass(frozen=True, kw_only=True)
class OccurrencePublished(DomainEvent):
    event_type: ClassVar[str] = "OccurrencePublished"
    aggregate_type: ClassVar[str] = "pedagogical.Occurrence"
    student_id: uuid.UUID
    requires_acknowledgement: bool


@dataclass(frozen=True, kw_only=True)
class OccurrenceCancelled(DomainEvent):
    event_type: ClassVar[str] = "OccurrenceCancelled"
    aggregate_type: ClassVar[str] = "pedagogical.Occurrence"
    student_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class OccurrenceInput:
    type_id: uuid.UUID
    occurred_on: date
    description: str
    occurred_at_time: time | None = None


@dataclass(frozen=True, slots=True)
class PublishInput:
    measure: str
    family_message: str
    requires_acknowledgement: bool = True
    suspension_start: date | None = None
    suspension_end: date | None = None


@dataclass(frozen=True, slots=True)
class Place:
    """Onde o aluno estuda. Sem matrícula, só a unidade do cadastro."""

    unit_id: uuid.UUID
    class_group_id: uuid.UUID | None = None
    enrollment_id: uuid.UUID | None = None


def _invalid(field: str, message: str) -> DomainError:
    return DomainError(message, code="validation_error", errors={field: [message]})


def _text(field: str, value: str, message: str) -> str:
    value = value.strip()
    if len(value) < MIN_TEXT:
        raise _invalid(field, message)
    return value


def _audit(action: str, item: Occurrence, *, old: str | None = None) -> None:
    """A trilha guarda só o passo: relato, texto e motivo são dados restritos."""
    changes = {"status": {"from": old, "to": item.status}} if old and old != item.status else None
    record(action, entity_type=item._meta.label, entity_id=item.id, changes=changes, unit_id=item.unit_id)


# ------------------------------------------------------------------ tipos


def save_type(type_id: uuid.UUID | None, *, name: str, severity: str, is_active: bool) -> OccurrenceType:
    item = OccurrenceType.objects.filter(id=type_id).first() if type_id else OccurrenceType()
    if item is None:
        raise NotFoundError("Tipo não encontrado.", code="occurrence_type_not_found")
    before = {"name": item.name, "severity": item.severity, "is_active": item.is_active} if type_id else None
    item.name, item.severity, item.is_active = name.strip(), severity, is_active
    try:
        with transaction.atomic():
            item.save()
            after = {"name": item.name, "severity": item.severity, "is_active": item.is_active}
            changes = {k: {"from": before[k], "to": v} for k, v in after.items() if before[k] != v} if before else None
            record(
                AuditAction.UPDATE if type_id else AuditAction.CREATE,
                entity_type=item._meta.label, entity_id=item.id, changes=changes,
            )  # fmt: skip
    except IntegrityError as exc:
        raise _invalid("name", "Já existe um tipo com este nome.") from exc
    return item


# ------------------------------------------------------------------ registro


def get_occurrence(occurrence_id: uuid.UUID, *, lock: bool = False) -> Occurrence:
    qs = Occurrence.objects.select_for_update() if lock else Occurrence.objects.all()
    item: Occurrence | None = qs.filter(id=occurrence_id).first()
    if item is None:
        raise NotFoundError("Ocorrência não encontrada.", code="occurrence_not_found")
    return item


def _in_status(occurrence_id: uuid.UUID, status: str) -> Occurrence:
    item = get_occurrence(occurrence_id, lock=True)
    if item.status != status:
        raise ConflictError(
            "A situação desta ocorrência mudou. Atualize a página.", code="occurrence_status_conflict"
        )  # fmt: skip
    return item


def _checked(data: OccurrenceInput, current: Occurrence | None = None) -> str:
    if data.occurred_on > timezone.localdate():
        raise _invalid("occurred_on", "A data não pode ser futura.")
    # O tipo desativado continua valendo para quem já o usava.
    kept = current is not None and current.type_id == data.type_id
    if not kept and not OccurrenceType.objects.filter(id=data.type_id, is_active=True).exists():
        raise _invalid("type_id", "Escolha um tipo ativo.")
    return _text("description", data.description, "Conte o que aconteceu, com pelo menos 10 caracteres.")


def student_places(student_id: uuid.UUID, on: date) -> list[Place]:
    """Matrículas ativas, começando pelas do período que contém a data, e por fim a unidade do cadastro.

    A unidade da matrícula pode ser outra: vale a de onde o aluno estuda.
    """
    student = student_info(student_id)
    if student is None:
        return []
    active = [e for e in student_enrollments([student_id]) if e.status == "active"]
    current = {p.id for p in units_periods({e.unit_id for e in active}) if p.start_date <= on <= p.end_date}
    active.sort(key=lambda e: e.academic_period_id not in current)
    return [*(Place(e.unit_id, e.class_group_id, e.id) for e in active), Place(student.unit_id)]


@transaction.atomic
def register(student_id: uuid.UUID, place: Place, data: OccurrenceInput, *, actor_id: uuid.UUID) -> Occurrence:
    description = _checked(data)
    item: Occurrence = Occurrence.objects.create(
        student_id=student_id, unit_id=place.unit_id, class_group_id=place.class_group_id,
        type_id=data.type_id, occurred_on=data.occurred_on, occurred_at_time=data.occurred_at_time,
        description=description, recorded_by=actor_id,
    )  # fmt: skip
    _audit(AuditAction.CREATE, item)
    return item


@transaction.atomic
def update(occurrence_id: uuid.UUID, data: OccurrenceInput) -> Occurrence:
    item = _in_status(occurrence_id, Status.OPEN)
    item.description = _checked(data, item)
    item.type_id, item.occurred_on, item.occurred_at_time = data.type_id, data.occurred_on, data.occurred_at_time
    item.save()
    _audit(AuditAction.UPDATE, item)
    return item


# ------------------------------------------------------------------ análise


@transaction.atomic
def publish_occurrence(occurrence_id: uuid.UUID, data: PublishInput, *, actor_id: uuid.UUID) -> Occurrence:
    """Comunica a família. Daqui em diante o registro não muda, só pode ser cancelado."""
    item = _in_status(occurrence_id, Status.OPEN)
    start = end = None
    if data.measure == Measure.SUSPENSION:
        start, end = data.suspension_start, data.suspension_end
        if start is None or start < item.occurred_on:
            raise _invalid("suspension_start", "Informe o primeiro dia, a partir da data da ocorrência.")
        if end is None or end < start:
            raise _invalid("suspension_end", "Informe o último dia, igual ou depois do primeiro.")
    item.family_message = _text(
        "family_message", data.family_message, "Escreva o texto para a família, com pelo menos 10 caracteres."
    )
    item.measure, item.suspension_start, item.suspension_end = data.measure, start, end
    item.requires_acknowledgement = data.requires_acknowledgement
    item.status, item.published_at, item.decided_by = Status.PUBLISHED, timezone.now(), actor_id
    item.save()
    _audit(AuditAction.UPDATE, item, old=Status.OPEN)
    publish(
        OccurrencePublished(
            aggregate_id=item.id, student_id=item.student_id, requires_acknowledgement=item.requires_acknowledgement
        )
    )
    return item


@transaction.atomic
def dismiss(occurrence_id: uuid.UUID, reason: str, *, actor_id: uuid.UUID) -> Occurrence:
    """Encerra sem comunicar a família."""
    item = _in_status(occurrence_id, Status.OPEN)
    item.closed_reason = _text("reason", reason, "Explique o motivo, com pelo menos 10 caracteres.")
    item.status, item.decided_by = Status.DISMISSED, actor_id
    item.save()
    _audit(AuditAction.UPDATE, item, old=Status.OPEN)
    return item


@transaction.atomic
def cancel(occurrence_id: uuid.UUID, reason: str, *, actor_id: uuid.UUID) -> Occurrence:
    """Registro comunicado por engano: continua no histórico e no portal, marcado como cancelado."""
    item = _in_status(occurrence_id, Status.PUBLISHED)
    item.closed_reason = _text("reason", reason, "Explique o motivo, com pelo menos 10 caracteres.")
    item.status, item.cancelled_by = Status.CANCELLED, actor_id
    item.save()
    _audit(AuditAction.UPDATE, item, old=Status.PUBLISHED)
    publish(OccurrenceCancelled(aggregate_id=item.id, student_id=item.student_id))
    return item


# ------------------------------------------------------------------ ciência


def _acknowledge(item: Occurrence, **values: object) -> OccurrenceAcknowledgement:
    if not item.requires_acknowledgement:
        raise ConflictError("Esta ocorrência não pede ciência.", code="acknowledgement_not_required")
    ack: OccurrenceAcknowledgement = OccurrenceAcknowledgement.objects.create(occurrence=item, **values)
    record(AuditAction.CREATE, entity_type=ack._meta.label, entity_id=ack.id, unit_id=item.unit_id)
    return ack


@transaction.atomic
def acknowledge_portal(occurrence_id: uuid.UUID, *, user_id: uuid.UUID, person_name: str) -> Occurrence:
    """Repetir não duplica: vale a primeira ciência da pessoa."""
    item = _in_status(occurrence_id, Status.PUBLISHED)
    if not item.acknowledgements.filter(user_id=user_id).exists():
        _acknowledge(item, channel=Channel.PORTAL, user_id=user_id, person_name=person_name, recorded_by=user_id)
    return item


@transaction.atomic
def acknowledge_in_person(
    occurrence_id: uuid.UUID, *, person_name: str, note: str, actor_id: uuid.UUID
) -> Occurrence:  # fmt: skip
    item = _in_status(occurrence_id, Status.PUBLISHED)
    note = _text("note", note, "Conte como a ciência foi dada, com pelo menos 10 caracteres.")
    _acknowledge(
        item, channel=Channel.IN_PERSON, person_name=person_name.strip(), note=note, recorded_by=actor_id
    )  # fmt: skip
    return item


def awaiting(qs: QuerySet[Occurrence]) -> QuerySet[Occurrence]:
    """Comunicadas que pedem ciência e ainda não têm nenhuma."""
    acks = OccurrenceAcknowledgement.objects.filter(occurrence_id=OuterRef("id"))
    return qs.filter(status=Status.PUBLISHED, requires_acknowledgement=True).exclude(Exists(acks))


def late_since() -> date:
    """Comunicadas antes desta data já passaram do prazo de ciência."""
    return timezone.localdate() - timedelta(days=resolve_parameter("pedagogical.acknowledgement_days"))
