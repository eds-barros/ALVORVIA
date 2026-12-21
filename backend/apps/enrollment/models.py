"""Matrícula (RF-MAT-005, RF-MAT-012; RN-MAT-001, RN-MAT-008; docs/dados/modulos/enrollment.md).

- ``Enrollment``: vínculo do aluno com unidade, período e turma (educação básica). Nasce
  ``pending`` (vaga reservada) e passa a ``active`` na efetivação, que publica
  ``EnrollmentConfirmed``. Pode ser cancelada antes de efetivar.
- ``SectionEnrollment``: aluno em cada turma-disciplina da turma; base do diário e das notas.

Documentos exigidos, contrato, rematrícula e movimentações entram nas entregas seguintes do C4.
"""

from __future__ import annotations

from typing import ClassVar

from django.db import models
from django.db.models import Q

from apps.core.data_classification import DataClass as D
from apps.core.models import BaseModel

HOLDS_SEAT = ("pending", "active", "locked")


class Enrollment(BaseModel):
    """Matrícula do aluno em um período letivo."""

    class Kind(models.TextChoices):
        NEW = "new", "Matrícula"
        RE_ENROLLMENT = "re_enrollment", "Rematrícula"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        ACTIVE = "active", "Ativa"
        LOCKED = "locked", "Trancada"
        CANCELLED = "cancelled", "Cancelada"
        TRANSFERRED = "transferred", "Transferida"
        COMPLETED = "completed", "Concluída"

    student_id = models.UUIDField(db_comment="people.Student")
    unit_id = models.UUIDField(db_comment="institution.Unit")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod")
    program_id = models.UUIDField(db_comment="curriculum.Program")
    curriculum_id = models.UUIDField(db_comment="curriculum.Curriculum")
    level_id = models.UUIDField(db_comment="curriculum.CurriculumLevel (série/ano)")
    class_group_id = models.UUIDField(null=True, blank=True, db_comment="curriculum.ClassGroup (escola)")
    financial_guardian_id = models.UUIDField(db_comment="people.Person responsável financeiro (RN-CAD-004)")
    kind = models.CharField(max_length=14, choices=Kind.choices, default=Kind.NEW, db_comment="Tipo")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_comment="Situação")
    over_capacity = models.BooleanField(default=False, db_comment="Matriculado acima da capacidade (RN-MAT-001)")
    over_capacity_reason = models.TextField(blank=True, db_comment="Justificativa da vaga excedente")
    notes = models.TextField(blank=True, db_comment="Observações da secretaria")
    confirmed_at = models.DateTimeField(null=True, blank=True, db_comment="Efetivação")
    confirmed_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que efetivou")
    cancelled_at = models.DateTimeField(null=True, blank=True, db_comment="Cancelamento")
    cancel_reason = models.TextField(blank=True, db_comment="Motivo do cancelamento")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "student_id": D.PERSONAL, "unit_id": D.PERSONAL, "academic_period_id": D.PERSONAL,
        "program_id": D.PERSONAL, "curriculum_id": D.PERSONAL, "level_id": D.PERSONAL,
        "class_group_id": D.PERSONAL, "financial_guardian_id": D.PERSONAL, "kind": D.PERSONAL,
        "status": D.PERSONAL, "over_capacity": D.NON_PERSONAL, "over_capacity_reason": D.PERSONAL,
        "notes": D.PERSONAL, "confirmed_at": D.PERSONAL, "confirmed_by": D.NON_PERSONAL,
        "cancelled_at": D.PERSONAL, "cancel_reason": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_enrollment"
        db_table_comment = "Matrículas dos alunos por período letivo"
        verbose_name = "matrícula"
        constraints = [
            models.UniqueConstraint(
                fields=["student_id", "program_id", "level_id", "academic_period_id", "unit_id"],
                condition=Q(status__in=HOLDS_SEAT),
                name="enrollment_one_current_uniq",
            ),
            models.CheckConstraint(
                condition=Q(over_capacity=False) | ~Q(over_capacity_reason=""),
                name="enrollment_over_capacity_reason",
            ),
        ]
        indexes = [
            models.Index(fields=["unit_id", "academic_period_id", "status"], name="enrollment_unit_period_idx"),
            models.Index(fields=["student_id"], name="enrollment_student_idx"),
            models.Index(fields=["class_group_id", "status"], name="enrollment_class_group_idx"),
        ]


class SectionEnrollment(BaseModel):
    """Aluno em uma turma-disciplina (base do diário, frequência e notas)."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Cursando"
        CANCELLED = "cancelled", "Cancelada"

    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="sections", db_comment="Matrícula"
    )
    section_id = models.UUIDField(db_comment="curriculum.Section")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_comment="Situação")
    start_date = models.DateField(db_comment="Início na turma-disciplina")
    end_date = models.DateField(null=True, blank=True, db_comment="Saída da turma-disciplina")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "enrollment": D.PERSONAL, "section_id": D.PERSONAL, "status": D.PERSONAL,
        "start_date": D.PERSONAL, "end_date": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "enrollment_section_enrollment"
        db_table_comment = "Alunos nas turmas-disciplina"
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "section_id"], condition=Q(status="active"), name="section_enrollment_uniq"
            )
        ]
        indexes = [models.Index(fields=["section_id", "status"], name="section_enrollment_section_idx")]
