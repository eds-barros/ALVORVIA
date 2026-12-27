"""Serializers das contas a pagar e do fluxo de caixa (RF-FIN-010, ADR-0052)."""

from __future__ import annotations

from rest_framework import serializers

from apps.finance import payables
from apps.finance.api.serializers import MONEY, FinanceOptionSerializer
from apps.finance.calc import ZERO
from apps.finance.discounts import REASON_MAX
from apps.finance.models import Payable, Payment

MODES = [(payables.REPEAT, "Repetir o valor todo mês"), (payables.SPLIT, "Dividir o valor em parcelas")]


class SupplierInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=150)
    document = serializers.CharField(max_length=20, allow_blank=True, default="", help_text="CNPJ ou CPF")
    email = serializers.EmailField(allow_blank=True, default="")
    phone = serializers.CharField(max_length=20, allow_blank=True, default="")
    note = serializers.CharField(max_length=500, allow_blank=True, default="")
    is_active = serializers.BooleanField(default=True)


class SupplierSerializer(SupplierInputSerializer):
    id = serializers.UUIDField()


class ExpenseCategoryInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=80)
    is_active = serializers.BooleanField(default=True)


class ExpenseCategorySerializer(ExpenseCategoryInputSerializer):
    id = serializers.UUIDField()


class PayableLimitSerializer(FinanceOptionSerializer):
    approval_limit = serializers.DecimalField(**MONEY, help_text="Acima deste total, a Direção aprova")


class PayableOptionsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    units = PayableLimitSerializer(many=True)
    suppliers = FinanceOptionSerializer(many=True)
    categories = FinanceOptionSerializer(many=True)


class PayableUpdateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    supplier_id = serializers.UUIDField()
    category_id = serializers.UUIDField()
    description = serializers.CharField(max_length=200)
    document_number = serializers.CharField(max_length=60, allow_blank=True, default="")
    competence = serializers.DateField(
        required=False, allow_null=True, help_text="Mês da despesa; o do vencimento, se vazio"
    )
    due_date = serializers.DateField()
    amount = serializers.DecimalField(**MONEY)
    confirm_duplicate = serializers.BooleanField(default=False)


class PayableInputSerializer(PayableUpdateSerializer):
    count = serializers.IntegerField(min_value=1, max_value=payables.MAX_SERIES, default=1)
    mode = serializers.ChoiceField(MODES, default=payables.REPEAT)


class PayableSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    supplier_id = serializers.UUIDField()
    supplier_name = serializers.CharField()
    category_id = serializers.UUIDField()
    category_name = serializers.CharField()
    description = serializers.CharField()
    document_number = serializers.CharField(allow_blank=True)
    competence = serializers.DateField()
    due_date = serializers.DateField()
    amount = serializers.DecimalField(**MONEY)
    status = serializers.ChoiceField(Payable.Status.choices)
    is_overdue = serializers.BooleanField()
    sequence = serializers.IntegerField()
    series_count = serializers.IntegerField()
    series_total = serializers.DecimalField(
        **MONEY, allow_null=True, help_text="Total do lançamento que a decisão alcança; só nas pendentes"
    )
    status_reason = serializers.CharField(allow_blank=True)
    requested_by_name = serializers.CharField(allow_blank=True)
    decided_by_name = serializers.CharField(allow_blank=True)
    paid_on = serializers.DateField(allow_null=True)
    paid_amount = serializers.DecimalField(**MONEY, allow_null=True)
    can_edit = serializers.BooleanField()
    can_pay = serializers.BooleanField()
    can_reverse = serializers.BooleanField()
    can_decide = serializers.BooleanField()


class PayableTotalsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unpaid_count = serializers.IntegerField()
    unpaid_amount = serializers.DecimalField(**MONEY)
    overdue_count = serializers.IntegerField()
    overdue_amount = serializers.DecimalField(**MONEY)
    pending_count = serializers.IntegerField()
    pending_amount = serializers.DecimalField(**MONEY)


class PayablePageSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Página de contas, com os totais do filtro inteiro."""

    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = PayableSerializer(many=True)
    totals = PayableTotalsSerializer()
    units = FinanceOptionSerializer(many=True)
    categories = FinanceOptionSerializer(many=True)


class PayableDecisionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    approve = serializers.BooleanField()
    expected_total = serializers.DecimalField(**MONEY, help_text="Total do lançamento mostrado na tela")
    reason = serializers.CharField(max_length=REASON_MAX, allow_blank=True, default="")


class PayableCancelSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=REASON_MAX)
    include_next = serializers.BooleanField(default=False, help_text="Cancela também as seguintes do lançamento")


class PayablePaymentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    paid_on = serializers.DateField()
    method = serializers.ChoiceField(Payment.Method.choices)
    expected_amount = serializers.DecimalField(**MONEY)
    discount_amount = serializers.DecimalField(**MONEY, min_value=0, default=ZERO)
    charges_amount = serializers.DecimalField(**MONEY, min_value=0, default=ZERO)
    note = serializers.CharField(max_length=REASON_MAX, allow_blank=True, default="")


class PayableReversalSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=REASON_MAX)


class CashFlowMonthSerializer(serializers.Serializer):  # type: ignore[type-arg]
    month = serializers.DateField()
    received = serializers.DecimalField(**MONEY)
    to_receive = serializers.DecimalField(**MONEY, help_text="Vence no mês e segue em aberto")
    paid = serializers.DecimalField(**MONEY)
    to_pay = serializers.DecimalField(**MONEY, help_text="Vence no mês e segue sem pagamento")
    realized = serializers.DecimalField(**MONEY)
    projected = serializers.DecimalField(**MONEY)


class CashFlowCategorySerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField()
    amount = serializers.DecimalField(**MONEY)


class CashFlowSerializer(serializers.Serializer):  # type: ignore[type-arg]
    months = CashFlowMonthSerializer(many=True)
    categories = CashFlowCategorySerializer(many=True)
    units = FinanceOptionSerializer(many=True)
