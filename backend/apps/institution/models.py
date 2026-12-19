"""Unidades, períodos letivos, calendário e parâmetros do tenant (docs/dados/modulos/institution.md).

A não sobreposição de períodos (RN-NUC-001) é garantida no service, com bloqueio da linha da
unidade (``SELECT ... FOR UPDATE``), e não por ``ExclusionConstraint``: ver o documento de dados.
"""

from __future__ import annotations

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from apps.core.models.base import BaseModel, SoftDeleteModel


class EducationLevel(models.TextChoices):
    """Nível de ensino ao qual um período ou programa se aplica."""

    BASIC = "basic", "Educação básica"
    HIGHER = "higher", "Educação superior"


class Unit(SoftDeleteModel):
    """Unidade, campus ou polo da mantenedora (ADR-0006)."""

    class Kind(models.TextChoices):
        SCHOOL = "school", "Escola"
        CAMPUS = "campus", "Campus"
        HUB = "hub", "Polo EAD"
        ADMINISTRATIVE = "administrative", "Unidade administrativa"

    code = models.CharField(max_length=20, db_comment="Código interno da unidade")
    name = models.CharField(max_length=150, db_comment="Nome da unidade")
    kind = models.CharField(max_length=20, choices=Kind.choices, db_comment="Tipo da unidade")
    offers_basic = models.BooleanField(default=False, db_comment="Oferta educação básica")
    offers_higher = models.BooleanField(default=False, db_comment="Oferta educação superior")
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        db_comment="Unidade à qual o polo ou anexo se vincula",
    )
    cnpj = models.CharField(max_length=14, blank=True, db_comment="CNPJ da unidade (somente dígitos)")
    inep_code = models.CharField(max_length=8, blank=True, db_comment="Código INEP da escola (educação básica)")
    emec_code = models.CharField(max_length=20, blank=True, db_comment="Código e-MEC (educação superior)")
    timezone = models.CharField(max_length=40, default="America/Sao_Paulo", db_comment="Fuso horário (IANA)")
    postal_code = models.CharField(max_length=8, blank=True, db_comment="CEP (somente dígitos)")
    street = models.CharField(max_length=150, blank=True, db_comment="Logradouro")
    number = models.CharField(max_length=20, blank=True, db_comment="Número")
    complement = models.CharField(max_length=80, blank=True, db_comment="Complemento")
    district = models.CharField(max_length=80, blank=True, db_comment="Bairro")
    city_ibge_code = models.CharField(max_length=7, blank=True, db_comment="Código IBGE do município")
    city_name = models.CharField(max_length=80, blank=True, db_comment="Município")
    state = models.CharField(max_length=2, blank=True, db_comment="UF")
    phone = models.CharField(max_length=20, blank=True, db_comment="Telefone institucional")
    email = models.EmailField(blank=True, db_comment="E-mail institucional")
    is_active = models.BooleanField(default=True, db_comment="Unidade em operação")

    class Meta:
        db_table = "institution_unit"
        verbose_name = "unidade"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["code"], condition=Q(deleted_at__isnull=True), name="unit_code_uniq"),
            models.CheckConstraint(
                condition=Q(offers_basic=True) | Q(offers_higher=True) | Q(kind="administrative"),
                name="unit_offers_some_level",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"

    def offers(self, level: str) -> bool:
        """A unidade oferta o nível de ensino informado?"""
        return (level == EducationLevel.BASIC and self.offers_basic) or (
            level == EducationLevel.HIGHER and self.offers_higher
        )


class AcademicPeriod(BaseModel):
    """Ano letivo (básica) ou semestre/período (superior) de uma unidade."""

    class Kind(models.TextChoices):
        ANNUAL = "annual", "Anual"
        SEMESTER = "semester", "Semestral"
        MODULAR = "modular", "Modular"

    class Status(models.TextChoices):
        PLANNED = "planned", "Planejado"
        IN_PROGRESS = "in_progress", "Em andamento"
        CLOSED = "closed", "Encerrado"

    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, related_name="academic_periods")
    education_level = models.CharField(max_length=10, choices=EducationLevel.choices, db_comment="Nível de ensino")
    kind = models.CharField(max_length=10, choices=Kind.choices, db_comment="Periodicidade")
    name = models.CharField(max_length=40, db_comment="Ex.: 2027 ou 2027.1")
    year = models.PositiveSmallIntegerField(db_comment="Ano de referência")
    sequence = models.PositiveSmallIntegerField(default=1, db_comment="1 para anual; 1 ou 2 para semestral")
    start_date = models.DateField(db_comment="Início do período")
    end_date = models.DateField(db_comment="Fim do período")
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PLANNED, db_comment="Situação do período"
    )
    school_weekdays = ArrayField(
        models.PositiveSmallIntegerField(),
        default=list,
        db_comment="Dias da semana letivos (ISO: 1=segunda ... 7=domingo)",
    )

    class Meta:
        db_table = "institution_academic_period"
        verbose_name = "período letivo"
        ordering = ["-start_date"]
        constraints = [
            models.CheckConstraint(condition=Q(end_date__gt=models.F("start_date")), name="period_dates_valid"),
            models.UniqueConstraint(
                fields=["unit", "education_level", "year", "sequence"], name="period_unit_level_seq_uniq"
            ),
            models.UniqueConstraint(
                fields=["unit", "education_level"],
                condition=Q(status="in_progress"),
                name="period_single_in_progress",
            ),
        ]
        indexes = [models.Index(fields=["unit", "education_level", "start_date"], name="period_unit_level_idx")]

    def __str__(self) -> str:
        return self.name


class GradingPeriod(BaseModel):
    """Etapa avaliativa do período letivo (bimestre, trimestre, N1/N2)."""

    class Status(models.TextChoices):
        OPEN = "open", "Aberta"
        CLOSED = "closed", "Fechada"

    academic_period = models.ForeignKey(AcademicPeriod, on_delete=models.CASCADE, related_name="grading_periods")
    sequence = models.PositiveSmallIntegerField(db_comment="Ordem da etapa no período")
    name = models.CharField(max_length=40, db_comment="Ex.: 1º bimestre")
    start_date = models.DateField(db_comment="Início da etapa")
    end_date = models.DateField(db_comment="Fim da etapa")
    entry_deadline = models.DateField(db_comment="Prazo para lançamentos do professor (RN-ACA-006)")
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.OPEN, db_comment="Situação da etapa"
    )
    is_final_assessment = models.BooleanField(default=False, db_comment="Etapa de recuperação final/exame")

    class Meta:
        db_table = "institution_grading_period"
        verbose_name = "etapa avaliativa"
        ordering = ["academic_period", "sequence"]
        constraints = [
            models.UniqueConstraint(fields=["academic_period", "sequence"], name="grading_period_seq_uniq"),
            models.CheckConstraint(
                condition=Q(end_date__gte=models.F("start_date")), name="grading_period_dates_valid"
            ),
            models.CheckConstraint(
                condition=Q(entry_deadline__gte=models.F("end_date")), name="grading_period_deadline_valid"
            ),
        ]

    def __str__(self) -> str:
        return self.name


class CalendarEvent(BaseModel):
    """Evento do calendário acadêmico: feriado, recesso, dia letivo extra, evento, prazo."""

    class Kind(models.TextChoices):
        HOLIDAY = "holiday", "Feriado"
        RECESS = "recess", "Recesso"
        NON_SCHOOL_DAY = "non_school_day", "Dia não letivo"
        EXTRA_SCHOOL_DAY = "extra_school_day", "Dia letivo extra"
        EVENT = "event", "Evento"
        DEADLINE = "deadline", "Prazo"

    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="calendar_events")
    academic_period = models.ForeignKey(
        AcademicPeriod,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="calendar_events",
        db_comment="Período ao qual o evento se restringe; nulo = todos os períodos da unidade",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices, db_comment="Tipo do evento")
    title = models.CharField(max_length=150, db_comment="Título")
    description = models.TextField(blank=True, db_comment="Descrição")
    start_date = models.DateField(db_comment="Primeiro dia")
    end_date = models.DateField(db_comment="Último dia")
    suspends_classes = models.BooleanField(default=False, db_comment="Exclui os dias do cômputo de dias letivos")
    counts_as_school_day = models.BooleanField(
        default=False, db_comment="Inclui os dias no cômputo (ex.: sábado letivo)"
    )
    is_public = models.BooleanField(default=True, db_comment="Visível no portal")

    class Meta:
        db_table = "institution_calendar_event"
        verbose_name = "evento do calendário"
        ordering = ["start_date", "title"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=models.F("start_date")), name="calendar_event_dates_valid"
            ),
            models.CheckConstraint(
                condition=~(Q(suspends_classes=True) & Q(counts_as_school_day=True)),
                name="calendar_event_flags_exclusive",
            ),
        ]
        indexes = [models.Index(fields=["unit", "start_date"], name="calendar_unit_start_idx")]

    def __str__(self) -> str:
        return self.title


class ParameterValue(BaseModel):
    """Valor sobrescrito de um parâmetro definido no registro em código (``parameters.py``)."""

    code = models.CharField(max_length=80, db_comment="Código do parâmetro, ex.: academic.min_attendance_pct")
    unit = models.ForeignKey(
        Unit, on_delete=models.CASCADE, null=True, blank=True, db_comment="Nulo = toda a instituição"
    )
    value = models.JSONField(db_comment="Valor tipado conforme a definição do parâmetro")

    class Meta:
        db_table = "institution_parameter_value"
        verbose_name = "valor de parâmetro"
        constraints = [
            models.UniqueConstraint(fields=["code", "unit"], nulls_distinct=False, name="parameter_code_unit_uniq")
        ]

    def __str__(self) -> str:
        return self.code


class RegistrationSequence(models.Model):
    """Sequência de numeração de RA por unidade e ano (RF-NUC-007).

    A máscara é o parâmetro ``registration.number_mask`` (por instituição ou unidade).
    """

    unit = models.ForeignKey(Unit, on_delete=models.CASCADE)
    year = models.PositiveSmallIntegerField(db_comment="Ano de ingresso")
    next_value = models.PositiveIntegerField(default=1, db_comment="Próximo número da sequência")

    class Meta:
        db_table = "institution_registration_sequence"
        verbose_name = "sequência de RA"
        constraints = [models.UniqueConstraint(fields=["unit", "year"], name="registration_sequence_uniq")]

    def __str__(self) -> str:
        return f"{self.unit_id}/{self.year}"
