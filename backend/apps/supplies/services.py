"""Regras do almoxarifado: cadastro, movimentos e requisições (RF-SUP-001, ADR-0057)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.institution.interfaces import active_units
from apps.supplies.models import (
    StockItem,
    StockLevel,
    StockLocation,
    StockMovement,
    SupplyRequest,
    SupplyRequestItem,
)

ZERO = Decimal(0)
MAX_REQUEST_ITEMS = 30
Kind = StockMovement.Kind
Status = SupplyRequest.Status


def _invalid(field: str, message: str) -> DomainError:
    return DomainError(message, code="validation_error", errors={field: [message]})


def show(quantity: Decimal) -> str:
    """``10.500`` → ``10,5``, para mensagens."""
    text = f"{quantity:f}"
    return (text.rstrip("0").rstrip(".") if "." in text else text).replace(".", ",")


# ------------------------------------------------------------------------------------------- cadastros


def _save(target: Any, values: dict[str, Any], *, is_new: bool, unit_id: uuid.UUID | None = None) -> None:
    changes: dict[str, list[Any]] = {}
    for key, value in values.items():
        before = None if is_new else getattr(target, key)
        if is_new or before != value:
            changes[key] = [None if before is None else str(before), str(value)]
        setattr(target, key, value)
    with transaction.atomic():
        target.save()
        record(
            AuditAction.CREATE if is_new else AuditAction.UPDATE,
            entity_type=target._meta.label, entity_id=target.id, unit_id=unit_id, changes=changes,
        )  # fmt: skip


@transaction.atomic
def save_item(
    *, name: str, category: str, measure: str, is_active: bool, item_id: uuid.UUID | None = None
) -> StockItem:
    name = name.strip()
    target = StockItem()
    if item_id:
        found = StockItem.objects.select_for_update(no_key=True).filter(id=item_id).first()
        if found is None:
            raise NotFoundError("Item não encontrado.", code="item_not_found")
        target = found
        if target.measure != measure and target.movements.exists():
            raise _invalid("measure", "O item já tem movimentos: a unidade de medida não muda.")
        if target.is_active and not is_active and target.levels.filter(quantity__gt=0).exists():
            raise _invalid("is_active", "O item ainda tem saldo. Zere o estoque antes de desativar.")
    if StockItem.objects.filter(name__iexact=name).exclude(id=target.id).exists():
        raise _invalid("name", "Já existe um item com este nome.")
    values = {"name": name, "category": category.strip(), "measure": measure, "is_active": is_active}
    try:
        with transaction.atomic():
            _save(target, values, is_new=item_id is None)
    except IntegrityError as error:  # cadastrado por outra pessoa neste instante
        raise _invalid("name", "Já existe um item com este nome.") from error
    return target


@transaction.atomic
def save_location(
    *, unit_id: uuid.UUID, name: str, is_active: bool, location_id: uuid.UUID | None = None
) -> StockLocation:
    name = name.strip()
    target = StockLocation()
    if location_id:
        found = StockLocation.objects.select_for_update(no_key=True).filter(id=location_id).first()
        if found is None:
            raise NotFoundError("Local não encontrado.", code="location_not_found")
        target = found
        if target.unit_id != unit_id:
            raise _invalid("unit_id", "A unidade do local não muda.")
        if target.is_active and not is_active and target.levels.filter(quantity__gt=0).exists():
            raise _invalid("is_active", "O local ainda tem saldo. Transfira os itens antes de desativar.")
    elif unit_id not in dict(active_units()):
        raise _invalid("unit_id", "Escolha uma unidade ativa.")
    if StockLocation.objects.filter(unit_id=unit_id, name__iexact=name).exclude(id=target.id).exists():
        raise _invalid("name", "Já existe um local com este nome na unidade.")
    values = {"unit_id": unit_id, "name": name, "is_active": is_active}
    try:
        with transaction.atomic():
            _save(target, values, is_new=location_id is None, unit_id=unit_id)
    except IntegrityError as error:
        raise _invalid("name", "Já existe um local com este nome na unidade.") from error
    return target


# ------------------------------------------------------------------------------------------ movimentos


def _check_quantity(item: StockItem, quantity: Decimal, field: str = "quantity") -> None:
    if item.measure not in StockItem.FRACTIONAL and quantity != quantity.to_integral_value():
        raise _invalid(field, f"{item.name}: use um número inteiro.")


def _active_item(item_id: uuid.UUID) -> StockItem:
    # Trava com o cadastro: o item não é desativado enquanto recebe saldo. ``no_key`` não bloqueia quem só o referencia.
    item = StockItem.objects.select_for_update(no_key=True).filter(id=item_id).first()
    if item is None or not item.is_active:
        raise _invalid("item_id", "Escolha um item ativo.")
    return item


def _active_location(location_id: uuid.UUID | None, field: str = "location_id") -> StockLocation:
    location = (
        StockLocation.objects.select_for_update(no_key=True).filter(id=location_id).first() if location_id else None
    )
    if location is None or not location.is_active:
        raise _invalid(field, "Escolha um local ativo.")
    return location


def _lock_levels(pairs: Iterable[tuple[uuid.UUID, uuid.UUID]]) -> dict[tuple[uuid.UUID, uuid.UUID], StockLevel]:
    """Trava os saldos sempre na mesma ordem, para dois movimentos simultâneos não se bloquearem."""
    wanted = sorted(set(pairs))
    StockLevel.objects.bulk_create([StockLevel(item_id=i, location_id=loc) for i, loc in wanted], ignore_conflicts=True)
    return {
        (i, loc): StockLevel.objects.select_for_update().get(item_id=i, location_id=loc) for i, loc in wanted
    }  # fmt: skip


def _move(
    level: StockLevel, item: StockItem, change: Decimal, kind: str, actor_id: uuid.UUID, **extra: Any
) -> StockMovement:
    if level.quantity + change < 0:
        raise ConflictError(
            f"{item.name}: há {show(level.quantity)} neste local e a saída é de {show(-change)}.",
            code="insufficient_stock",
        )
    level.quantity += change
    level.save(update_fields=["quantity", "updated_at"])
    movement: StockMovement = StockMovement.objects.create(
        kind=kind, item=item, location_id=level.location_id, quantity=change, balance=level.quantity,
        recorded_by=actor_id, **extra,
    )  # fmt: skip
    return movement


def _audit_movement(movement: StockMovement, unit_id: uuid.UUID) -> None:
    record(
        AuditAction.CREATE, entity_type=StockMovement._meta.label, entity_id=movement.id, unit_id=unit_id,
        changes={"kind": [None, movement.kind], "quantity": [None, str(movement.quantity)]},
    )  # fmt: skip


@transaction.atomic
def move(
    *,
    kind: str,
    item_id: uuid.UUID,
    location_id: uuid.UUID,
    quantity: Decimal,
    actor_id: uuid.UUID,
    target_location_id: uuid.UUID | None = None,
    expected_quantity: Decimal | None = None,
    unit_cost: Decimal | None = None,
    document_number: str = "",
    note: str = "",
) -> StockMovement:
    """Entrada, saída, transferência ou contagem. Na contagem, ``quantity`` é o que foi contado."""
    item, note = _active_item(item_id), note.strip()
    _check_quantity(item, quantity)
    if kind != Kind.COUNT and quantity <= 0:
        raise _invalid("quantity", "Use uma quantidade maior que zero.")
    if kind in (Kind.EXIT, Kind.COUNT) and not note:
        raise _invalid("note", "Informe o destino da saída." if kind == Kind.EXIT else "Informe o motivo do ajuste.")
    if kind == Kind.TRANSFER and target_location_id == location_id:
        raise _invalid("target_location_id", "Escolha um local diferente da origem.")
    # Ordem fixa entre os locais, pelo mesmo motivo dos saldos.
    wanted = {location_id, target_location_id} if kind == Kind.TRANSFER else {location_id}
    fields = {location_id: "location_id", target_location_id: "target_location_id"}
    locations = {x: _active_location(x, fields[x]) for x in sorted(wanted, key=str)}
    levels = _lock_levels((item.id, x) for x in locations if x)
    level = levels[item.id, location_id]
    unit_id = locations[location_id].unit_id
    if kind == Kind.TRANSFER:
        assert target_location_id is not None  # noqa: S101 (conferido por _active_location)
        out = _move(level, item, -quantity, kind, actor_id, other_location_id=target_location_id, note=note)
        into = _move(
            levels[item.id, target_location_id], item, quantity, kind, actor_id, other_location_id=location_id,
            note=note,
        )  # fmt: skip
        _audit_movement(out, unit_id)
        _audit_movement(into, locations[target_location_id].unit_id)
        return out
    extra: dict[str, Any] = {"note": note}
    change = quantity
    if kind == Kind.ENTRY:
        extra |= {"unit_cost": unit_cost, "document_number": document_number.strip()}
    elif kind == Kind.EXIT:
        change = -quantity
    else:
        if expected_quantity is not None and expected_quantity != level.quantity:
            raise ConflictError(
                f"O saldo mudou para {show(level.quantity)} enquanto você contava. Confira de novo.",
                code="stock_changed",
            )
        change = quantity - level.quantity
        if change == 0:
            raise _invalid("quantity", "A contagem é igual ao saldo: não há o que ajustar.")
    movement = _move(level, item, change, kind, actor_id, **extra)
    _audit_movement(movement, unit_id)
    return movement


@transaction.atomic
def set_minimum(*, item_id: uuid.UUID, location_id: uuid.UUID, minimum: Decimal) -> StockLevel:
    """Define o estoque mínimo do item no local. Zero desliga o alerta."""
    item, location = _active_item(item_id), _active_location(location_id)
    _check_quantity(item, minimum, "minimum")
    level = _lock_levels([(item.id, location.id)])[item.id, location.id]
    if level.minimum != minimum:
        before, level.minimum = level.minimum, minimum
        level.save(update_fields=["minimum", "updated_at"])
        record(
            AuditAction.UPDATE, entity_type=StockLevel._meta.label, entity_id=level.id, unit_id=location.unit_id,
            changes={"minimum": [str(before), str(minimum)]},
        )  # fmt: skip
    return level


# ---------------------------------------------------------------------------------------- requisições


def _audit_request(item: SupplyRequest, action: AuditAction, before: str | None) -> None:
    record(
        action, entity_type=SupplyRequest._meta.label, entity_id=item.id, unit_id=item.unit_id,
        changes={"status": [before, item.status]},
    )  # fmt: skip


@transaction.atomic
def create_request(
    *, unit_id: uuid.UUID, purpose: str, items: list[dict[str, Any]], actor_id: uuid.UUID
) -> SupplyRequest:
    """Pede material. O saldo só é conferido na entrega."""
    if not 1 <= len(items) <= MAX_REQUEST_ITEMS:
        raise _invalid("items", f"Peça de 1 a {MAX_REQUEST_ITEMS} itens por vez.")
    if len({x["item_id"] for x in items}) != len(items):
        raise _invalid("items", "O mesmo item aparece duas vezes: junte as quantidades.")
    if not StockLocation.objects.filter(unit_id=unit_id, is_active=True).exists():
        raise _invalid("unit_id", "Esta unidade não tem almoxarifado cadastrado.")
    found = {x.id: x for x in StockItem.objects.filter(id__in=[x["item_id"] for x in items], is_active=True)}
    for line in items:
        if line["item_id"] not in found:
            raise _invalid("items", "Escolha apenas itens ativos.")
        if line["quantity"] <= 0:
            raise _invalid("items", "Use quantidades maiores que zero.")
        _check_quantity(found[line["item_id"]], line["quantity"], "items")
    target: SupplyRequest = SupplyRequest.objects.create(
        unit_id=unit_id, purpose=purpose.strip(), requested_by=actor_id
    )
    SupplyRequestItem.objects.bulk_create(
        SupplyRequestItem(request=target, item_id=x["item_id"], quantity=x["quantity"]) for x in items
    )
    _audit_request(target, AuditAction.CREATE, None)
    return target


def _pending(request_id: uuid.UUID) -> SupplyRequest:
    target = SupplyRequest.objects.select_for_update().filter(id=request_id).first()
    if target is None:
        raise NotFoundError("Requisição não encontrada.", code="request_not_found")
    if target.status != Status.PENDING:
        raise ConflictError("Esta requisição já foi encerrada.", code="request_closed")
    return target


def _close(target: SupplyRequest, status: str, actor_id: uuid.UUID, reason: str = "") -> SupplyRequest:
    target.status, target.decided_by, target.decided_at, target.reason = status, actor_id, timezone.now(), reason
    target.save(update_fields=["status", "decided_by", "decided_at", "reason", "updated_at"])
    _audit_request(target, AuditAction.UPDATE, Status.PENDING)
    return target


@transaction.atomic
def deliver(
    request_id: uuid.UUID, *, location_id: uuid.UUID, items: list[dict[str, Any]], actor_id: uuid.UUID
) -> SupplyRequest:
    """Entrega e baixa o estoque. A entrega parcial encerra a requisição: o que faltou é pedido de novo."""
    target = _pending(request_id)
    lines = {x.id: x for x in target.items.select_related("item")}
    given = {x["id"]: x["quantity"] for x in items}
    if len(given) != len(items) or given.keys() != lines.keys():
        raise _invalid("items", "Informe a quantidade entregue de cada item da requisição.")
    for line_id, quantity in given.items():
        line = lines[line_id]
        if not 0 <= quantity <= line.quantity:
            raise _invalid("items", f"{line.item.name}: entregue de 0 a {show(line.quantity)}.")
        _check_quantity(line.item, quantity, "items")
    if not any(given.values()):
        raise _invalid("items", "Nada foi entregue. Se não há o que entregar, recuse a requisição.")
    location = _active_location(location_id)
    if location.unit_id != target.unit_id:
        raise _invalid("location_id", "O local é de outra unidade.")
    served = [lines[x] for x, quantity in given.items() if quantity]
    levels = _lock_levels((x.item_id, location.id) for x in served)
    for line in served:
        line.delivered = given[line.id]
        line.save(update_fields=["delivered", "updated_at"])
        _move(levels[line.item_id, location.id], line.item, -line.delivered, Kind.REQUEST, actor_id, request=target)
    return _close(target, Status.DELIVERED, actor_id)


@transaction.atomic
def reject(request_id: uuid.UUID, *, reason: str, actor_id: uuid.UUID) -> SupplyRequest:
    target = _pending(request_id)
    if not reason.strip():
        raise _invalid("reason", "Informe o motivo: quem pediu vai ver.")
    return _close(target, Status.REJECTED, actor_id, reason.strip())


@transaction.atomic
def cancel(request_id: uuid.UUID, *, actor_id: uuid.UUID) -> SupplyRequest:
    """Quem pediu desiste. A requisição de outra pessoa não existe para ele."""
    if not SupplyRequest.objects.filter(id=request_id, requested_by=actor_id).exists():
        raise NotFoundError("Requisição não encontrada.", code="request_not_found")
    return _close(_pending(request_id), Status.CANCELLED, actor_id)
