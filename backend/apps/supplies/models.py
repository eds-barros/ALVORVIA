"""Almoxarifado (RF-SUP-001; docs/dados/modulos/supplies.md, ADR-0057)."""

from __future__ import annotations

from typing import Any, ClassVar

from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from apps.core.data_classification import DataClass as D
from apps.core.models import BaseModel

QUANTITY: dict[str, Any] = {"max_digits": 12, "decimal_places": 3}


class StockItem(BaseModel):
    """Item de consumo. Vale para a escola inteira; o saldo é de cada local."""

    class Measure(models.TextChoices):
        UNIT = "unit", "Unidade"
        BOX = "box", "Caixa"
        PACK = "pack", "Pacote"
        REAM = "ream", "Resma"
        KILOGRAM = "kg", "Quilograma"
        LITER = "l", "Litro"
        METER = "m", "Metro"

    #: Só o que se pesa ou mede aceita fração.
    FRACTIONAL: ClassVar[frozenset[str]] = frozenset({"kg", "l", "m"})

    name = models.CharField(max_length=120, db_comment="Nome do item")
    category = models.CharField(max_length=60, blank=True, db_comment="Categoria, ex.: Limpeza")
    measure = models.CharField(max_length=5, choices=Measure.choices, db_comment="Unidade de medida")
    is_active = models.BooleanField(default=True, db_comment="Disponível para entradas e requisições")

    class Meta:
        db_table = "supplies_item"
        db_table_comment = "Itens do almoxarifado"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(Lower("name"), name="supplies_item_name_uniq")]


class StockLocation(BaseModel):
    """Local de guarda de uma unidade (almoxarifado, depósito da limpeza)."""

    unit_id = models.UUIDField(db_index=True, db_comment="institution.Unit")
    name = models.CharField(max_length=80, db_comment="Nome do local")
    is_active = models.BooleanField(default=True, db_comment="Disponível para movimentos")

    class Meta:
        db_table = "supplies_location"
        db_table_comment = "Locais de estoque"
        ordering = ["name"]
        constraints = [models.UniqueConstraint("unit_id", Lower("name"), name="supplies_location_name_uniq")]


class StockLevel(BaseModel):
    """Saldo de um item em um local. Só muda junto com um movimento."""

    item = models.ForeignKey(StockItem, on_delete=models.PROTECT, related_name="levels", db_comment="Item")
    location = models.ForeignKey(StockLocation, on_delete=models.PROTECT, related_name="levels", db_comment="Local")
    quantity = models.DecimalField(**QUANTITY, default=0, db_comment="Saldo atual")
    minimum = models.DecimalField(**QUANTITY, default=0, db_comment="Estoque mínimo; zero = sem alerta")

    class Meta:
        db_table = "supplies_level"
        db_table_comment = "Saldo por item e local"
        constraints = [
            models.UniqueConstraint(fields=["item", "location"], name="supplies_level_uniq"),
            models.CheckConstraint(condition=Q(quantity__gte=0, minimum__gte=0), name="supplies_level_not_negative"),
        ]


class SupplyRequest(BaseModel):
    """Pedido de material de um funcionário ao almoxarifado da unidade."""

    class Status(models.TextChoices):
        PENDING = "pending", "Aguardando"
        DELIVERED = "delivered", "Entregue"
        REJECTED = "rejected", "Recusada"
        CANCELLED = "cancelled", "Cancelada"

    unit_id = models.UUIDField(db_index=True, db_comment="institution.Unit que atende")
    purpose = models.CharField(max_length=200, db_comment="Para que será usado")
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True, db_comment="Situação"
    )
    requested_by = models.UUIDField(db_index=True, db_comment="identity.User que pediu")
    decided_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que entregou ou recusou")
    decided_at = models.DateTimeField(null=True, blank=True, db_comment="Momento da entrega, recusa ou desistência")
    reason = models.CharField(max_length=500, blank=True, db_comment="Motivo da recusa")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "purpose": D.PERSONAL, "requested_by": D.PERSONAL, "decided_by": D.PERSONAL, "reason": D.PERSONAL,
        "unit_id": D.NON_PERSONAL, "status": D.NON_PERSONAL, "decided_at": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "supplies_request"
        db_table_comment = "Requisições de material"
        ordering = ["-created_at"]


class SupplyRequestItem(BaseModel):
    """Item pedido e quanto foi entregue."""

    request = models.ForeignKey(SupplyRequest, on_delete=models.CASCADE, related_name="items", db_comment="Requisição")
    item = models.ForeignKey(StockItem, on_delete=models.PROTECT, related_name="+", db_comment="Item")
    quantity = models.DecimalField(**QUANTITY, db_comment="Quantidade pedida")
    delivered = models.DecimalField(**QUANTITY, default=0, db_comment="Quantidade entregue")

    class Meta:
        db_table = "supplies_request_item"
        db_table_comment = "Itens das requisições"
        ordering = ["item__name"]
        constraints = [
            models.UniqueConstraint(fields=["request", "item"], name="supplies_request_item_uniq"),
            models.CheckConstraint(
                condition=Q(quantity__gt=0, delivered__gte=0, delivered__lte=models.F("quantity")),
                name="supplies_request_item_range",
            ),
        ]


class StockMovement(BaseModel):
    """Movimento do estoque. Nunca é alterado nem excluído: o erro se corrige com uma contagem."""

    class Kind(models.TextChoices):
        ENTRY = "entry", "Entrada"
        EXIT = "exit", "Saída"
        TRANSFER = "transfer", "Transferência"
        COUNT = "count", "Contagem"
        REQUEST = "request", "Requisição"

    kind = models.CharField(max_length=10, choices=Kind.choices, db_comment="Tipo")
    item = models.ForeignKey(StockItem, on_delete=models.PROTECT, related_name="movements", db_comment="Item")
    location = models.ForeignKey(
        StockLocation, on_delete=models.PROTECT, related_name="movements", db_comment="Local que mudou de saldo"
    )
    other_location = models.ForeignKey(
        StockLocation, on_delete=models.PROTECT, null=True, blank=True, related_name="+",
        db_comment="O outro lado da transferência",
    )  # fmt: skip
    request = models.ForeignKey(
        SupplyRequest, on_delete=models.PROTECT, null=True, blank=True, related_name="movements",
        db_comment="Requisição atendida",
    )  # fmt: skip
    quantity = models.DecimalField(**QUANTITY, db_comment="Variação do saldo; negativa nas saídas")
    balance = models.DecimalField(**QUANTITY, db_comment="Saldo do local depois do movimento")
    unit_cost = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True, db_comment="Custo unitário informado na entrada"
    )
    document_number = models.CharField(max_length=60, blank=True, db_comment="Número da nota, na entrada")
    note = models.CharField(max_length=300, blank=True, db_comment="Destino, motivo ou observação")
    recorded_by = models.UUIDField(db_comment="identity.User que registrou")

    PERSONAL_DATA: ClassVar[dict[str, D]] = {
        "note": D.PERSONAL, "recorded_by": D.PERSONAL, "kind": D.NON_PERSONAL, "item": D.NON_PERSONAL,
        "location": D.NON_PERSONAL, "other_location": D.NON_PERSONAL, "request": D.NON_PERSONAL,
        "quantity": D.NON_PERSONAL, "balance": D.NON_PERSONAL, "unit_cost": D.NON_PERSONAL,
        "document_number": D.NON_PERSONAL,
    }  # fmt: skip

    class Meta:
        db_table = "supplies_movement"
        db_table_comment = "Movimentos do estoque"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=~Q(quantity=0) & Q(balance__gte=0), name="supplies_movement_quantity"),
        ]
        indexes = [
            models.Index(fields=["location", "-created_at", "-id"], name="supplies_movement_loc_idx"),
            models.Index(fields=["-created_at", "-id"], name="supplies_movement_date_idx"),
        ]
