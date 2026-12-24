"""Serializers do Financeiro."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.finance.installments import REASON_MAX
from apps.finance.models import ChangePolicy, Installment, PaymentPlan
from apps.finance.plans import MAX_DAY, MAX_INSTALLMENTS

MONEY: dict[str, Any] = {"max_digits": 12, "decimal_places": 2}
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
    is_active = serializers.BooleanField(default=True)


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
    is_active = serializers.BooleanField()
    is_in_use = serializers.BooleanField()
    levels = FinanceOptionSerializer(many=True)


class PlanPreviewLineSerializer(serializers.Serializer):  # type: ignore[type-arg]
    sequence = serializers.IntegerField()
    competence = serializers.DateField()
    due_date = serializers.DateField()
    amount = serializers.DecimalField(**MONEY)


class InstallmentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    enrollment_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    payer_name = serializers.CharField()
    unit_name = serializers.CharField()
    plan_name = serializers.CharField()
    sequence = serializers.IntegerField()
    installments_count = serializers.IntegerField()
    competence = serializers.DateField()
    due_date = serializers.DateField()
    original_amount = serializers.DecimalField(**MONEY)
    amount = serializers.DecimalField(**MONEY)
    status = serializers.ChoiceField(Installment.Status.choices)
    is_overdue = serializers.BooleanField()
    cancel_label = serializers.CharField(allow_blank=True)
    cancel_reason = serializers.CharField(allow_blank=True)
    can_manage = serializers.BooleanField()


class InstallmentTotalsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    open_count = serializers.IntegerField()
    open_amount = serializers.DecimalField(**MONEY)
    overdue_count = serializers.IntegerField()
    overdue_amount = serializers.DecimalField(**MONEY)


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


class EnrollmentFinanceSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Parcelas de uma matrícula. Sem plano aplicado, a lista vem vazia."""

    plan_name = serializers.CharField(allow_blank=True)
    payer_name = serializers.CharField(allow_blank=True)
    can_manage = serializers.BooleanField()
    installments = InstallmentSerializer(many=True)
