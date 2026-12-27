"""Serializers do Financeiro."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.finance.calc import ZERO
from apps.finance.discounts import REASON_MAX
from apps.finance.dunning import MAX_OFFSET, MIN_OFFSET
from apps.finance.models import (
    ChangePolicy,
    Charge,
    DiscountGrant,
    DiscountType,
    DunningNotice,
    Installment,
    Payment,
    PaymentPlan,
    Stacking,
)
from apps.finance.plans import MAX_DAY, MAX_INSTALLMENTS

MONEY: dict[str, Any] = {"max_digits": 12, "decimal_places": 2}
PERCENT: dict[str, Any] = {"max_digits": 5, "decimal_places": 2, "min_value": 0, "max_value": 100}
GENERATE_LIMIT = 200


class FinanceOptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()


class PlanPeriodOptionSerializer(FinanceOptionSerializer):
    unit_id = serializers.UUIDField()
    start_date = serializers.DateField()


class PlanCurriculumSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()
    levels = FinanceOptionSerializer(many=True)


class PlanOptionsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    units = FinanceOptionSerializer(many=True)
    periods = PlanPeriodOptionSerializer(many=True)
    curricula = PlanCurriculumSerializer(many=True)


class PlanTermsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Condições que definem o valor e o vencimento de cada parcela."""

    total_amount = serializers.DecimalField(**MONEY, min_value=0)
    installments_count = serializers.IntegerField(min_value=1, max_value=MAX_INSTALLMENTS)
    first_month = serializers.DateField()
    due_day = serializers.IntegerField(min_value=1, max_value=MAX_DAY)


class PaymentPlanInputSerializer(PlanTermsSerializer):
    unit_id = serializers.UUIDField()
    academic_period_id = serializers.UUIDField()
    name = serializers.CharField(max_length=100)
    level_ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=100)
    first_on_enrollment = serializers.BooleanField(default=False)
    late_entry = serializers.ChoiceField(PaymentPlan.LateEntry.choices, default=PaymentPlan.LateEntry.REMAINING)
    exit_policy = serializers.ChoiceField(ChangePolicy.choices, default=ChangePolicy.CANCEL_FUTURE)
    lock_policy = serializers.ChoiceField(ChangePolicy.choices, default=ChangePolicy.CANCEL_FUTURE)
    late_fee_pct = serializers.DecimalField(**PERCENT, default=ZERO)
    late_interest_pct = serializers.DecimalField(**PERCENT, default=ZERO)
    punctuality_pct = serializers.DecimalField(**PERCENT, default=ZERO)
    stacking = serializers.ChoiceField(Stacking.choices, default=Stacking.HIGHEST)
    is_active = serializers.BooleanField(default=True)
    is_option = serializers.BooleanField(
        default=False, help_text="Opção que a família escolhe na rematrícula; não vale sem escolha"
    )


class PaymentPlanSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    academic_period_id = serializers.UUIDField()
    period_name = serializers.CharField()
    name = serializers.CharField()
    total_amount = serializers.DecimalField(**MONEY)
    installments_count = serializers.IntegerField()
    installment_amount = serializers.DecimalField(**MONEY)
    first_month = serializers.DateField()
    due_day = serializers.IntegerField()
    first_on_enrollment = serializers.BooleanField()
    late_entry = serializers.ChoiceField(PaymentPlan.LateEntry.choices)
    exit_policy = serializers.ChoiceField(ChangePolicy.choices)
    lock_policy = serializers.ChoiceField(ChangePolicy.choices)
    late_fee_pct = serializers.DecimalField(**PERCENT)
    late_interest_pct = serializers.DecimalField(**PERCENT)
    punctuality_pct = serializers.DecimalField(**PERCENT)
    stacking = serializers.ChoiceField(Stacking.choices)
    is_active = serializers.BooleanField()
    is_option = serializers.BooleanField()
    is_in_use = serializers.BooleanField(help_text="Tem parcelas geradas ou já foi escolhido por uma família")
    levels = FinanceOptionSerializer(many=True)


class PlanPreviewLineSerializer(serializers.Serializer):  # type: ignore[type-arg]
    sequence = serializers.IntegerField()
    competence = serializers.DateField()
    due_date = serializers.DateField()
    amount = serializers.DecimalField(**MONEY)


class InstallmentChargeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Cobrança em vigor ou pagamento a conferir."""

    id = serializers.UUIDField()
    status = serializers.ChoiceField(Charge.Status.choices)
    error = serializers.CharField(allow_blank=True)
    is_day_only = serializers.BooleanField()
    can_simulate = serializers.BooleanField()


class InstallmentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    enrollment_id = serializers.UUIDField(allow_null=True, help_text="Nulo nos saldos importados")
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    payer_name = serializers.CharField()
    unit_name = serializers.CharField()
    plan_name = serializers.CharField()
    sequence = serializers.IntegerField()
    installments_count = serializers.IntegerField()
    description = serializers.CharField(allow_blank=True, help_text="Só nos saldos importados")
    competence = serializers.DateField()
    due_date = serializers.DateField()
    original_amount = serializers.DecimalField(**MONEY)
    amount = serializers.DecimalField(**MONEY)
    discount_amount = serializers.DecimalField(**MONEY)
    net_amount = serializers.DecimalField(**MONEY, help_text="Valor até o vencimento, sem a pontualidade")
    due_today = serializers.DecimalField(
        **MONEY, allow_null=True, help_text="Valor para pagar hoje, com pontualidade ou encargos; nulo se não em aberto"
    )
    paid_on = serializers.DateField(allow_null=True)
    paid_amount = serializers.DecimalField(**MONEY, allow_null=True)
    needs_review = serializers.BooleanField()
    status = serializers.ChoiceField(Installment.Status.choices)
    is_overdue = serializers.BooleanField()
    cancel_label = serializers.CharField(allow_blank=True)
    cancel_reason = serializers.CharField(allow_blank=True)
    can_manage = serializers.BooleanField()
    can_receive = serializers.BooleanField()
    can_reverse = serializers.BooleanField()
    charge = InstallmentChargeSerializer(allow_null=True)
    can_charge = serializers.BooleanField(help_text="Dá para emitir boleto e PIX agora")


class InstallmentTotalsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    open_count = serializers.IntegerField()
    open_amount = serializers.DecimalField(**MONEY)
    overdue_count = serializers.IntegerField()
    overdue_amount = serializers.DecimalField(**MONEY)
    paid_count = serializers.IntegerField()
    paid_amount = serializers.DecimalField(**MONEY)
    review_count = serializers.IntegerField()


class InstallmentPageSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Página de parcelas, com os totais do filtro inteiro."""

    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = InstallmentSerializer(many=True)
    totals = InstallmentTotalsSerializer()
    units = FinanceOptionSerializer(many=True)


class InstallmentDueDateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    due_date = serializers.DateField()
    reason = serializers.CharField(max_length=REASON_MAX)


class InstallmentCancelSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=REASON_MAX)


class PendingEnrollmentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Matrícula ativa sem parcelas. ``has_plan``: já dá para gerar."""

    enrollment_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    unit_name = serializers.CharField()
    period_name = serializers.CharField()
    level_name = serializers.CharField()
    confirmed_on = serializers.DateField()
    has_plan = serializers.BooleanField()


class PendingListSerializer(serializers.Serializer):  # type: ignore[type-arg]
    total = serializers.IntegerField()
    ready_total = serializers.IntegerField()
    can_manage = serializers.BooleanField()
    items = PendingEnrollmentSerializer(many=True)


class GenerateInstallmentsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    enrollment_ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=GENERATE_LIMIT)
    start_month = serializers.DateField(required=False, allow_null=True, help_text="Primeiro mês cobrado")


class GenerateInstallmentsResultSerializer(serializers.Serializer):  # type: ignore[type-arg]
    generated = serializers.IntegerField()
    skipped = serializers.IntegerField()


class DiscountTypeInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=80)
    kind = serializers.ChoiceField(DiscountType.Kind.choices)
    default_percent = serializers.DecimalField(**PERCENT)
    is_active = serializers.BooleanField(default=True)


class DiscountTypeSerializer(DiscountTypeInputSerializer):
    id = serializers.UUIDField()


class DiscountGrantInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    discount_type_id = serializers.UUIDField()
    percent = serializers.DecimalField(**PERCENT)
    start_month = serializers.DateField(required=False, allow_null=True)
    end_month = serializers.DateField(required=False, allow_null=True)
    reason = serializers.CharField(max_length=REASON_MAX)


class DiscountGrantSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    enrollment_id = serializers.UUIDField()
    student_name = serializers.CharField(allow_blank=True)
    registration_number = serializers.CharField(allow_blank=True)
    unit_name = serializers.CharField(allow_blank=True)
    type_name = serializers.CharField()
    percent = serializers.DecimalField(**PERCENT)
    total_percent = serializers.DecimalField(
        **PERCENT, allow_null=True, help_text="Desconto total da matrícula se este for aprovado; só nos pendentes"
    )
    start_month = serializers.DateField(allow_null=True)
    end_month = serializers.DateField(allow_null=True)
    status = serializers.ChoiceField(DiscountGrant.Status.choices)
    reason = serializers.CharField()
    decision_reason = serializers.CharField(allow_blank=True)
    requested_by_name = serializers.CharField(allow_blank=True)
    created_at = serializers.DateTimeField()
    can_decide = serializers.BooleanField()
    can_revoke = serializers.BooleanField()


class DiscountDecisionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    approve = serializers.BooleanField()
    reason = serializers.CharField(max_length=REASON_MAX, required=False, allow_blank=True, default="")


class DiscountRevokeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    from_month = serializers.DateField(help_text="Primeiro mês sem o desconto")
    reason = serializers.CharField(max_length=REASON_MAX)


class PaymentQuoteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    net = serializers.DecimalField(**MONEY)
    punctuality = serializers.DecimalField(**MONEY)
    fee = serializers.DecimalField(**MONEY)
    interest = serializers.DecimalField(**MONEY)
    total = serializers.DecimalField(**MONEY)


class PaymentInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    paid_on = serializers.DateField()
    method = serializers.ChoiceField(Payment.Method.choices)
    expected_total = serializers.DecimalField(**MONEY, help_text="Total mostrado na tela")
    waive_charges = serializers.BooleanField(default=False)
    note = serializers.CharField(max_length=REASON_MAX, required=False, allow_blank=True, default="")


class PaymentReversalSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=REASON_MAX)


class ChargeAttentionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    status = serializers.ChoiceField([Charge.Status.REVIEW.value, Charge.Status.FAILED.value])
    review_reason = serializers.ChoiceField(Charge.ReviewReason.choices, allow_blank=True)
    error = serializers.CharField(allow_blank=True)
    enrollment_id = serializers.UUIDField(allow_null=True)
    installment_id = serializers.UUIDField()
    student_name = serializers.CharField(allow_blank=True)
    payer_name = serializers.CharField(allow_blank=True)
    unit_name = serializers.CharField(allow_blank=True)
    sequence = serializers.IntegerField()
    description = serializers.CharField(allow_blank=True, help_text="Só nos saldos importados")
    due_date = serializers.DateField()
    installment_status = serializers.ChoiceField(Installment.Status.choices)
    received_on = serializers.DateField(allow_null=True)
    received_amount = serializers.DecimalField(**MONEY, allow_null=True)
    expected_amount = serializers.DecimalField(
        **MONEY, allow_null=True, help_text="Devido na data do pagamento; nulo se a parcela não está em aberto"
    )
    can_accept = serializers.BooleanField()


class ChargeResolutionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    accept = serializers.BooleanField(help_text="Dá baixa (ou estorna o devolvido); falso só encerra a conferência")
    reason = serializers.CharField(max_length=REASON_MAX)


class ChargeSimulateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    amount = serializers.DecimalField(**MONEY, min_value=0, required=False)


class GatewayInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    provider = serializers.CharField(max_length=60)
    is_sandbox = serializers.BooleanField(default=True)
    api_key = serializers.CharField(max_length=500, allow_blank=True, default="", write_only=True)


class GatewaySerializer(serializers.Serializer):  # type: ignore[type-arg]
    provider = serializers.CharField(allow_blank=True, help_text="Vazio se não configurado")
    is_sandbox = serializers.BooleanField()
    webhook_path = serializers.CharField(allow_blank=True)
    webhook_secret = serializers.CharField(allow_blank=True, help_text="Só na resposta em que foi criado")
    providers = serializers.ListField(child=serializers.CharField())
    production_allowed = serializers.BooleanField()


class PortalInstallmentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    student_id = serializers.UUIDField()
    period_name = serializers.CharField(allow_blank=True)
    sequence = serializers.IntegerField()
    installments_count = serializers.IntegerField()
    description = serializers.CharField(allow_blank=True, help_text="Só nos saldos importados")
    competence = serializers.DateField()
    due_date = serializers.DateField()
    net_amount = serializers.DecimalField(**MONEY)
    punctuality_amount = serializers.DecimalField(**MONEY, help_text="Desconto se pagar até o vencimento")
    charges_amount = serializers.DecimalField(**MONEY, help_text="Multa e juros até hoje")
    due_today = serializers.DecimalField(**MONEY, allow_null=True)
    late_fee_pct = serializers.DecimalField(**PERCENT)
    late_interest_pct = serializers.DecimalField(**PERCENT)
    status = serializers.ChoiceField(Installment.Status.choices)
    is_overdue = serializers.BooleanField()
    paid_on = serializers.DateField(allow_null=True)
    paid_amount = serializers.DecimalField(**MONEY, allow_null=True)
    charge_state = serializers.ChoiceField(["none", "available", "queued", "ready", "failed", "review", "unavailable"])


class PortalInstallmentDetailSerializer(PortalInstallmentSerializer):
    charge_error = serializers.CharField(allow_blank=True)
    pix_payload = serializers.CharField(allow_blank=True)
    pix_qr = serializers.CharField(allow_blank=True, help_text="Imagem SVG como data URI")
    digitable_line = serializers.CharField(allow_blank=True)
    bank_slip_url = serializers.CharField(allow_blank=True)
    is_day_only = serializers.BooleanField(help_text="O PIX vale só hoje")


class EnrollmentFinanceSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Parcelas de uma matrícula. Sem plano aplicado, a lista vem vazia."""

    plan_name = serializers.CharField(allow_blank=True)
    payer_name = serializers.CharField(allow_blank=True)
    can_manage = serializers.BooleanField()
    can_grant = serializers.BooleanField()
    approval_limit = serializers.DecimalField(**PERCENT)
    discount_types = DiscountTypeSerializer(many=True)
    discounts = DiscountGrantSerializer(many=True)
    installments = InstallmentSerializer(many=True)


class DelinquencyBucketSerializer(serializers.Serializer):  # type: ignore[type-arg]
    amount = serializers.DecimalField(**MONEY)
    installments = serializers.IntegerField()


class DebtorNoticeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    sent_on = serializers.DateField()
    outcome = serializers.ChoiceField(DunningNotice.Outcome.choices)


class DebtorSerializer(serializers.Serializer):  # type: ignore[type-arg]
    payer_id = serializers.UUIDField()
    payer_name = serializers.CharField(allow_blank=True)
    students = serializers.ListField(child=serializers.CharField())
    installments = serializers.IntegerField()
    amount = serializers.DecimalField(**MONEY, help_text="Sem multa e juros")
    updated_amount = serializers.DecimalField(**MONEY, help_text="Para pagamento hoje")
    max_delay = serializers.IntegerField(help_text="Dias da parcela mais atrasada")
    last_notice = DebtorNoticeSerializer(allow_null=True)
    can_remind = serializers.BooleanField()


class DelinquencySerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Resumo do filtro inteiro e a página de responsáveis."""

    amount = serializers.DecimalField(**MONEY)
    updated_amount = serializers.DecimalField(**MONEY)
    installments = serializers.IntegerField()
    rate = serializers.DecimalField(
        max_digits=4, decimal_places=1, allow_null=True,
        help_text="Percentual vencido e não pago do que venceu em 12 meses, sem os saldos importados",
    )  # fmt: skip
    buckets = DelinquencyBucketSerializer(many=True, help_text="1 a 30, 31 a 60, 61 a 90 e mais de 90 dias")
    count = serializers.IntegerField(help_text="Responsáveis com parcela vencida")
    results = DebtorSerializer(many=True)
    units = FinanceOptionSerializer(many=True)


class FinanceMonthSerializer(serializers.Serializer):  # type: ignore[type-arg]
    month = serializers.DateField(help_text="Primeiro dia do mês")
    expected = serializers.DecimalField(**MONEY, help_text="Parcelas que vencem no mês, com bolsas e descontos")
    received = serializers.DecimalField(**MONEY, help_text="Pagamentos do mês, menos estornos")


class ReminderResultSerializer(serializers.Serializer):  # type: ignore[type-arg]
    outcome = serializers.ChoiceField(DunningNotice.Outcome.choices)


class DunningStepInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    offset_days = serializers.IntegerField(min_value=MIN_OFFSET, max_value=MAX_OFFSET)
    subject = serializers.CharField(max_length=120)
    message = serializers.CharField(max_length=1000)
    is_active = serializers.BooleanField(default=False)


class DunningStepSerializer(DunningStepInputSerializer):
    id = serializers.UUIDField()


class DunningSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Régua da escola, horário de contato e o resultado dos últimos 30 dias, em parcelas avisadas."""

    steps = DunningStepSerializer(many=True)
    start_hour = serializers.IntegerField()
    end_hour = serializers.IntegerField()
    weekdays_only = serializers.BooleanField()
    sent = serializers.IntegerField()
    no_access = serializers.IntegerField()
    muted = serializers.IntegerField()
