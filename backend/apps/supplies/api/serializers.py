"""Serializers do almoxarifado."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.supplies.models import StockItem, StockMovement, SupplyRequest

#: Até 999.999,999 por lançamento: o saldo acumulado cabe com folga na coluna.
AMOUNT: dict[str, Any] = {"max_digits": 9, "decimal_places": 3, "min_value": 0}
TOTAL: dict[str, Any] = {"max_digits": 12, "decimal_places": 3}
WRITABLE_KINDS = [c for c in StockMovement.Kind.choices if c[0] != StockMovement.Kind.REQUEST]


class SupplyOptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()


class StockItemInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=120)
    category = serializers.CharField(max_length=60, allow_blank=True, default="")
    measure = serializers.ChoiceField(choices=StockItem.Measure.choices)
    is_active = serializers.BooleanField(default=True)


class StockItemSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()
    category = serializers.CharField()
    measure = serializers.ChoiceField(choices=StockItem.Measure.choices)
    is_active = serializers.BooleanField()


class StockLocationInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    name = serializers.CharField(max_length=80)
    is_active = serializers.BooleanField(default=True)


class StockLocationSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    name = serializers.CharField()
    is_active = serializers.BooleanField()


class StockLevelSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    item = StockItemSerializer()
    location_id = serializers.UUIDField()
    location_name = serializers.CharField()
    unit_name = serializers.CharField()
    quantity = serializers.DecimalField(**TOTAL)
    minimum = serializers.DecimalField(**TOTAL)
    is_low = serializers.BooleanField(help_text="Saldo igual ou menor que o mínimo")
    can_manage = serializers.BooleanField()


class StockTotalsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    low = serializers.IntegerField(help_text="Itens a repor, por local")
    empty = serializers.IntegerField(help_text="Itens sem saldo, por local")
    pending_requests = serializers.IntegerField()


class StockPageSerializer(serializers.Serializer):  # type: ignore[type-arg]
    count = serializers.IntegerField()
    next = serializers.CharField(allow_null=True)
    previous = serializers.CharField(allow_null=True)
    results = StockLevelSerializer(many=True)
    totals = StockTotalsSerializer()
    categories = serializers.ListField(child=serializers.CharField())


class StockMinimumSerializer(serializers.Serializer):  # type: ignore[type-arg]
    item_id = serializers.UUIDField()
    location_id = serializers.UUIDField()
    minimum = serializers.DecimalField(**AMOUNT)


class StockMovementInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    kind = serializers.ChoiceField(choices=WRITABLE_KINDS)
    item_id = serializers.UUIDField()
    location_id = serializers.UUIDField()
    target_location_id = serializers.UUIDField(allow_null=True, default=None, help_text="Destino da transferência")
    quantity = serializers.DecimalField(**AMOUNT, help_text="Na contagem, a quantidade contada")
    expected_quantity = serializers.DecimalField(
        **TOTAL, allow_null=True, default=None, help_text="Saldo visto na tela ao contar"
    )
    unit_cost = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, allow_null=True, default=None, help_text="Só na entrada"
    )
    document_number = serializers.CharField(max_length=60, allow_blank=True, default="", help_text="Só na entrada")
    note = serializers.CharField(max_length=300, allow_blank=True, default="")


class StockMovementSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    created_at = serializers.DateTimeField()
    kind = serializers.ChoiceField(choices=StockMovement.Kind.choices)
    item_name = serializers.CharField()
    measure = serializers.ChoiceField(choices=StockItem.Measure.choices)
    location_name = serializers.CharField()
    other_location_name = serializers.CharField()
    unit_name = serializers.CharField()
    quantity = serializers.DecimalField(**TOTAL)
    balance = serializers.DecimalField(**TOTAL)
    unit_cost = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    document_number = serializers.CharField()
    note = serializers.CharField()
    recorded_by_name = serializers.CharField()


class StockMovementPageSerializer(serializers.Serializer):  # type: ignore[type-arg]
    count = serializers.IntegerField()
    next = serializers.CharField(allow_null=True)
    previous = serializers.CharField(allow_null=True)
    results = StockMovementSerializer(many=True)


class SupplyRequestLineInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    item_id = serializers.UUIDField()
    quantity = serializers.DecimalField(**AMOUNT)


class SupplyRequestInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    purpose = serializers.CharField(max_length=200)
    items = SupplyRequestLineInputSerializer(many=True)


class SupplyRequestLineSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    item_id = serializers.UUIDField()
    item_name = serializers.CharField()
    measure = serializers.ChoiceField(choices=StockItem.Measure.choices)
    quantity = serializers.DecimalField(**TOTAL)
    delivered = serializers.DecimalField(**TOTAL)


class SupplyRequestSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    created_at = serializers.DateTimeField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    purpose = serializers.CharField()
    status = serializers.ChoiceField(choices=SupplyRequest.Status.choices)
    requested_by_name = serializers.CharField()
    decided_by_name = serializers.CharField()
    decided_at = serializers.DateTimeField(allow_null=True)
    reason = serializers.CharField()
    items = SupplyRequestLineSerializer(many=True)
    can_decide = serializers.BooleanField()
    can_cancel = serializers.BooleanField()


class SupplyRequestPageSerializer(serializers.Serializer):  # type: ignore[type-arg]
    count = serializers.IntegerField()
    next = serializers.CharField(allow_null=True)
    previous = serializers.CharField(allow_null=True)
    results = SupplyRequestSerializer(many=True)


class SupplyRequestOptionsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    units = SupplyOptionSerializer(many=True, help_text="Unidades com almoxarifado")
    items = StockItemSerializer(many=True)


class SupplyDeliveryLineSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField(help_text="Linha da requisição")
    quantity = serializers.DecimalField(**AMOUNT)


class SupplyDeliverySerializer(serializers.Serializer):  # type: ignore[type-arg]
    location_id = serializers.UUIDField()
    items = SupplyDeliveryLineSerializer(many=True)


class SupplyRejectionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=500)
