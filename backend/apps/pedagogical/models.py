"""Ocorrências disciplinares (RF-EAD-002, docs/dados/modulos/pedagogical.md, ADR-0054)."""

from __future__ import annotations

from typing import Any, ClassVar

from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower

from apps.core.data_classification import DataClass as D
from apps.core.models import BaseModel


class OccurrenceType(BaseModel):
    """Tipificação do regimento da escola. Nenhum tipo vem pronto."""

    class Severity(models.TextChoices):
        LIGHT = "light", "Leve"
        MEDIUM = "medium", "Média"
        SERIOUS = "serious", "Grave"

    name = models.CharField(max_length=80, db_comment="Nome do tipo, conforme o regimento")
    severity = models.CharField(max_length=10, choices=Severity.choices, db_comment="Gravidade")
    is_active = models.BooleanField(default=True, db_comment="Disponível para novos registros")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {f: D.NON_PERSONAL for f in ("name", "severity", "is_active")}

    class Meta:
        db_table = "pedagogical_occurrence_type"
        db_table_comment = "Tipos de ocorrência do regimento"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(Lower("name"), name="occurrence_type_name_uniq")]


class Occurrence(BaseModel):
    """Fato registrado sobre um aluno. Depois de comunicado à família, só pode ser cancelado."""

    class Status(models.TextChoices):
        OPEN = "open", "Em análise"
        PUBLISHED = "published", "Comunicada à família"
        DISMISSED = "dismissed", "Arquivada"
        CANCELLED = "cancelled", "Cancelada"

    class Measure(models.TextChoices):
        NONE = "none", "Nenhuma medida"
        VERBAL_WARNING = "verbal_warning", "Advertência verbal"
        WRITTEN_WARNING = "written_warning", "Advertência escrita"
        MEETING = "meeting", "Conversa com a família"
        REFERRAL = "referral", "Encaminhamento à Orientação"
        SUSPENSION = "suspension", "Suspensão"

    type = models.ForeignKey(OccurrenceType, on_delete=models.PROTECT, related_name="occurrences", db_comment="Tipo")
    student_id = models.UUIDField(db_index=True, db_comment="people.Student")
    unit_id = models.UUIDField(db_index=True, db_comment="institution.Unit do aluno no registro")
    class_group_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.ClassGroup no registro")
    occurred_on = models.DateField(db_comment="Data do fato")
    occurred_at_time = models.TimeField(null=True, blank=True, db_comment="Hora do fato")
    description = models.TextField(db_comment="Relato interno; não vai ao portal")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_comment="Situação")
    recorded_by = models.UUIDField(db_index=True, db_comment="identity.User que registrou")
    measure = models.CharField(max_length=16, choices=Measure.choices, blank=True, db_comment="Medida adotada")
    suspension_start = models.DateField(null=True, blank=True, db_comment="Primeiro dia da suspensão")
    suspension_end = models.DateField(null=True, blank=True, db_comment="Último dia da suspensão")
    family_message = models.TextField(blank=True, db_comment="Texto lido pela família no portal")
    requires_acknowledgement = models.BooleanField(default=True, db_comment="Pede ciência da família")
    published_at = models.DateTimeField(null=True, blank=True, db_comment="Comunicação à família")
    decided_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que comunicou ou arquivou")
    closed_reason = models.CharField(max_length=500, blank=True, db_comment="Motivo do arquivamento ou cancelamento")
    cancelled_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que cancelou")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "type": D.PERSONAL, "student_id": D.PERSONAL, "unit_id": D.NON_PERSONAL, "class_group_id": D.PERSONAL,
        "occurred_on": D.PERSONAL, "occurred_at_time": D.PERSONAL, "description": D.RESTRICTED,
        "status": D.PERSONAL, "recorded_by": D.NON_PERSONAL, "measure": D.PERSONAL,
        "suspension_start": D.PERSONAL, "suspension_end": D.PERSONAL, "family_message": D.RESTRICTED,
        "requires_acknowledgement": D.NON_PERSONAL, "published_at": D.PERSONAL, "decided_by": D.NON_PERSONAL,
        "closed_reason": D.RESTRICTED, "cancelled_by": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "pedagogical_occurrence"
        db_table_comment = "Ocorrências disciplinares"
        ordering = ["-occurred_on", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(measure="suspension")
                | Q(suspension_start__isnull=False, suspension_end__gte=F("suspension_start")),
                name="occurrence_suspension_period",
            ),
            models.CheckConstraint(
                condition=~Q(status="published") | (Q(published_at__isnull=False) & ~Q(measure="")),
                name="occurrence_published_complete",
            ),
        ]
        indexes = [models.Index(fields=["unit_id", "status", "-occurred_on"], name="occurrence_queue_idx")]


class OccurrenceAcknowledgement(BaseModel):
    """Ciência da família: pelo portal ou presencial, registrada pela escola. Não muda."""

    class Channel(models.TextChoices):
        PORTAL = "portal", "Portal"
        IN_PERSON = "in_person", "Presencial"

    occurrence = models.ForeignKey(
        Occurrence, on_delete=models.PROTECT, related_name="acknowledgements", db_comment="Ocorrência"
    )
    channel = models.CharField(max_length=10, choices=Channel.choices, db_comment="Como foi dada")
    person_name = models.CharField(max_length=150, db_comment="Quem tomou ciência, no nome da época")
    user_id = models.UUIDField(null=True, blank=True, db_comment="identity.User, quando pelo portal")
    note = models.CharField(max_length=500, blank=True, db_comment="Como foi feita a ciência presencial")
    recorded_by = models.UUIDField(db_comment="identity.User que gravou")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "occurrence": D.PERSONAL, "channel": D.NON_PERSONAL, "person_name": D.PERSONAL, "user_id": D.PERSONAL,
        "note": D.PERSONAL, "recorded_by": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "pedagogical_occurrence_acknowledgement"
        db_table_comment = "Ciência da família nas ocorrências"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["occurrence", "user_id"], condition=Q(user_id__isnull=False), name="occurrence_ack_once"
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise TypeError("A ciência não pode ser alterada.")
        super().save(*args, **kwargs)
