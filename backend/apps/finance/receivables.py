"""Saldos em aberto trazidos do sistema anterior (RF-IMP-003, ADR-0043)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Max

from apps.audit.interfaces import AuditAction, record
from apps.finance import calc
from apps.finance.models import EnrollmentAccount, Installment


@dataclass(frozen=True)
class OpenBalance:
    """Título já validado pela importação. O valor é o que falta pagar, sem novos encargos."""

    student_id: uuid.UUID
    payer_person_id: uuid.UUID
    unit_id: uuid.UUID
    description: str
    due_date: date
    amount: Decimal


def imported_amounts(installment_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, Decimal]:
    """Valor de origem de cada saldo importado, mesmo que já pago ou cancelado (conferência da migração)."""
    return dict(Installment.objects.filter(id__in=list(installment_ids)).values_list("id", "original_amount"))


@transaction.atomic
def import_balance(data: OpenBalance) -> uuid.UUID:
    """Cria a parcela na conta de saldos do aluno. A repetição é barrada por quem importa."""
    account, _ = EnrollmentAccount.objects.get_or_create(
        student_id=data.student_id, payer_person_id=data.payer_person_id, unit_id=data.unit_id,
        enrollment_id=None, defaults={"total_amount": calc.ZERO},
    )  # fmt: skip
    account = EnrollmentAccount.objects.select_for_update().get(id=account.id)
    last = account.installments.aggregate(last=Max("sequence"))["last"] or 0
    item: Installment = Installment.objects.create(
        account=account, sequence=last + 1, description=data.description, competence=calc.month_of(data.due_date),
        due_date=data.due_date, original_amount=data.amount, amount=data.amount,
    )  # fmt: skip
    account.total_amount += data.amount
    account.save(update_fields=["total_amount", "updated_at"])
    record(
        AuditAction.CREATE, entity_type=Installment._meta.label, entity_id=item.id, unit_id=data.unit_id,
        changes={"amount": [None, str(data.amount)], "due_date": [None, str(data.due_date)]},
        reason="Saldo importado",
    )  # fmt: skip
    return uuid.UUID(str(item.id))
