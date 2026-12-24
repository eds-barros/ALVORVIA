"""Fila de cobranças no gateway (RF-FIN-004, HU-FIN-002, ADR-0041).

Aqui só se decide o que cobrar. As chamadas ao provedor ficam em ``apps.finance.settlement``, nas tarefas.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db import connection, transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.finance import calc
from apps.finance.adapters.registry import active_config
from apps.finance.models import Charge, Installment
from apps.finance.plans import late_terms
from apps.institution.interfaces import resolve_parameter
from apps.platform.interfaces import schema_has_module

S = Charge.Status
LEAD_DAYS = "finance.charge_lead_days"
ISSUE_BATCH = 500


def schedule(charge_id: uuid.UUID) -> None:
    from apps.finance.tasks import process_charge

    transaction.on_commit(lambda: process_charge.delay(str(charge_id)))


def audit(charge: Charge, changes: dict[str, Any], reason: str = "", action: AuditAction = AuditAction.UPDATE) -> None:
    record(
        action, entity_type=Charge._meta.label, entity_id=charge.id, unit_id=charge.installment.account.unit_id,
        changes=changes, reason=reason,
    )  # fmt: skip


def charge_terms(charge: Charge) -> calc.LateTerms:
    return calc.LateTerms(charge.late_fee_pct, charge.late_interest_pct, charge.punctuality_pct)


def _wanted(item: Installment, today: date) -> tuple[Decimal, date, calc.LateTerms, bool]:
    """O que cobrar: a parcela com as regras do plano ou, se vencida, o valor de hoje, só por PIX e só hoje."""
    rules = late_terms(item.account.plan)
    if item.due_date >= today:
        return item.net_amount, item.due_date, rules, False
    return calc.quote(item.net_amount, item.due_date, today, rules).total, today, calc.LateTerms(), True


def _matches(charge: Charge, item: Installment) -> bool:
    if item.status != Installment.Status.OPEN:
        return False
    rules = late_terms(item.account.plan)
    if charge.is_day_only:
        return charge.amount == calc.quote(item.net_amount, item.due_date, charge.due_date, rules).total
    return (charge.amount, charge.due_date, charge_terms(charge)) == (item.net_amount, item.due_date, rules)


def _enqueue(item: Installment, provider: str) -> Charge:
    amount, due_date, rules, is_day_only = _wanted(item, timezone.localdate())
    charge: Charge = Charge.objects.create(
        installment=item, provider=provider, amount=amount, due_date=due_date, late_fee_pct=rules.fee_pct,
        late_interest_pct=rules.interest_pct, punctuality_pct=rules.punctuality_pct, is_day_only=is_day_only,
        next_attempt_at=timezone.now(),
    )  # fmt: skip
    audit(
        charge,
        {"installment": [None, str(item.id)], "amount": [None, str(amount)], "due_date": [None, str(due_date)]},
        action=AuditAction.CREATE,
    )
    schedule(charge.id)
    return charge


def close(charge: Charge, reason: str) -> None:
    """Cancela aqui e agenda o cancelamento no gateway."""
    before = charge.status
    # Um envio que falhou por tempo esgotado pode ter criado a cobrança no gateway.
    charge.provider_cancel_pending = bool(charge.external_id) or charge.attempts > 0
    charge.status = S.CANCELLED
    charge.attempts = 0
    charge.next_attempt_at = timezone.now() if charge.provider_cancel_pending else None
    charge.save()
    audit(charge, {"status": [before, S.CANCELLED.value]}, reason)
    if charge.provider_cancel_pending:
        schedule(charge.id)


def follow(item: Installment) -> None:
    """A parcela mudou: a cobrança que não vale mais é cancelada e, se couber, outra é emitida.

    Chamar com a parcela travada e ``account__plan`` carregado.
    """
    charge = Charge.objects.select_for_update().filter(installment=item, status__in=Charge.CURRENT).first()
    if charge is None or _matches(charge, item):
        return
    charge.installment = item
    close(charge, "A parcela mudou.")
    config = active_config()
    if config and item.status == Installment.Status.OPEN and item.due_date >= timezone.localdate():
        _enqueue(item, config.provider)


def in_review(item: Installment) -> bool:
    return Charge.objects.filter(installment=item, status=S.REVIEW).exists()


def check_not_in_review(item: Installment) -> None:
    if in_review(item):
        raise ConflictError(
            "Há um pagamento desta parcela a conferir. Resolva a conferência primeiro.", code="charge_in_review"
        )


@transaction.atomic
def request_charge(installment_id: uuid.UUID) -> Charge:
    """Emite boleto e PIX da parcela, ou devolve a cobrança que já vale. A que falhou volta para a fila."""
    from apps.finance.installments import locked

    config = active_config()
    if config is None:
        raise DomainError("A escola ainda não configurou o gateway de pagamento.", code="gateway_not_configured")
    item = locked(installment_id)
    check_not_in_review(item)
    charge = Charge.objects.select_for_update().filter(installment=item, status__in=Charge.CURRENT).first()
    if charge is not None:
        charge.installment = item
        is_stale = charge.is_day_only and charge.due_date < timezone.localdate()
        if charge.status != S.FAILED and not is_stale:
            return charge
        # A que falhou é refeita: os dados ou o provedor podem ter mudado.
        close(charge, "Nova emissão pedida.")
    return _enqueue(item, config.provider)


def issue_upcoming() -> int:
    """Emite as cobranças das parcelas que vencem dentro da antecedência da unidade."""
    config = active_config()
    if config is None or not schema_has_module(connection.schema_name, "finance"):  # type: ignore[attr-defined]
        return 0
    today = timezone.localdate()
    blocking = Charge.objects.filter(installment=OuterRef("pk"), status__in=[*Charge.CURRENT, S.REVIEW])
    waiting = Installment.objects.filter(~Exists(blocking), status=Installment.Status.OPEN, due_date__gte=today)
    total = 0
    for unit_id in set(waiting.order_by().values_list("account__unit_id", flat=True)):
        until = today + timedelta(days=int(resolve_parameter(LEAD_DAYS, unit_id)))
        due = waiting.filter(account__unit_id=unit_id, due_date__lte=until).order_by("due_date")
        for installment_id in list(due.values_list("id", flat=True)[:ISSUE_BATCH]):
            total += _issue_one(installment_id, config.provider)
    return total


@transaction.atomic
def _issue_one(installment_id: uuid.UUID, provider: str) -> bool:
    item = (
        Installment.objects.select_for_update(of=("self",), skip_locked=True)
        .select_related("account__plan")
        .filter(id=installment_id, status=Installment.Status.OPEN)
        .first()
    )
    if item is None or in_review(item) or Charge.objects.filter(installment=item, status__in=Charge.CURRENT).exists():
        return False
    _enqueue(item, provider)
    return True


def due_charges(limit: int = 200) -> list[uuid.UUID]:
    """Cobranças com envio, consulta ou cancelamento vencido (varredura periódica)."""
    qs = Charge.objects.filter(next_attempt_at__lte=timezone.now()).order_by("next_attempt_at")
    return list(qs.values_list("id", flat=True)[:limit])


def get_charge(charge_id: uuid.UUID) -> Charge:
    charge: Charge | None = Charge.objects.select_related("installment__account__plan").filter(id=charge_id).first()
    if charge is None:
        raise NotFoundError("Cobrança não encontrada.", code="charge_not_found")
    return charge
