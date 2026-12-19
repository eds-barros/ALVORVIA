# Módulo `institution` — Núcleo e administração

Schema: **tenant**. Requisitos: RF-NUC-001 a 007, RN-NUC-001 a 004.

## ER

```mermaid
erDiagram
    UNIT ||--o{ UNIT : "polo de"
    UNIT ||--o{ ACADEMIC_PERIOD : organiza
    ACADEMIC_PERIOD ||--o{ GRADING_PERIOD : "dividido em"
    UNIT ||--o{ CALENDAR_EVENT : ""
    ACADEMIC_PERIOD ||--o{ CALENDAR_EVENT : ""
    UNIT ||--o{ PARAMETER_VALUE : "sobrescreve"
    UNIT ||--o{ REGISTRATION_SEQUENCE : ""
    UNIT { uuid id PK
        string code UK
        string kind
        bool offers_basic
        bool offers_higher
        uuid parent_id FK }
    ACADEMIC_PERIOD { uuid id PK
        uuid unit_id FK
        string education_level
        string kind
        string name
        date start_date
        date end_date
        string status
        int_array school_weekdays }
    GRADING_PERIOD { uuid id PK
        uuid academic_period_id FK
        int sequence
        date start_date
        date end_date
        date entry_deadline
        string status }
    CALENDAR_EVENT { uuid id PK
        uuid unit_id FK
        date start_date
        date end_date
        string kind
        bool counts_as_school_day }
    PARAMETER_VALUE { uuid id PK
        string code
        uuid unit_id FK "nulo = instituição"
        jsonb value }
```

## Justificativas

- `Unit.offers_basic`/`offers_higher` (dois booleanos com constraint “ao menos um”) em vez de enum `both`: consultas mais simples e extensível.
- `AcademicPeriod.education_level` separa períodos da escola e do superior na mesma unidade (unidade “ambos”). **Sobreposição** proibida no service, com bloqueio da linha da unidade (`SELECT ... FOR UPDATE`) antes da verificação, conforme o [ADR-0027](../../adr/0027-nao-sobreposicao-de-periodos-no-service.md) (RN-NUC-001); **um único período em andamento** por unidade e nível por constraint parcial.
- Dias letivos (RN-NUC-002) são **calculados**, não armazenados: dias da semana letivos do período (`school_weekdays`) menos eventos que suspendem aulas, mais eventos que contam como dia letivo (ex.: sábado letivo). O total é cacheado e recalculado quando o calendário muda.
- **Parâmetros**: as definições (código, tipo, padrão, escopos permitidos, validação) ficam no **código** (registro em `apps/institution/parameters.py`), versionadas e testadas; o banco guarda apenas valores sobrescritos. Precedência: unidade → instituição → padrão (HU-NUC-004). Histórico pela auditoria.
- `RegistrationSequence` gera RA com `SELECT ... FOR UPDATE` para evitar duplicidade sob concorrência (RF-NUC-007). A máscara é o parâmetro `registration.number_mask` (precedência e histórico dos parâmetros), e não um campo da sequência.
- Os efeitos de um evento no cômputo (`suspends_classes`, `counts_as_school_day`) são derivados do tipo pelo service.

## Código

```python
# apps/institution/models.py
"""Unidades, períodos letivos, calendário e parâmetros do tenant."""
from __future__ import annotations

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import ArrayField, DateRangeField, RangeOperators
from django.db import models
from django.db.models import Func, Q

from apps.core.models.base import BaseModel, SoftDeleteModel


class DateRange(Func):
    """Expressão ``daterange(start, end, '[]')`` para constraints de exclusão."""

    function = "DATERANGE"
    output_field = DateRangeField()

    def __init__(self, start: str, end: str) -> None:
        super().__init__(models.F(start), models.F(end), models.Value("[]"))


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
    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    offers_basic = models.BooleanField(default=False)
    offers_higher = models.BooleanField(default=False)
    parent = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="children")
    cnpj = models.CharField(max_length=14, blank=True)
    inep_code = models.CharField(max_length=8, blank=True, db_comment="Código INEP da escola (educação básica)")
    emec_code = models.CharField(max_length=20, blank=True, db_comment="Código e-MEC (educação superior)")
    timezone = models.CharField(max_length=40, default="America/Sao_Paulo")
    postal_code = models.CharField(max_length=8, blank=True)
    street = models.CharField(max_length=150, blank=True)
    number = models.CharField(max_length=20, blank=True)
    complement = models.CharField(max_length=80, blank=True)
    district = models.CharField(max_length=80, blank=True)
    city_ibge_code = models.CharField(max_length=7, blank=True)
    city_name = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=2, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "institution_unit"
        verbose_name = "unidade"
        constraints = [
            models.UniqueConstraint(fields=["code"], condition=Q(deleted_at__isnull=True), name="unit_code_uniq"),
            models.CheckConstraint(condition=Q(offers_basic=True) | Q(offers_higher=True) | Q(kind="administrative"),
                                   name="unit_offers_some_level"),
        ]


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
    education_level = models.CharField(max_length=10, choices=EducationLevel.choices)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    name = models.CharField(max_length=40, db_comment="Ex.: 2027 ou 2027.1")
    year = models.PositiveSmallIntegerField()
    sequence = models.PositiveSmallIntegerField(default=1, db_comment="1 para anual; 1 ou 2 para semestral")
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PLANNED)
    school_weekdays = ArrayField(models.PositiveSmallIntegerField(), default=list,
                                 db_comment="Dias da semana letivos (ISO: 1=segunda ... 7=domingo)")

    class Meta:
        db_table = "institution_academic_period"
        verbose_name = "período letivo"
        constraints = [
            models.CheckConstraint(condition=Q(end_date__gt=models.F("start_date")), name="period_dates_valid"),
            models.UniqueConstraint(fields=["unit", "education_level", "year", "sequence"], name="period_unit_level_seq_uniq"),
            models.UniqueConstraint(fields=["unit", "education_level"], condition=Q(status="in_progress"),
                                    name="period_single_in_progress"),
            ExclusionConstraint(
                name="period_no_overlap",
                expressions=[
                    ("unit", RangeOperators.EQUAL),
                    ("education_level", RangeOperators.EQUAL),
                    (DateRange("start_date", "end_date"), RangeOperators.OVERLAPS),
                ],
            ),
        ]


class GradingPeriod(BaseModel):
    """Etapa avaliativa do período letivo (bimestre, trimestre, N1/N2)."""

    class Status(models.TextChoices):
        OPEN = "open", "Aberta"
        CLOSED = "closed", "Fechada"

    academic_period = models.ForeignKey(AcademicPeriod, on_delete=models.CASCADE, related_name="grading_periods")
    sequence = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=40, db_comment="Ex.: 1º bimestre")
    start_date = models.DateField()
    end_date = models.DateField()
    entry_deadline = models.DateField(db_comment="Prazo para lançamentos do professor (RN-ACA-006)")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    is_final_assessment = models.BooleanField(default=False, db_comment="Etapa de recuperação final/exame")

    class Meta:
        db_table = "institution_grading_period"
        ordering = ["academic_period", "sequence"]
        constraints = [
            models.UniqueConstraint(fields=["academic_period", "sequence"], name="grading_period_seq_uniq"),
            models.CheckConstraint(condition=Q(end_date__gte=models.F("start_date")), name="grading_period_dates_valid"),
            models.CheckConstraint(condition=Q(entry_deadline__gte=models.F("end_date")), name="grading_period_deadline_valid"),
        ]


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
    academic_period = models.ForeignKey(AcademicPeriod, on_delete=models.CASCADE, null=True, blank=True,
                                        related_name="calendar_events")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    suspends_classes = models.BooleanField(default=False, db_comment="Exclui os dias do cômputo de dias letivos")
    counts_as_school_day = models.BooleanField(default=False, db_comment="Inclui os dias no cômputo (ex.: sábado letivo)")
    is_public = models.BooleanField(default=True, db_comment="Visível no portal")

    class Meta:
        db_table = "institution_calendar_event"
        constraints = [
            models.CheckConstraint(condition=Q(end_date__gte=models.F("start_date")), name="calendar_event_dates_valid"),
            models.CheckConstraint(condition=~(Q(suspends_classes=True) & Q(counts_as_school_day=True)),
                                   name="calendar_event_flags_exclusive"),
        ]
        indexes = [models.Index(fields=["unit", "start_date"], name="calendar_unit_start_idx")]


class ParameterValue(BaseModel):
    """Valor sobrescrito de um parâmetro definido no registro de parâmetros em código."""

    code = models.CharField(max_length=80, db_comment="Código do parâmetro, ex.: academic.min_attendance_pct")
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, null=True, blank=True, db_comment="Nulo = toda a instituição")
    value = models.JSONField()

    class Meta:
        db_table = "institution_parameter_value"
        constraints = [models.UniqueConstraint(fields=["code", "unit"], nulls_distinct=False, name="parameter_code_unit_uniq")]


class RegistrationSequence(models.Model):
    """Sequência de numeração de RA por unidade e ano (RF-NUC-007)."""

    unit = models.ForeignKey(Unit, on_delete=models.CASCADE)
    year = models.PositiveSmallIntegerField()
    mask = models.CharField(max_length=40, default="{year}{unit_code}{seq:05d}")
    next_value = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "institution_registration_sequence"
        constraints = [models.UniqueConstraint(fields=["unit", "year"], name="registration_sequence_uniq")]
```

Código efetivo: `backend/apps/institution/models.py`. O trecho acima é a versão de referência; as diferenças são a ausência da `ExclusionConstraint` (ADR-0027) e do campo `RegistrationSequence.mask`.
