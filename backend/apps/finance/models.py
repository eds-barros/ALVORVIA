"""Planos de pagamento e parcelas (RF-FIN-001, RF-FIN-002, RF-FIN-014; ADR-0039).

Referências a outros módulos são UUIDs, sem chave estrangeira (fronteira de módulo).
"""

from __future__ import annotations

from typing import ClassVar

from django.db import models
from django.db.models import Q

from apps.core.data_classification import DataClass as D
from apps.core.models import BaseModel
from apps.finance import calc


class ChangePolicy(models.TextChoices):
    """O que acontece com as parcelas quando o aluno sai ou tranca (RN-MAT-005)."""

    CANCEL_FUTURE = calc.CANCEL_FUTURE, "Cancelar as dos meses seguintes"
    PRORATE = calc.PRORATE, "Cancelar as seguintes e cobrar o mês pelos dias"
    KEEP = calc.KEEP, "Manter todas"


class PaymentPlan(BaseModel):
    """Plano de pagamento de uma unidade e período. As condições travam na primeira matrícula (RN-FIN-001)."""

    class LateEntry(models.TextChoices):
        REMAINING = "remaining", "Só as parcelas a partir do mês da matrícula"
        FULL = "full", "Todas as parcelas"

    unit_id = models.UUIDField(db_comment="institution.Unit")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod")
    name = models.CharField(max_length=100, db_comment="Nome do plano")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Anuidade ou semestralidade")
    installments_count = models.PositiveSmallIntegerField(db_comment="Número de parcelas")
    first_month = models.DateField(db_comment="Mês da primeira parcela (dia 1)")
    due_day = models.PositiveSmallIntegerField(db_comment="Dia do vencimento")
    first_on_enrollment = models.BooleanField(
        default=False, db_comment="A primeira parcela vence na efetivação da matrícula"
    )
    late_entry = models.CharField(
        max_length=10, choices=LateEntry.choices, default=LateEntry.REMAINING,
        db_comment="Cobrança de quem entra depois do início",
    )  # fmt: skip
    exit_policy = models.CharField(
        max_length=15, choices=ChangePolicy.choices, default=ChangePolicy.CANCEL_FUTURE,
        db_comment="Parcelas no cancelamento e na transferência externa",
    )  # fmt: skip
    lock_policy = models.CharField(
        max_length=15, choices=ChangePolicy.choices, default=ChangePolicy.CANCEL_FUTURE,
        db_comment="Parcelas no trancamento",
    )  # fmt: skip
    is_active = models.BooleanField(default=True, db_comment="Usado nas novas matrículas")

    class Meta:
        db_table = "finance_payment_plan"
        db_table_comment = "Planos de pagamento por unidade, período e série"
        verbose_name = "plano de pagamento"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["unit_id", "academic_period_id", "name"], name="payment_plan_name_uniq"),
            models.CheckConstraint(condition=Q(total_amount__gt=0), name="payment_plan_total_positive"),
            models.CheckConstraint(condition=Q(installments_count__gte=1), name="payment_plan_count_positive"),
            models.CheckConstraint(condition=Q(due_day__gte=1, due_day__lte=31), name="payment_plan_due_day"),
        ]


class PaymentPlanLevel(BaseModel):
    """Série atendida pelo plano. Unidade, período e situação são cópias, para o banco garantir um só plano ativo."""

    plan = models.ForeignKey(PaymentPlan, on_delete=models.CASCADE, related_name="levels", db_comment="Plano")
    level_id = models.UUIDField(db_comment="curriculum.CurriculumLevel")
    unit_id = models.UUIDField(db_comment="institution.Unit (cópia)")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod (cópia)")
    is_active = models.BooleanField(default=True, db_comment="Situação do plano (cópia)")

    class Meta:
        db_table = "finance_payment_plan_level"
        db_table_comment = "Séries de cada plano de pagamento"
        constraints = [
            models.UniqueConstraint(fields=["plan", "level_id"], name="payment_plan_level_uniq"),
            models.UniqueConstraint(
                fields=["unit_id", "academic_period_id", "level_id"], condition=Q(is_active=True),
                name="payment_plan_one_active_uniq",
            ),
        ]  # fmt: skip


class EnrollmentAccount(BaseModel):
    """Conta da matrícula: o plano aplicado e quem paga, como eram na geração das parcelas."""

    enrollment_id = models.UUIDField(unique=True, db_comment="enrollment.Enrollment")
    student_id = models.UUIDField(db_index=True, db_comment="people.Student")
    payer_person_id = models.UUIDField(db_index=True, db_comment="people.Person responsável financeiro")
    unit_id = models.UUIDField(db_index=True, db_comment="institution.Unit atual da matrícula")
    plan = models.ForeignKey(PaymentPlan, on_delete=models.PROTECT, related_name="accounts", db_comment="Plano")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Soma das parcelas geradas")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "enrollment_id": D.PERSONAL, "student_id": D.PERSONAL, "payer_person_id": D.PERSONAL,
        "unit_id": D.PERSONAL, "plan": D.PERSONAL, "total_amount": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_enrollment_account"
        db_table_comment = "Conta financeira de cada matrícula"
        verbose_name = "conta da matrícula"


class Installment(BaseModel):
    """Parcela (título a receber). Vencida é a parcela em aberto com vencimento passado; não há situação própria."""

    class Status(models.TextChoices):
        OPEN = "open", "Em aberto"
        CANCELLED = "cancelled", "Cancelada"

    class CancelSource(models.TextChoices):
        MOVEMENT = "movement", "Movimentação da matrícula"
        MANUAL = "manual", "Financeiro"

    account = models.ForeignKey(
        EnrollmentAccount, on_delete=models.CASCADE, related_name="installments", db_comment="Conta da matrícula"
    )
    sequence = models.PositiveSmallIntegerField(db_comment="Número da parcela no plano")
    competence = models.DateField(db_comment="Mês de competência (dia 1)")
    due_date = models.DateField(db_comment="Vencimento")
    original_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Valor na geração")
    amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Valor atual, sem descontos e encargos")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_comment="Situação")
    cancel_source = models.CharField(
        max_length=10, choices=CancelSource.choices, blank=True, db_comment="Origem do cancelamento"
    )
    cancel_reason = models.CharField(max_length=1000, blank=True, db_comment="Motivo do cancelamento")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "account": D.PERSONAL, "sequence": D.PERSONAL, "competence": D.PERSONAL, "due_date": D.PERSONAL,
        "original_amount": D.PERSONAL, "amount": D.PERSONAL, "status": D.PERSONAL, "cancel_source": D.PERSONAL,
        "cancel_reason": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_installment"
        db_table_comment = "Parcelas a receber"
        verbose_name = "parcela"
        ordering = ["due_date", "sequence"]
        constraints = [
            models.UniqueConstraint(fields=["account", "sequence"], name="installment_sequence_uniq"),
            models.CheckConstraint(condition=Q(amount__gte=0, original_amount__gte=0), name="installment_amounts"),
        ]
        indexes = [models.Index(fields=["status", "due_date"], name="installment_status_due_idx")]
