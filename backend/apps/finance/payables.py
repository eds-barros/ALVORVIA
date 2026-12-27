"""Contas a pagar: fornecedores, lançamento, alçada, pagamento e estorno (RF-FIN-010, ADR-0052)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError
from apps.core.validators import is_valid_cnpj, is_valid_cpf, normalize_cnpj
from apps.finance import calc
from apps.finance.discounts import check_reason
from apps.finance.models import ExpenseCategory, Payable, PayablePayment, Supplier
from apps.institution.interfaces import active_units, resolve_parameter

LIMIT_PARAMETER = "finance.payable_approval_limit"
MAX_SERIES = 24
SPLIT, REPEAT = "split", "repeat"
CPF_SIZE = 11
Status = Payable.Status
UNPAID = (Status.PENDING, Status.OPEN)
EDITABLE = (*UNPAID, Status.REJECTED)


def _invalid(field: str, message: str) -> DomainError:
    return DomainError(message, code="validation_error", errors={field: [message]})


# ------------------------------------------------------------------------------ fornecedores e categorias


def _save(target: Any, values: dict[str, Any], *, is_new: bool, hidden: frozenset[str] = frozenset()) -> None:
    """Grava e audita. De ``hidden``, a trilha diz só que mudou."""
    changes: dict[str, list[Any]] = {}
    for key, value in values.items():
        before = None if is_new else getattr(target, key)
        if is_new or before != value:
            changes[key] = ["***", "***"] if key in hidden else [None if before is None else str(before), str(value)]
        setattr(target, key, value)
    with transaction.atomic():
        target.save()
        record(
            AuditAction.CREATE if is_new else AuditAction.UPDATE,
            entity_type=target._meta.label, entity_id=target.id, changes=changes,
        )  # fmt: skip


def check_document(raw: str) -> str:
    """CNPJ ou CPF sem máscara. Vazio é aceito: concessionária e autônomo podem chegar sem ele."""
    document = normalize_cnpj(raw)
    if document and not (is_valid_cpf(document) if len(document) == CPF_SIZE else is_valid_cnpj(document)):
        raise _invalid("document", "CNPJ ou CPF inválido.")
    return document


def save_supplier(
    *, name: str, document: str, email: str, phone: str, note: str, is_active: bool, item: Supplier | None = None
) -> Supplier:
    name, document = name.strip(), check_document(document)
    others = Supplier.objects.exclude(id=item.id) if item else Supplier.objects.all()
    if document and others.filter(document=document).exists():
        raise _invalid("document", "Já existe um fornecedor com este CNPJ ou CPF.")
    if not document and others.filter(name__iexact=name).exists():
        raise _invalid("name", "Já existe um fornecedor com este nome. Informe o CNPJ ou CPF para diferenciar.")
    target = item or Supplier()
    values = {
        "name": name, "document": document, "email": email.strip(), "phone": phone.strip(), "note": note.strip(),
        "is_active": is_active,
    }  # fmt: skip
    try:
        _save(target, values, is_new=item is None, hidden=frozenset({"document", "email", "phone", "note"}))
    except IntegrityError as error:  # cadastrado por outra pessoa neste instante
        raise _invalid("document", "Já existe um fornecedor com este CNPJ ou CPF.") from error
    return target


def save_category(*, name: str, is_active: bool, item: ExpenseCategory | None = None) -> ExpenseCategory:
    name = name.strip()
    others = ExpenseCategory.objects.exclude(id=item.id) if item else ExpenseCategory.objects.all()
    if others.filter(name__iexact=name).exists():
        raise _invalid("name", "Já existe uma categoria com este nome.")
    target = item or ExpenseCategory()
    try:
        _save(target, {"name": name, "is_active": is_active}, is_new=item is None)
    except IntegrityError as error:
        raise _invalid("name", "Já existe uma categoria com este nome.") from error
    return target


# ------------------------------------------------------------------------------------------- lançamento


@dataclass(frozen=True)
class PayableInput:
    unit_id: uuid.UUID
    supplier_id: uuid.UUID
    category_id: uuid.UUID
    description: str
    due_date: date
    amount: Decimal
    competence: date | None = None
    document_number: str = ""
    confirm_duplicate: bool = False


def approval_limit(unit_id: uuid.UUID) -> Decimal:
    return Decimal(resolve_parameter(LIMIT_PARAMETER, unit_id))


def _clean(data: PayableInput, current: Payable | None = None) -> PayableInput:
    """Confere os campos. Cadastro inativo só é aceito se a conta já o usava."""
    description = data.description.strip()
    if not description:
        raise _invalid("description", "Informe do que se trata.")
    if data.amount <= 0:
        raise _invalid("amount", "Use um valor maior que zero.")
    if (current is None or current.unit_id != data.unit_id) and data.unit_id not in dict(active_units()):
        raise _invalid("unit_id", "Escolha uma unidade ativa.")
    suppliers = Supplier.objects.filter(id=data.supplier_id)
    if not (current and current.supplier_id == data.supplier_id) and not suppliers.filter(is_active=True).exists():
        raise _invalid("supplier_id", "Escolha um fornecedor ativo.")
    categories = ExpenseCategory.objects.filter(id=data.category_id)
    if not (current and current.category_id == data.category_id) and not categories.filter(is_active=True).exists():
        raise _invalid("category_id", "Escolha uma categoria ativa.")
    return replace(
        data, description=description, document_number=data.document_number.strip(),
        competence=calc.month_of(data.competence or data.due_date),
    )  # fmt: skip


def _check_duplicate(data: PayableInput, series_id: uuid.UUID | None = None) -> None:
    """A mesma nota do mesmo fornecedor lançada duas vezes é paga duas vezes: pede confirmação."""
    if not data.document_number or data.confirm_duplicate:
        return
    # Trava o fornecedor: dois lançamentos simultâneos da mesma nota não passam os dois.
    list(Supplier.objects.select_for_update().filter(id=data.supplier_id).values_list("id"))
    same = Payable.objects.filter(supplier_id=data.supplier_id, document_number__iexact=data.document_number)
    if series_id:
        same = same.exclude(series_id=series_id)
    if same.exclude(status__in=[Status.CANCELLED, Status.REJECTED]).exists():
        raise ConflictError(
            "Já existe uma conta deste fornecedor com este número de documento.", code="duplicate_document"
        )


def _values(data: PayableInput) -> dict[str, Any]:
    names = ("unit_id", "supplier_id", "category_id", "description", "document_number", "competence", "due_date",
             "amount")  # fmt: skip
    return {n: getattr(data, n) for n in names}


def _audit(item: Payable, action: AuditAction, changes: dict[str, list[Any]], reason: str = "") -> None:
    record(
        action, entity_type=Payable._meta.label, entity_id=item.id, unit_id=item.unit_id, changes=changes,
        reason=reason,
    )  # fmt: skip


@transaction.atomic
def create(data: PayableInput, *, actor_id: uuid.UUID, count: int = 1, mode: str = REPEAT) -> list[Payable]:
    """Lança uma conta ou uma série mensal.

    ``split`` divide o valor em parcelas da mesma despesa; ``repeat`` repete o valor, com uma despesa por mês.
    A alçada compara o total do lançamento: parcelar não dispensa a aprovação.
    """
    if not 1 <= count <= MAX_SERIES:
        raise _invalid("count", f"Use de 1 a {MAX_SERIES} parcelas.")
    data = _clean(data)
    _check_duplicate(data)
    amounts = calc.split(data.amount, count) if mode == SPLIT else [data.amount] * count
    if min(amounts) <= 0:
        raise _invalid("amount", "O valor é pequeno demais para esta quantidade de parcelas.")
    needs_approval = sum(amounts, calc.ZERO) > approval_limit(data.unit_id)
    series_id = uuid.uuid4()
    first, base = calc.month_of(data.due_date), _values(data)
    items = []
    for i, amount in enumerate(amounts):
        values = base | {"amount": amount, "due_date": calc.due_in(calc.add_months(first, i), data.due_date.day)}
        if mode == REPEAT:
            values["competence"] = calc.add_months(base["competence"], i)
        item: Payable = Payable.objects.create(
            **values, status=Status.PENDING if needs_approval else Status.OPEN, series_id=series_id, sequence=i + 1,
            series_count=count, requested_by=actor_id,
        )  # fmt: skip
        _audit(
            item, AuditAction.CREATE,
            {k: [None, str(v)] for k, v in values.items() if k != "description"} | {"status": [None, item.status]},
        )  # fmt: skip
        items.append(item)
    return items


def _locked(payable_id: uuid.UUID) -> tuple[Payable, list[Payable]]:
    """Trava o lançamento inteiro, sempre na mesma ordem, e devolve a conta e as que vieram com ela."""
    series_id = Payable.objects.filter(id=payable_id).values_list("series_id", flat=True).first()
    if series_id is None:
        raise NotFoundError("Conta não encontrada.", code="payable_not_found")
    series = list(Payable.objects.select_for_update().filter(series_id=series_id).order_by("sequence"))
    for item in series:
        if item.id == payable_id:
            return item, series
    raise NotFoundError("Conta não encontrada.", code="payable_not_found")


@transaction.atomic
def update(payable_id: uuid.UUID, data: PayableInput, *, actor_id: uuid.UUID) -> Payable:
    """Altera uma conta não paga. Mudar valor, fornecedor ou unidade refaz a análise da alçada."""
    item, series = _locked(payable_id)
    if item.status not in EDITABLE:
        raise ConflictError("Esta conta não pode mais ser alterada.", code="payable_status_conflict")
    data = _clean(data, item)
    _check_duplicate(data, item.series_id)
    values = _values(data)
    changes = {k: [str(getattr(item, k)), str(v)] for k, v in values.items() if getattr(item, k) != v}
    if "description" in changes:
        changes["description"] = ["***", "***"]
    if item.status == Status.REJECTED or {"amount", "supplier_id", "unit_id"} & changes.keys():
        rest = sum((x.amount for x in series if x.id != item.id and x.status != Status.CANCELLED), calc.ZERO)
        before = item.status
        item.status = Status.PENDING if data.amount + rest > approval_limit(data.unit_id) else Status.OPEN
        # Quem muda o valor passa a ser quem pede: não pode aprovar a própria mudança.
        item.requested_by, item.decided_by, item.decided_at, item.status_reason = actor_id, None, None, ""
        if before != item.status:
            changes["status"] = [before, item.status]
    for key, value in values.items():
        setattr(item, key, value)
    item.save()
    _audit(item, AuditAction.UPDATE, changes)
    return item


@transaction.atomic
def decide(
    payable_id: uuid.UUID, *, approve: bool, expected_total: Decimal, actor_id: uuid.UUID, reason: str = ""
) -> Payable:
    """Aprova ou recusa as contas pendentes do lançamento, na unidade da conta. Quem pediu não decide.

    ``expected_total`` é o total mostrado na tela: se mudou no meio tempo, a decisão é recusada.
    """
    reason = reason.strip() if approve else check_reason(reason)
    item, series = _locked(payable_id)
    if item.status != Status.PENDING:
        raise ConflictError("Esta conta já foi decidida.", code="payable_status_conflict")
    if expected_total != sum((x.amount for x in series if x.status != Status.CANCELLED), calc.ZERO):
        raise ConflictError("O valor do lançamento mudou. Confira antes de decidir.", code="amount_changed")
    pending = [x for x in series if x.status == Status.PENDING and x.unit_id == item.unit_id]
    if any(x.requested_by == actor_id for x in pending):
        raise PermissionDeniedError("Outra pessoa precisa decidir a conta que você lançou.", code="own_request")
    for x in pending:
        x.status = Status.OPEN if approve else Status.REJECTED
        x.decided_by, x.decided_at, x.status_reason = actor_id, timezone.now(), reason
        x.save()
        _audit(x, AuditAction.UPDATE, {"status": [Status.PENDING.value, x.status]}, reason)
    return item


@transaction.atomic
def cancel(payable_id: uuid.UUID, *, reason: str, include_next: bool = False) -> Payable:
    """Cancela a conta e, se pedido, as seguintes do mesmo lançamento que ainda não foram pagas."""
    reason = check_reason(reason)
    item, series = _locked(payable_id)
    if item.status not in EDITABLE:
        raise ConflictError("Só contas não pagas podem ser canceladas.", code="payable_status_conflict")
    later = [x for x in series if x.sequence > item.sequence and x.unit_id == item.unit_id and x.status in EDITABLE]
    for x in [item, *(later if include_next else [])]:
        before, x.status, x.status_reason = x.status, Status.CANCELLED, reason
        x.save()
        _audit(x, AuditAction.UPDATE, {"status": [before, x.status]}, reason)
    return item


# ------------------------------------------------------------------------------------------- pagamento


@dataclass(frozen=True)
class PaymentInput:
    paid_on: date
    method: str
    #: Valor da conta mostrado na tela: se mudou no meio tempo, o pagamento é recusado.
    expected_amount: Decimal
    discount_amount: Decimal = calc.ZERO
    charges_amount: Decimal = calc.ZERO
    note: str = ""


@transaction.atomic
def pay(payable_id: uuid.UUID, data: PaymentInput, *, actor_id: uuid.UUID) -> Payable:
    """Registra o pagamento integral, já feito no banco. O sistema não movimenta dinheiro."""
    item, _ = _locked(payable_id)
    if item.status == Status.PENDING:
        raise ConflictError("A conta ainda aguarda aprovação.", code="payable_not_approved")
    if item.status != Status.OPEN:
        raise ConflictError("Esta conta não está em aberto.", code="payable_status_conflict")
    if data.expected_amount != item.amount:
        raise ConflictError("O valor da conta mudou. Confira antes de registrar.", code="amount_changed")
    if data.paid_on > timezone.localdate():
        raise _invalid("paid_on", "A data do pagamento não pode ser futura.")
    if not 0 <= data.discount_amount < item.amount:
        raise _invalid("discount_amount", "O desconto deve ser menor que o valor da conta.")
    if data.charges_amount < 0:
        raise _invalid("charges_amount", "Use um valor positivo.")
    total = item.amount - data.discount_amount + data.charges_amount
    payment = PayablePayment.objects.create(
        payable=item, paid_on=data.paid_on, method=data.method, discount_amount=data.discount_amount,
        charges_amount=data.charges_amount, amount=total, note=data.note.strip(), recorded_by=actor_id,
    )  # fmt: skip
    item.status = Status.PAID
    item.save()
    record(
        AuditAction.CREATE, entity_type=PayablePayment._meta.label, entity_id=payment.id, unit_id=item.unit_id,
        changes={"payable": [None, str(item.id)], "amount": [None, str(total)], "paid_on": [None, str(data.paid_on)],
                 "method": [None, data.method]},
    )  # fmt: skip
    return item


@transaction.atomic
def reverse(payable_id: uuid.UUID, *, reason: str, actor_id: uuid.UUID) -> Payable:
    """Anula o pagamento com um lançamento contrário; a conta volta a ficar em aberto."""
    reason = check_reason(reason)
    item, _ = _locked(payable_id)
    paid = PayablePayment.objects.filter(payable=item, reverses__isnull=True, reversal__isnull=True).first()
    if item.status != Status.PAID or paid is None:
        raise ConflictError("A conta não tem pagamento para estornar.", code="payable_not_paid")
    reversal = PayablePayment.objects.create(
        payable=item, reverses=paid, paid_on=timezone.localdate(), method=paid.method,
        discount_amount=-paid.discount_amount, charges_amount=-paid.charges_amount, amount=-paid.amount, note=reason,
        recorded_by=actor_id,
    )  # fmt: skip
    item.status = Status.OPEN
    item.save()
    record(
        AuditAction.CREATE, entity_type=PayablePayment._meta.label, entity_id=reversal.id, unit_id=item.unit_id,
        changes={"reverses": [None, str(paid.id)], "amount": [None, str(reversal.amount)]}, reason=reason,
    )  # fmt: skip
    return item


def current_payments(payable_ids: list[uuid.UUID]) -> dict[uuid.UUID, PayablePayment]:
    """Pagamento vigente de cada conta paga."""
    rows = PayablePayment.objects.filter(
        payable_id__in=payable_ids, reverses__isnull=True, reversal__isnull=True
    )  # fmt: skip
    return {p.payable_id: p for p in rows}


def series_totals(items: list[Payable]) -> dict[uuid.UUID, Decimal]:
    """Total do lançamento de cada conta pendente, sem as canceladas: é o que a Direção aprova."""
    ids = {x.series_id for x in items if x.status == Status.PENDING}
    rows = Payable.objects.filter(series_id__in=ids).exclude(status=Status.CANCELLED).order_by()
    return dict(rows.values("series_id").annotate(total=Sum("amount")).values_list("series_id", "total"))
