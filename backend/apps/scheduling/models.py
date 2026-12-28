"""Quadro de horários (RF-ACA-012, RN-ACA-011; docs/dados/modulos/scheduling.md, ADR-0056)."""

from __future__ import annotations

import uuid

from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower

from apps.core.models import BaseModel


class BellSchedule(BaseModel):
    """Conjunto de horários de aula de uma unidade (ex.: Manhã, Fundamental 2)."""

    unit_id = models.UUIDField(db_comment="institution.Unit")
    name = models.CharField(max_length=60, db_comment="Nome, ex.: Manhã")
    has_saturday = models.BooleanField(default=False, db_comment="Tem aula aos sábados")

    class Meta:
        db_table = "scheduling_bell_schedule"
        db_table_comment = "Conjuntos de horários de aula"
        ordering = ["name"]
        constraints = [models.UniqueConstraint("unit_id", Lower("name"), name="bell_schedule_name_uniq")]


class BellSlot(BaseModel):
    """Horário de uma aula. O intervalo é o espaço entre dois horários."""

    bell_schedule = models.ForeignKey(
        BellSchedule, on_delete=models.CASCADE, related_name="slots", db_comment="Conjunto de horários"
    )
    start_time = models.TimeField(db_comment="Início da aula")
    end_time = models.TimeField(db_comment="Fim da aula")

    class Meta:
        db_table = "scheduling_bell_slot"
        db_table_comment = "Horários de cada conjunto"
        ordering = ["start_time"]
        constraints = [models.CheckConstraint(condition=Q(end_time__gt=F("start_time")), name="bell_slot_interval")]


class Timetable(BaseModel):
    """Versão do quadro de uma turma. Publicada, não muda: a alteração é uma versão nova."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        PUBLISHED = "published", "Publicado"
        REPLACED = "replaced", "Substituído"

    unit_id = models.UUIDField(db_index=True, db_comment="institution.Unit")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod")
    class_group_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.ClassGroup (escola)")
    section_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.Section sem turma (superior)")
    bell_schedule = models.ForeignKey(
        BellSchedule, on_delete=models.PROTECT, related_name="timetables", db_comment="Conjunto de horários"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_comment="Situação")
    valid_from = models.DateField(db_comment="Primeiro dia de vigência")
    valid_until = models.DateField(null=True, blank=True, db_comment="Último dia; nulo = até o fim do período")
    published_at = models.DateTimeField(null=True, blank=True, db_comment="Publicação")

    class Meta:
        db_table = "scheduling_timetable"
        db_table_comment = "Quadros de horários por turma, com vigência"
        constraints = [
            models.CheckConstraint(
                condition=Q(class_group_id__isnull=True, section_id__isnull=False)
                | Q(class_group_id__isnull=False, section_id__isnull=True),
                name="timetable_one_owner",
            ),
            models.CheckConstraint(
                condition=Q(valid_until__isnull=True) | Q(valid_until__gte=F("valid_from")), name="timetable_interval"
            ),
            models.UniqueConstraint(
                fields=["class_group_id"], condition=Q(status="draft"), name="timetable_group_draft_uniq"
            ),
            models.UniqueConstraint(
                fields=["section_id"], condition=Q(status="draft"), name="timetable_section_draft_uniq"
            ),
            models.UniqueConstraint(
                fields=["class_group_id"],
                condition=Q(status="published", valid_until__isnull=True),
                name="timetable_group_open_uniq",
            ),
            models.UniqueConstraint(
                fields=["section_id"],
                condition=Q(status="published", valid_until__isnull=True),
                name="timetable_section_open_uniq",
            ),
        ]

    @property
    def owner_id(self) -> uuid.UUID:
        """Turma ou, no superior, a oferta sem turma."""
        owner = self.class_group_id or self.section_id
        assert owner is not None  # noqa: S101 - garantido por timetable_one_owner
        return owner


class TimetableEntry(BaseModel):
    """Aula da semana. O professor não é gravado: vem da alocação da turma-disciplina."""

    timetable = models.ForeignKey(Timetable, on_delete=models.CASCADE, related_name="entries", db_comment="Quadro")
    weekday = models.PositiveSmallIntegerField(db_comment="Dia da semana (1 = segunda, 6 = sábado)")
    slot = models.ForeignKey(BellSlot, on_delete=models.PROTECT, related_name="+", db_comment="Horário")
    section_id = models.UUIDField(db_index=True, db_comment="curriculum.Section")
    room_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.Room; nulo = sala padrão")

    class Meta:
        db_table = "scheduling_timetable_entry"
        db_table_comment = "Aulas do quadro de horários"
        constraints = [
            models.UniqueConstraint(fields=["timetable", "weekday", "slot", "section_id"], name="timetable_entry_uniq"),
            models.CheckConstraint(condition=Q(weekday__gte=1, weekday__lte=6), name="timetable_entry_weekday"),
        ]
