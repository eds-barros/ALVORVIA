"""Diário de classe e frequência (RF-ACA-001, RF-ACA-018; ADR-0036).

A unidade do diário é a turma-disciplina (``curriculum.Section``). Aluno na aula é o vínculo
``enrollment.SectionEnrollment``, que já guarda desde quando e até quando ele esteve na turma.
Referências a outros módulos são UUIDs, sem chave estrangeira (fronteira de módulo).
"""

from __future__ import annotations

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
