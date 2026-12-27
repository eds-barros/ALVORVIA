"""Planos, parcelas, descontos, cobranças, pagamentos e régua (RF-FIN-001 a 006, 008, 014; ADR-0039 a 0043).

Referências a outros módulos são UUIDs, sem chave estrangeira (fronteira de módulo).
"""

from __future__ import annotations

from decimal import Decimal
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


class Stacking(models.TextChoices):
    """Como dois ou mais descontos se combinam (RN-FIN-003)."""

    HIGHEST = calc.HIGHEST, "Vale só o maior"
    SUM = calc.SUM, "Somar os percentuais"
    CASCADE = calc.CASCADE, "Aplicar um sobre o resultado do outro"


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
    late_fee_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, db_comment="Multa por atraso, em percentual"
    )
    late_interest_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, db_comment="Juros por mês de atraso, cobrados por dia, em percentual"
    )
    punctuality_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, db_comment="Desconto para pagamento até o vencimento, em percentual"
    )
    stacking = models.CharField(
        max_length=10, choices=Stacking.choices, default=Stacking.HIGHEST, db_comment="Acumulação dos descontos"
    )
    is_active = models.BooleanField(default=True, db_comment="Usado nas novas matrículas")
    is_option = models.BooleanField(
        default=False, db_comment="Opção que a família escolhe na rematrícula; não vale sem escolha"
    )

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
            models.CheckConstraint(
                condition=Q(late_fee_pct__range=(0, 100), late_interest_pct__range=(0, 100))
                & Q(punctuality_pct__gte=0, punctuality_pct__lt=100),
                name="payment_plan_percents",
            ),
        ]


class PaymentPlanLevel(BaseModel):
    """Série atendida pelo plano. As cópias deixam o banco garantir um só plano principal ativo."""

    plan = models.ForeignKey(PaymentPlan, on_delete=models.CASCADE, related_name="levels", db_comment="Plano")
    level_id = models.UUIDField(db_comment="curriculum.CurriculumLevel")
    unit_id = models.UUIDField(db_comment="institution.Unit (cópia)")
    academic_period_id = models.UUIDField(db_comment="institution.AcademicPeriod (cópia)")
    is_active = models.BooleanField(default=True, db_comment="Situação do plano (cópia)")
    is_option = models.BooleanField(default=False, db_comment="Opção da rematrícula (cópia)")

    class Meta:
        db_table = "finance_payment_plan_level"
        db_table_comment = "Séries de cada plano de pagamento"
        constraints = [
            models.UniqueConstraint(fields=["plan", "level_id"], name="payment_plan_level_uniq"),
            models.UniqueConstraint(
                fields=["unit_id", "academic_period_id", "level_id"], condition=Q(is_active=True, is_option=False),
                name="payment_plan_one_active_uniq",
            ),
        ]  # fmt: skip


class EnrollmentAccount(BaseModel):
    """Conta da matrícula: o plano aplicado e quem paga, como eram na geração das parcelas.

    Sem matrícula e sem plano, é a conta dos saldos trazidos do sistema anterior (RF-IMP-003, ADR-0043).
    """

    enrollment_id = models.UUIDField(
        unique=True, null=True, blank=True, db_comment="enrollment.Enrollment; vazio nos saldos importados"
    )
    student_id = models.UUIDField(db_index=True, db_comment="people.Student")
    payer_person_id = models.UUIDField(db_index=True, db_comment="people.Person responsável financeiro")
    unit_id = models.UUIDField(db_index=True, db_comment="institution.Unit atual da matrícula")
    plan = models.ForeignKey(
        PaymentPlan, on_delete=models.PROTECT, null=True, blank=True, related_name="accounts",
        db_comment="Plano; vazio nos saldos importados",
    )  # fmt: skip
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Soma das parcelas geradas")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "enrollment_id": D.PERSONAL, "student_id": D.PERSONAL, "payer_person_id": D.PERSONAL,
        "unit_id": D.PERSONAL, "plan": D.PERSONAL, "total_amount": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_enrollment_account"
        db_table_comment = "Conta financeira de cada matrícula"
        verbose_name = "conta da matrícula"
        constraints = [
            models.CheckConstraint(
                condition=Q(enrollment_id__isnull=False, plan__isnull=False)
                | Q(enrollment_id__isnull=True, plan__isnull=True),
                name="account_enrollment_with_plan",
            ),
            models.UniqueConstraint(
                fields=["student_id", "payer_person_id", "unit_id"], condition=Q(enrollment_id__isnull=True),
                name="account_imported_uniq",
            ),
        ]  # fmt: skip

    @property
    def plan_name(self) -> str:
        return self.plan.name if self.plan else ""

    @property
    def installments_count(self) -> int:
        """Parcelas do plano; zero nos saldos importados."""
        return int(self.plan.installments_count) if self.plan else 0


class Installment(BaseModel):
    """Parcela (título a receber). Vencida é a parcela em aberto com vencimento passado; não há situação própria."""

    class Status(models.TextChoices):
        OPEN = "open", "Em aberto"
        PAID = "paid", "Paga"
        WAIVED = "waived", "Isenta"
        CANCELLED = "cancelled", "Cancelada"

    class CancelSource(models.TextChoices):
        MOVEMENT = "movement", "Movimentação da matrícula"
        MANUAL = "manual", "Financeiro"

    account = models.ForeignKey(
        EnrollmentAccount, on_delete=models.CASCADE, related_name="installments", db_comment="Conta da matrícula"
    )
    sequence = models.PositiveSmallIntegerField(db_comment="Número da parcela no plano")
    description = models.CharField(
        max_length=120, blank=True, db_comment="Descrição do saldo importado; vazia nas parcelas do plano"
    )
    competence = models.DateField(db_comment="Mês de competência (dia 1)")
    due_date = models.DateField(db_comment="Vencimento")
    original_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Valor na geração")
    amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Valor atual, sem descontos e encargos")
    discount_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, db_comment="Bolsas e descontos concedidos, sem o de pontualidade"
    )
    paid_on = models.DateField(null=True, blank=True, db_comment="Data do pagamento vigente")
    paid_amount = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True, db_comment="Valor do pagamento vigente"
    )
    needs_review = models.BooleanField(
        default=False, db_comment="Paga, mas uma movimentação reduziu ou cancelou o que era devido"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_comment="Situação")
    cancel_source = models.CharField(
        max_length=10, choices=CancelSource.choices, blank=True, db_comment="Origem do cancelamento"
    )
    cancel_reason = models.CharField(max_length=1000, blank=True, db_comment="Motivo do cancelamento")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "account": D.PERSONAL, "sequence": D.PERSONAL, "competence": D.PERSONAL, "due_date": D.PERSONAL,
        "original_amount": D.PERSONAL, "amount": D.PERSONAL, "status": D.PERSONAL, "cancel_source": D.PERSONAL,
        "cancel_reason": D.PERSONAL, "discount_amount": D.PERSONAL, "paid_on": D.PERSONAL,
        "paid_amount": D.PERSONAL, "needs_review": D.PERSONAL, "description": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_installment"
        db_table_comment = "Parcelas a receber"
        verbose_name = "parcela"
        ordering = ["due_date", "sequence"]
        constraints = [
            models.UniqueConstraint(fields=["account", "sequence"], name="installment_sequence_uniq"),
            models.CheckConstraint(condition=Q(amount__gte=0, original_amount__gte=0), name="installment_amounts"),
            models.CheckConstraint(
                condition=Q(discount_amount__gte=0, discount_amount__lte=models.F("amount")),
                name="installment_discount_within_amount",
            ),
        ]
        indexes = [models.Index(fields=["status", "due_date"], name="installment_status_due_idx")]

    @property
    def net_amount(self) -> Decimal:
        """Valor devido até o vencimento, sem o desconto de pontualidade."""
        return Decimal(self.amount) - Decimal(self.discount_amount)

    @property
    def label(self) -> str:
        """Como a parcela é chamada nas mensagens. Exige ``account__plan`` carregado."""
        if self.description:
            return str(self.description)
        return f"parcela {self.sequence} de {self.account.installments_count}"


class DiscountType(BaseModel):
    """Tipo de bolsa ou desconto (RF-FIN-003). O percentual é só a sugestão na concessão."""

    class Kind(models.TextChoices):
        SCHOLARSHIP = "scholarship", "Bolsa"
        SIBLINGS = "siblings", "Irmãos"
        AGREEMENT = "agreement", "Convênio"
        COMMERCIAL = "commercial", "Comercial"

    name = models.CharField(max_length=80, unique=True, db_comment="Nome")
    kind = models.CharField(max_length=15, choices=Kind.choices, db_comment="Categoria")
    default_percent = models.DecimalField(max_digits=5, decimal_places=2, db_comment="Percentual sugerido")
    is_active = models.BooleanField(default=True, db_comment="Disponível para novas concessões")

    class Meta:
        db_table = "finance_discount_type"
        db_table_comment = "Tipos de bolsa e desconto"
        verbose_name = "tipo de desconto"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(default_percent__gt=0, default_percent__lte=100), name="discount_type_percent"
            ),
        ]


class DiscountGrant(BaseModel):
    """Bolsa ou desconto de uma matrícula, com alçada (RF-MAT-011, HU-MAT-006)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Aguardando aprovação"
        APPROVED = "approved", "Aprovado"
        REJECTED = "rejected", "Recusado"
        REVOKED = "revoked", "Encerrado"

    enrollment_id = models.UUIDField(db_index=True, db_comment="enrollment.Enrollment, mesmo antes da efetivação")
    student_id = models.UUIDField(db_comment="people.Student")
    unit_id = models.UUIDField(db_comment="institution.Unit atual da matrícula")
    discount_type = models.ForeignKey(
        DiscountType, on_delete=models.PROTECT, related_name="grants", db_comment="Tipo de desconto"
    )
    percent = models.DecimalField(max_digits=5, decimal_places=2, db_comment="Percentual concedido")
    start_month = models.DateField(null=True, blank=True, db_comment="Primeiro mês de competência (vazio: todos)")
    end_month = models.DateField(null=True, blank=True, db_comment="Último mês de competência (vazio: todos)")
    status = models.CharField(max_length=10, choices=Status.choices, db_comment="Situação")
    reason = models.CharField(max_length=1000, db_comment="Justificativa da concessão")
    requested_by = models.UUIDField(db_comment="identity.User que concedeu ou pediu")
    decided_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que aprovou ou recusou")
    decided_at = models.DateTimeField(null=True, blank=True, db_comment="Data da decisão")
    decision_reason = models.CharField(max_length=1000, blank=True, db_comment="Motivo da recusa ou do encerramento")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "enrollment_id": D.PERSONAL, "student_id": D.PERSONAL, "unit_id": D.PERSONAL, "discount_type": D.PERSONAL,
        "percent": D.PERSONAL, "start_month": D.PERSONAL, "end_month": D.PERSONAL, "status": D.PERSONAL,
        "reason": D.PERSONAL, "requested_by": D.PERSONAL, "decided_by": D.PERSONAL, "decided_at": D.PERSONAL,
        "decision_reason": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_discount_grant"
        db_table_comment = "Bolsas e descontos concedidos às matrículas"
        verbose_name = "desconto concedido"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(percent__gt=0, percent__lte=100), name="discount_grant_percent"),
            models.CheckConstraint(condition=~Q(reason=""), name="discount_grant_reason_required"),
        ]
        indexes = [models.Index(fields=["status", "unit_id"], name="discount_grant_status_idx")]


class Charge(BaseModel):
    """Cobrança no gateway: um boleto com PIX, ou só PIX, por parcela (RF-FIN-004, ADR-0041).

    Os valores são uma cópia do que foi enviado. Se a parcela muda, a cobrança é cancelada e outra é emitida.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", "Em emissão"
        ISSUED = "issued", "Emitida"
        FAILED = "failed", "Falha na emissão"
        PAID = "paid", "Paga"
        CANCELLED = "cancelled", "Cancelada"
        REVIEW = "review", "Pagamento a conferir"
        DISMISSED = "dismissed", "Conferida sem baixa"

    class ReviewReason(models.TextChoices):
        AMOUNT = "amount", "Valor pago diferente do devido"
        NOT_OPEN = "not_open", "A parcela não estava em aberto"
        REFUNDED = "refunded", "Pagamento devolvido no gateway"

    CURRENT = (Status.QUEUED, Status.ISSUED, Status.FAILED)

    installment = models.ForeignKey(Installment, on_delete=models.PROTECT, related_name="charges", db_comment="Parcela")
    provider = models.CharField(max_length=60, db_comment="Adaptador do gateway")
    external_id = models.CharField(max_length=100, blank=True, db_comment="Identificador da cobrança no gateway")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED, db_comment="Situação")
    amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Valor enviado, até o vencimento")
    due_date = models.DateField(db_comment="Vencimento enviado")
    late_fee_pct = models.DecimalField(max_digits=5, decimal_places=2, db_comment="Multa enviada, em percentual")
    late_interest_pct = models.DecimalField(max_digits=5, decimal_places=2, db_comment="Juros por mês enviados")
    punctuality_pct = models.DecimalField(max_digits=5, decimal_places=2, db_comment="Pontualidade enviada")
    is_day_only = models.BooleanField(
        default=False, db_comment="PIX de parcela vencida, com os encargos do dia; vale só na data de vencimento"
    )
    pix_payload = models.TextField(blank=True, db_comment="PIX copia e cola")
    digitable_line = models.CharField(max_length=80, blank=True, db_comment="Linha digitável do boleto")
    bank_slip_url = models.URLField(max_length=500, blank=True, db_comment="PDF do boleto no gateway")
    issued_at = models.DateTimeField(null=True, blank=True, db_comment="Data da emissão no gateway")
    received_on = models.DateField(null=True, blank=True, db_comment="Data do pagamento informada pelo gateway")
    received_amount = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True, db_comment="Valor pago informado pelo gateway"
    )
    received_method = models.CharField(max_length=10, blank=True, db_comment="Forma de pagamento usada")
    review_reason = models.CharField(
        max_length=10, choices=ReviewReason.choices, blank=True, db_comment="Por que precisa de conferência"
    )
    resolution = models.CharField(max_length=1000, blank=True, db_comment="Justificativa da conferência")
    attempts = models.PositiveSmallIntegerField(default=0, db_comment="Tentativas seguidas com falha")
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_index=True, db_comment="Próxima ação da varredura")
    provider_cancel_pending = models.BooleanField(default=False, db_comment="Falta cancelar no gateway")
    last_error = models.CharField(max_length=60, blank=True, db_comment="Código do último erro, sem dados pessoais")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "installment": D.PERSONAL, "external_id": D.PERSONAL, "status": D.PERSONAL, "amount": D.PERSONAL,
        "due_date": D.PERSONAL, "pix_payload": D.PERSONAL, "digitable_line": D.PERSONAL, "bank_slip_url": D.PERSONAL,
        "issued_at": D.PERSONAL, "received_on": D.PERSONAL, "received_amount": D.PERSONAL,
        "received_method": D.PERSONAL, "review_reason": D.PERSONAL, "resolution": D.PERSONAL,
        "provider": D.PERSONAL, "late_fee_pct": D.PERSONAL, "late_interest_pct": D.PERSONAL,
        "punctuality_pct": D.PERSONAL, "is_day_only": D.PERSONAL, "attempts": D.PERSONAL,
        "next_attempt_at": D.PERSONAL, "provider_cancel_pending": D.PERSONAL, "last_error": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_charge"
        db_table_comment = "Cobranças emitidas no gateway de pagamento"
        verbose_name = "cobrança"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "external_id"], condition=~Q(external_id=""), name="charge_external_id_uniq"
            ),
            models.UniqueConstraint(
                fields=["installment"], condition=Q(status__in=["queued", "issued", "failed"]),
                name="charge_one_current_uniq",
            ),
            models.CheckConstraint(condition=Q(amount__gt=0), name="charge_amount_positive"),
        ]  # fmt: skip
        indexes = [models.Index(fields=["status"], name="charge_status_idx")]


class Payment(BaseModel):
    """Baixa de uma parcela ou o estorno dela. Lançamentos nunca são alterados (RN-FIN-007)."""

    class Method(models.TextChoices):
        PIX = "pix", "PIX"
        CASH = "cash", "Dinheiro"
        TRANSFER = "transfer", "Transferência"
        CARD = "card", "Cartão"
        CHECK = "check", "Cheque"
        BANK_SLIP = "bank_slip", "Boleto"

    installment = models.ForeignKey(
        Installment, on_delete=models.PROTECT, related_name="payments", db_comment="Parcela"
    )
    reverses = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="reversal",
        db_comment="Pagamento estornado; vazio nas baixas",
    )  # fmt: skip
    charge = models.OneToOneField(
        Charge, on_delete=models.PROTECT, null=True, blank=True, related_name="payment",
        db_comment="Cobrança paga no gateway; uma cobrança gera no máximo uma baixa (RN-FIN-006)",
    )  # fmt: skip
    paid_on = models.DateField(db_comment="Data do pagamento ou do estorno")
    method = models.CharField(max_length=10, choices=Method.choices, db_comment="Forma de pagamento")
    net_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Parcela já com bolsas e descontos")
    punctuality_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Desconto de pontualidade")
    fee_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Multa")
    interest_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Juros")
    amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Total; negativo no estorno")
    waived_charges = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, db_comment="Multa e juros dispensados"
    )
    surplus_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, db_comment="Recebido a mais no gateway, a devolver"
    )
    note = models.CharField(max_length=1000, blank=True, db_comment="Observação, motivo da dispensa ou do estorno")
    recorded_by = models.UUIDField(null=True, blank=True, db_comment="identity.User; vazio na baixa automática")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "installment": D.PERSONAL, "reverses": D.PERSONAL, "paid_on": D.PERSONAL, "method": D.PERSONAL,
        "net_amount": D.PERSONAL, "punctuality_amount": D.PERSONAL, "fee_amount": D.PERSONAL,
        "interest_amount": D.PERSONAL, "amount": D.PERSONAL, "waived_charges": D.PERSONAL, "note": D.PERSONAL,
        "recorded_by": D.PERSONAL, "charge": D.PERSONAL, "surplus_amount": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_payment"
        db_table_comment = "Pagamentos e estornos das parcelas"
        verbose_name = "pagamento"
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(reverses__isnull=True, amount__gt=0) | Q(reverses__isnull=False, amount__lt=0),
                name="payment_sign",
            ),
        ]


class DunningStep(BaseModel):
    """Etapa da régua de cobrança (RF-FIN-008, HU-FIN-005). Vale para a escola inteira."""

    offset_days = models.SmallIntegerField(
        unique=True, db_comment="Dias em relação ao vencimento: negativo antes, zero no dia, positivo depois"
    )
    subject = models.CharField(max_length=120, db_comment="Assunto do e-mail")
    message = models.CharField(max_length=1000, db_comment="Texto da escola, antes da lista de parcelas")
    is_active = models.BooleanField(default=False, db_comment="Envia sozinha")

    class Meta:
        db_table = "finance_dunning_step"
        db_table_comment = "Etapas da régua de cobrança"
        verbose_name = "etapa da régua"
        ordering = ["offset_days"]


class DunningNotice(BaseModel):
    """Lembrete de uma parcela, automático ou pedido pelo Financeiro. O texto não é guardado aqui."""

    class Outcome(models.TextChoices):
        SENT = "sent", "Enviado"
        NO_ACCESS = "no_access", "Sem acesso ao portal"
        MUTED = "muted", "Avisos desligados"

    step = models.ForeignKey(
        DunningStep, on_delete=models.SET_NULL, null=True, blank=True, related_name="notices",
        db_comment="Etapa; vazia no lembrete manual ou se a etapa foi excluída",
    )  # fmt: skip
    offset_days = models.SmallIntegerField(
        null=True, blank=True, db_comment="Dias da etapa no envio (cópia); vazio no lembrete manual"
    )
    installment = models.ForeignKey(Installment, on_delete=models.CASCADE, related_name="notices", db_comment="Parcela")
    due_date = models.DateField(db_comment="Vencimento no envio; se mudar, a régua recomeça")
    batch_id = models.UUIDField(db_index=True, db_comment="Mensagem que reuniu as parcelas do mesmo responsável")
    outcome = models.CharField(max_length=10, choices=Outcome.choices, db_comment="Resultado")
    sent_on = models.DateField(db_comment="Dia do lembrete")
    requested_by = models.UUIDField(null=True, blank=True, db_comment="identity.User; vazio na régua automática")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "step": D.PERSONAL, "offset_days": D.PERSONAL, "installment": D.PERSONAL, "due_date": D.PERSONAL,
        "batch_id": D.PERSONAL, "outcome": D.PERSONAL, "sent_on": D.PERSONAL, "requested_by": D.PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_dunning_notice"
        db_table_comment = "Lembretes de pagamento, por parcela"
        verbose_name = "lembrete"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["installment", "offset_days", "due_date"], condition=Q(offset_days__isnull=False),
                name="dunning_notice_once_uniq",
            ),
        ]  # fmt: skip
        indexes = [models.Index(fields=["sent_on"], name="dunning_notice_day_idx")]


class Supplier(BaseModel):
    """Fornecedor ou prestador. Vale para a escola inteira (RF-FIN-010, ADR-0052). Não guarda dados bancários."""

    name = models.CharField(max_length=150, db_comment="Nome ou razão social")
    document = models.CharField(max_length=14, blank=True, db_comment="CNPJ ou CPF, sem máscara")
    email = models.EmailField(blank=True, db_comment="E-mail de contato")
    phone = models.CharField(max_length=20, blank=True, db_comment="Telefone de contato")
    note = models.CharField(max_length=500, blank=True, db_comment="Observação")
    is_active = models.BooleanField(default=True, db_comment="Disponível para novas contas")

    # Pode ser pessoa física: tratado como dado pessoal sempre.
    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "name": D.PERSONAL, "document": D.PERSONAL, "email": D.PERSONAL, "phone": D.PERSONAL, "note": D.PERSONAL,
        "is_active": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_supplier"
        db_table_comment = "Fornecedores e prestadores"
        verbose_name = "fornecedor"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["document"], condition=~Q(document=""), name="supplier_document_uniq"),
        ]


class ExpenseCategory(BaseModel):
    """Categoria de despesa (aluguel, energia, material). Vale para a escola inteira."""

    name = models.CharField(max_length=80, unique=True, db_comment="Nome da categoria")
    is_active = models.BooleanField(default=True, db_comment="Disponível para novas contas")

    class Meta:
        db_table = "finance_expense_category"
        db_table_comment = "Categorias de despesa"
        verbose_name = "categoria de despesa"
        ordering = ["name"]


class Payable(BaseModel):
    """Conta a pagar (RF-FIN-010, ADR-0052). "Vencida" é calculada, como na parcela."""

    class Status(models.TextChoices):
        PENDING = "pending", "Aguardando aprovação"
        OPEN = "open", "A pagar"
        PAID = "paid", "Paga"
        REJECTED = "rejected", "Recusada"
        CANCELLED = "cancelled", "Cancelada"

    unit_id = models.UUIDField(db_index=True, db_comment="institution.Unit que assume a despesa")
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="payables", db_comment="Fornecedor")
    category = models.ForeignKey(
        ExpenseCategory, on_delete=models.PROTECT, related_name="payables", db_comment="Categoria de despesa"
    )
    description = models.CharField(max_length=200, db_comment="Do que se trata")
    document_number = models.CharField(max_length=60, blank=True, db_comment="Número da nota ou do boleto")
    competence = models.DateField(db_comment="Mês da despesa (dia 1)")
    due_date = models.DateField(db_comment="Vencimento")
    amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Valor da conta")
    status = models.CharField(max_length=10, choices=Status.choices, db_comment="Situação")
    series_id = models.UUIDField(db_index=True, db_comment="Contas lançadas juntas; a decisão vale para todas")
    sequence = models.PositiveSmallIntegerField(default=1, db_comment="Número da conta no lançamento")
    series_count = models.PositiveSmallIntegerField(default=1, db_comment="Quantas contas o lançamento gerou")
    requested_by = models.UUIDField(db_comment="identity.User que lançou ou mudou o valor")
    decided_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que aprovou ou recusou")
    decided_at = models.DateTimeField(null=True, blank=True, db_comment="Momento da decisão")
    status_reason = models.CharField(max_length=1000, blank=True, db_comment="Motivo da recusa ou do cancelamento")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "supplier": D.PERSONAL, "description": D.PERSONAL, "requested_by": D.PERSONAL, "decided_by": D.PERSONAL,
        "status_reason": D.PERSONAL, "unit_id": D.NON_PERSONAL, "category": D.NON_PERSONAL,
        "document_number": D.NON_PERSONAL,
        "competence": D.NON_PERSONAL, "due_date": D.NON_PERSONAL, "amount": D.NON_PERSONAL, "status": D.NON_PERSONAL,
        "series_id": D.NON_PERSONAL, "sequence": D.NON_PERSONAL, "series_count": D.NON_PERSONAL,
        "decided_at": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_payable"
        db_table_comment = "Contas a pagar"
        verbose_name = "conta a pagar"
        ordering = ["due_date", "created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="payable_amount_positive"),
            models.UniqueConstraint(fields=["series_id", "sequence"], name="payable_series_uniq"),
        ]
        indexes = [models.Index(fields=["status", "due_date"], name="payable_status_due_idx")]


class PayablePayment(BaseModel):
    """Pagamento de uma conta ou o estorno dele. Lançamentos nunca são alterados (RN-FIN-007)."""

    payable = models.ForeignKey(Payable, on_delete=models.PROTECT, related_name="payments", db_comment="Conta")
    reverses = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="reversal",
        db_comment="Pagamento estornado; vazio nos pagamentos",
    )  # fmt: skip
    paid_on = models.DateField(db_index=True, db_comment="Data do pagamento ou do estorno")
    method = models.CharField(max_length=10, choices=Payment.Method.choices, db_comment="Forma de pagamento")
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Desconto obtido")
    charges_amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Multa e juros pagos")
    amount = models.DecimalField(max_digits=12, decimal_places=2, db_comment="Total pago; negativo no estorno")
    note = models.CharField(max_length=1000, blank=True, db_comment="Observação ou motivo do estorno")
    recorded_by = models.UUIDField(db_comment="identity.User")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "note": D.PERSONAL, "recorded_by": D.PERSONAL, "payable": D.NON_PERSONAL, "reverses": D.NON_PERSONAL,
        "paid_on": D.NON_PERSONAL, "method": D.NON_PERSONAL, "discount_amount": D.NON_PERSONAL,
        "charges_amount": D.NON_PERSONAL, "amount": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "finance_payable_payment"
        db_table_comment = "Pagamentos e estornos das contas a pagar"
        verbose_name = "pagamento de conta"
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(reverses__isnull=True, amount__gt=0) | Q(reverses__isnull=False, amount__lt=0),
                name="payable_payment_sign",
            ),
        ]
