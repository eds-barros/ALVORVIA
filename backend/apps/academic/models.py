"""Diário de classe e frequência (RF-ACA-001, RF-ACA-018; ADR-0036).

A unidade do diário é a turma-disciplina (``curriculum.Section``). Aluno na aula é o vínculo
``enrollment.SectionEnrollment``, que já guarda desde quando e até quando ele esteve na turma.
Referências a outros módulos são UUIDs, sem chave estrangeira (fronteira de módulo).
"""

from __future__ import annotations

from decimal import Decimal
from typing import ClassVar

from django.db import models
from django.db.models import Q

from apps.core.data_classification import DataClass as D
from apps.core.models import BaseModel


class Lesson(BaseModel):
    """Aula da turma-disciplina: planejada, dada e com chamada."""

    section_id = models.UUIDField(db_comment="curriculum.Section")
    unit_id = models.UUIDField(db_comment="institution.Unit (escopo)")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod")
    date = models.DateField(db_comment="Data da aula")
    class_hours = models.DecimalField(max_digits=4, decimal_places=2, db_comment="Carga da aula (horas-aula)")
    plan = models.TextField(blank=True, db_comment="Plano de aula")
    content = models.TextField(blank=True, db_comment="Conteúdo dado")
    teacher_id = models.UUIDField(null=True, blank=True, db_comment="people.Teacher que registrou")
    attendance_taken_at = models.DateTimeField(null=True, blank=True, db_comment="Última chamada; nulo = pendente")

    class Meta:
        db_table = "academic_lesson"
        db_table_comment = "Aulas registradas no diário de classe"
        verbose_name = "aula"
        constraints = [
            models.CheckConstraint(condition=Q(class_hours__gt=0), name="lesson_class_hours_positive"),
        ]
        indexes = [
            models.Index(fields=["section_id", "date"], name="lesson_section_date_idx"),
            models.Index(
                fields=["unit_id", "date"], condition=Q(attendance_taken_at__isnull=True), name="lesson_pending_idx"
            ),
        ]


class Attendance(BaseModel):
    """Presença de um aluno em uma aula. A falta justificada continua contando como falta (RN-ACA-008)."""

    class Status(models.TextChoices):
        PRESENT = "present", "Presente"
        ABSENT = "absent", "Falta"
        JUSTIFIED = "justified", "Falta justificada"

    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="attendances", db_comment="Aula")
    section_enrollment_id = models.UUIDField(db_comment="enrollment.SectionEnrollment")
    status = models.CharField(max_length=10, choices=Status.choices, db_comment="Situação")
    absent_hours = models.DecimalField(max_digits=4, decimal_places=2, db_comment="Horas-aula de falta")
    justification = models.CharField(
        max_length=300, blank=True, db_comment="Motivo da falta justificada (pode citar saúde)"
    )

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "lesson": D.PERSONAL, "section_enrollment_id": D.PERSONAL, "status": D.PERSONAL,
        "absent_hours": D.PERSONAL, "justification": D.SENSITIVE,
    }  # fmt: skip

    class Meta:
        db_table = "academic_attendance"
        db_table_comment = "Frequência dos alunos por aula"
        verbose_name = "frequência"
        constraints = [
            models.UniqueConstraint(fields=["lesson", "section_enrollment_id"], name="attendance_uniq"),
            models.CheckConstraint(
                condition=Q(status="present", absent_hours=0) | (~Q(status="present") & Q(absent_hours__gt=0)),
                name="attendance_absent_hours_match",
            ),
        ]
        indexes = [models.Index(fields=["section_enrollment_id"], name="attendance_member_idx")]


class AttendanceAlert(BaseModel):
    """Aluno que atingiu um dos percentuais de alerta do limite de faltas (RN-ACA-009). Um por percentual."""

    enrollment_id = models.UUIDField(db_comment="enrollment.Enrollment")
    student_id = models.UUIDField(db_comment="people.Student")
    unit_id = models.UUIDField(db_comment="institution.Unit (escopo)")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod")
    class_group_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.ClassGroup no momento do alerta")
    threshold_pct = models.PositiveSmallIntegerField(db_comment="Percentual do limite que foi atingido")
    absent_hours = models.DecimalField(max_digits=7, decimal_places=2, db_comment="Horas-aula de falta no momento")
    limit_hours = models.DecimalField(max_digits=7, decimal_places=2, db_comment="Limite de faltas do período")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "enrollment_id": D.PERSONAL, "student_id": D.PERSONAL, "unit_id": D.PERSONAL,
        "academic_period_id": D.PERSONAL, "class_group_id": D.PERSONAL, "threshold_pct": D.PERSONAL,
        "absent_hours": D.PERSONAL, "limit_hours": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "academic_attendance_alert"
        db_table_comment = "Alertas de frequência enviados"
        verbose_name = "alerta de frequência"
        constraints = [
            models.UniqueConstraint(fields=["enrollment_id", "threshold_pct"], name="attendance_alert_uniq"),
        ]
        indexes = [models.Index(fields=["unit_id", "-created_at"], name="attendance_alert_unit_idx")]


class GradingScheme(BaseModel):
    """Sistema de avaliação: escala, fórmulas, arredondamento e recuperação (RF-ACA-003, RN-ACA-003/005)."""

    class Kind(models.TextChoices):
        NUMERIC = "numeric", "Nota"
        CONCEPT = "concept", "Conceito"
        DESCRIPTIVE = "descriptive", "Parecer descritivo"

    class Formula(models.TextChoices):
        WEIGHTED = "weighted", "Média ponderada"
        ARITHMETIC = "arithmetic", "Média aritmética"
        SUM = "sum", "Soma de pontos"

    class Rounding(models.TextChoices):
        HALF_UP = "half_up", "Arredonda 5 para cima"
        TRUNCATE = "truncate", "Corta as casas excedentes"
        HALF_STEP = "half_step", "Aproxima para o meio ponto"

    class Recovery(models.TextChoices):
        NONE = "none", "Sem recuperação na etapa"
        REPLACE_IF_HIGHER = "replace_if_higher", "Substitui se for maior"
        AVERAGE = "average", "Média entre as duas"
        REPLACE = "replace", "Substitui sempre"

    name = models.CharField(max_length=80, unique=True, db_comment="Nome")
    kind = models.CharField(max_length=12, choices=Kind.choices, db_comment="Escala")
    max_value = models.DecimalField(max_digits=6, decimal_places=2, db_comment="Nota máxima da etapa")
    decimal_places = models.PositiveSmallIntegerField(db_comment="Casas decimais da média")
    rounding = models.CharField(max_length=10, choices=Rounding.choices, db_comment="Arredondamento")
    passing_grade = models.DecimalField(max_digits=6, decimal_places=2, db_comment="Nota mínima da etapa")
    final_passing_grade = models.DecimalField(max_digits=6, decimal_places=2, db_comment="Nota mínima do ano")
    stage_formula = models.CharField(max_length=10, choices=Formula.choices, db_comment="Cálculo da etapa")
    final_formula = models.CharField(max_length=10, choices=Formula.choices, db_comment="Cálculo do ano")
    recovery_policy = models.CharField(max_length=20, choices=Recovery.choices, db_comment="Recuperação da etapa")
    is_active = models.BooleanField(default=True, db_comment="Disponível para uso")

    class Meta:
        db_table = "academic_grading_scheme"
        db_table_comment = "Sistemas de avaliação"
        verbose_name = "sistema de avaliação"
        constraints = [
            models.CheckConstraint(
                condition=Q(max_value__gt=0, passing_grade__gte=0, passing_grade__lte=models.F("max_value")),
                name="grading_scheme_range_valid",
            ),
            models.CheckConstraint(condition=Q(decimal_places__lte=2), name="grading_scheme_places_max"),
        ]


class GradingSchemeStage(BaseModel):
    """Peso de cada etapa na média do ano. Etapa sem linha pesa 1."""

    scheme = models.ForeignKey(GradingScheme, on_delete=models.CASCADE, related_name="weights", db_comment="Sistema")
    sequence = models.PositiveSmallIntegerField(db_comment="Ordem da etapa no período")
    weight = models.DecimalField(max_digits=5, decimal_places=2, db_comment="Peso")

    class Meta:
        db_table = "academic_grading_scheme_stage"
        db_table_comment = "Pesos das etapas"
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(fields=["scheme", "sequence"], name="grading_scheme_stage_uniq"),
            models.CheckConstraint(condition=Q(weight__gt=0), name="grading_scheme_stage_weight_positive"),
        ]


class ConceptScaleItem(BaseModel):
    """Conceito da escala (A, B, C...), do melhor para o pior."""

    scheme = models.ForeignKey(GradingScheme, on_delete=models.CASCADE, related_name="concepts", db_comment="Sistema")
    position = models.PositiveSmallIntegerField(db_comment="Ordem")
    code = models.CharField(max_length=10, db_comment="Conceito")
    label = models.CharField(max_length=80, blank=True, db_comment="Descrição")
    is_passing = models.BooleanField(default=True, db_comment="Conceito suficiente")

    class Meta:
        db_table = "academic_concept_scale_item"
        db_table_comment = "Conceitos dos sistemas de avaliação"
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["scheme", "code"], name="concept_scale_code_uniq")]


class GradingSchemeAssignment(BaseModel):
    """Onde o sistema vale: matriz inteira ou uma série dela. A série prevalece sobre a matriz."""

    scheme = models.ForeignKey(
        GradingScheme, on_delete=models.CASCADE, related_name="assignments", db_comment="Sistema"
    )  # fmt: skip
    kind = models.CharField(max_length=12, choices=GradingScheme.Kind.choices, db_comment="Escala (cópia)")
    curriculum_id = models.UUIDField(db_comment="curriculum.Curriculum")
    level_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.CurriculumLevel; nulo = todas")

    class Meta:
        db_table = "academic_grading_scheme_assignment"
        db_table_comment = "Aplicação dos sistemas de avaliação"
        constraints = [
            models.UniqueConstraint(
                fields=["curriculum_id", "level_id", "kind"], name="grading_assignment_uniq", nulls_distinct=False
            ),
        ]


class Assessment(BaseModel):
    """Avaliação aplicada em uma etapa. A recuperação é uma por etapa."""

    class Kind(models.TextChoices):
        REGULAR = "regular", "Avaliação"
        RECOVERY = "recovery", "Recuperação"

    section_id = models.UUIDField(db_comment="curriculum.Section")
    grading_period_id = models.UUIDField(db_comment="institution.GradingPeriod")
    unit_id = models.UUIDField(db_comment="institution.Unit (escopo)")
    name = models.CharField(max_length=60, db_comment="Nome")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.REGULAR, db_comment="Tipo")
    weight = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal(1), db_comment="Peso")
    max_score = models.DecimalField(max_digits=6, decimal_places=2, db_comment="Valor máximo")
    date = models.DateField(null=True, blank=True, db_comment="Data de aplicação")

    class Meta:
        db_table = "academic_assessment"
        db_table_comment = "Avaliações das turmas-disciplina"
        verbose_name = "avaliação"
        constraints = [
            models.UniqueConstraint(fields=["section_id", "grading_period_id", "name"], name="assessment_name_uniq"),
            models.UniqueConstraint(
                fields=["section_id", "grading_period_id"], condition=Q(kind="recovery"), name="assessment_one_recovery"
            ),
            models.CheckConstraint(condition=Q(weight__gt=0, max_score__gt=0), name="assessment_values_positive"),
        ]


class Score(BaseModel):
    """Nota do aluno em uma avaliação, ou dispensa. Sem linha = não lançada."""

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="scores", db_comment="Avaliação")
    section_enrollment_id = models.UUIDField(db_comment="enrollment.SectionEnrollment")
    value = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, db_comment="Nota")
    is_exempt = models.BooleanField(default=False, db_comment="Dispensado: fora do cálculo")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "assessment": D.PERSONAL, "section_enrollment_id": D.PERSONAL, "value": D.PERSONAL, "is_exempt": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "academic_score"
        db_table_comment = "Notas por avaliação"
        verbose_name = "nota"
        constraints = [
            models.UniqueConstraint(fields=["assessment", "section_enrollment_id"], name="score_uniq"),
            models.CheckConstraint(
                condition=Q(is_exempt=True, value__isnull=True) | Q(is_exempt=False, value__gte=0),
                name="score_value_or_exempt",
            ),
        ]
        indexes = [models.Index(fields=["section_enrollment_id"], name="score_member_idx")]


class StageResult(BaseModel):
    """Resultado do aluno na etapa. A média é gravada no fechamento; conceito e parecer, no lançamento."""

    section_enrollment_id = models.UUIDField(db_comment="enrollment.SectionEnrollment")
    grading_period_id = models.UUIDField(db_comment="institution.GradingPeriod")
    average = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, db_comment="Média")
    recovery_score = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True, db_comment="Nota de recuperação"
    )  # fmt: skip
    final_average = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True, db_comment="Média após a recuperação"
    )  # fmt: skip
    concept = models.CharField(max_length=10, blank=True, db_comment="Conceito")
    report = models.TextField(blank=True, db_comment="Parecer descritivo (pode citar saúde)")
    closed_concept = models.CharField(max_length=10, blank=True, db_comment="Conceito no último fechamento")
    closed_report = models.TextField(blank=True, db_comment="Parecer no último fechamento")
    given_hours = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, db_comment="Aulas dadas")
    absent_hours = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, db_comment="Faltas")
    closed_at = models.DateTimeField(null=True, blank=True, db_comment="Fechamento; nulo = rascunho")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "section_enrollment_id": D.PERSONAL, "grading_period_id": D.PERSONAL, "average": D.PERSONAL,
        "recovery_score": D.PERSONAL, "final_average": D.PERSONAL, "concept": D.PERSONAL, "report": D.SENSITIVE,
        "closed_concept": D.PERSONAL, "closed_report": D.SENSITIVE,
        "given_hours": D.PERSONAL, "absent_hours": D.PERSONAL, "closed_at": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "academic_stage_result"
        db_table_comment = "Resultado por aluno, disciplina e etapa"
        verbose_name = "resultado da etapa"
        constraints = [
            models.UniqueConstraint(fields=["section_enrollment_id", "grading_period_id"], name="stage_result_uniq"),
        ]


class DiaryClosure(BaseModel):
    """Situação do diário na etapa (RF-ACA-002). A linha também serve de trava entre lançar e fechar."""

    class Status(models.TextChoices):
        OPEN = "open", "Aberto"
        CLOSED = "closed", "Fechado"
        REOPENED = "reopened", "Reaberto"

    section_id = models.UUIDField(db_comment="curriculum.Section")
    grading_period_id = models.UUIDField(db_comment="institution.GradingPeriod")
    unit_id = models.UUIDField(db_comment="institution.Unit (escopo)")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod")
    scheme = models.ForeignKey(
        GradingScheme, on_delete=models.PROTECT, null=True, blank=True, related_name="closures",
        db_comment="Sistema usado no fechamento",
    )  # fmt: skip
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_comment="Situação")
    closed_at = models.DateTimeField(null=True, blank=True, db_comment="Último fechamento")
    reopened_at = models.DateTimeField(null=True, blank=True, db_comment="Última reabertura")
    reopen_reason = models.CharField(max_length=1000, blank=True, db_comment="Justificativa da reabertura")

    class Meta:
        db_table = "academic_diary_closure"
        db_table_comment = "Fechamento do diário por etapa"
        verbose_name = "fechamento de diário"
        constraints = [
            models.UniqueConstraint(fields=["section_id", "grading_period_id"], name="diary_closure_uniq"),
        ]
        indexes = [models.Index(fields=["academic_period_id", "grading_period_id"], name="diary_closure_period_idx")]
