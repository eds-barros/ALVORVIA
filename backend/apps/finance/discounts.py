"""Bolsas e descontos com alçada (RF-FIN-003, RF-MAT-011; RN-FIN-003; HU-MAT-006).

A alçada compara o desconto total da matrícula com o limite, e não cada concessão: dividir uma bolsa em
duas não dispensa a aprovação.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError
from apps.enrollment.interfaces import EnrollmentInfo, any_enrollment_info
from apps.finance import calc
from apps.finance.models import DiscountGrant, DiscountType, EnrollmentAccount, PaymentPlanLevel
from apps.institution.interfaces import resolve_parameter

REASON_MAX = 1000
LIMIT_PARAMETER = "finance.discount_approval_limit_pct"
Status = DiscountGrant.Status
OPEN_ENROLLMENT = ("pending", "active", "locked")


def _invalid(field: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field: [message]})


def check_reason(reason: str) -> str:
    reason = reason.strip()
    if not reason or len(reason) > REASON_MAX:
        raise _invalid("reason", f"Informe o motivo, com até {REASON_MAX} caracteres.", code="reason_required")
    return reason


# -------------------------------------------------------------------------------------------- tipos


def save_type(
    *, name: str, kind: str, default_percent: Decimal, is_active: bool, item: DiscountType | None = None
) -> DiscountType:
    name = name.strip()
    if not name:
        raise _invalid("name", "Informe o nome.")
    if not 0 < default_percent <= calc.HUNDRED:
        raise _invalid("default_percent", "Use um percentual maior que 0 e até 100.")
    same = DiscountType.objects.filter(name__iexact=name)
    if (same.exclude(id=item.id) if item else same).exists():
        raise _invalid("name", "Já existe um tipo com este nome.")
    action = AuditAction.UPDATE if item else AuditAction.CREATE
    values = {"name": name, "kind": kind, "default_percent": default_percent, "is_active": is_active}
    target = item or DiscountType()
    changes = {k: [str(getattr(target, k)) if item else None, str(v)] for k, v in values.items()}
    for key, value in values.items():
        setattr(target, key, value)
    with transaction.atomic():
        target.save()
        record(action, entity_type=DiscountType._meta.label, entity_id=target.id, changes=changes)
    return target


# --------------------------------------------------------------------------------------- aplicação


def effective(enrollment_id: uuid.UUID) -> list[DiscountGrant]:
    """Descontos que valem na matrícula. O encerrado continua nos meses anteriores ao encerramento."""
    return list(DiscountGrant.objects.filter(enrollment_id=enrollment_id, status__in=[Status.APPROVED, Status.REVOKED]))


def percents_in(grants: Iterable[DiscountGrant], month: date) -> list[Decimal]:
    return [
        g.percent
        for g in grants
        if (g.start_month is None or g.start_month <= month) and (g.end_month is None or month <= g.end_month)
    ]


def follow_unit(enrollment_id: uuid.UUID, unit_id: uuid.UUID) -> None:
    """Na transferência interna, os descontos passam para a nova unidade."""
    DiscountGrant.objects.filter(enrollment_id=enrollment_id).exclude(unit_id=unit_id).update(unit_id=unit_id)


def stacking_for(info: EnrollmentInfo) -> str:
    """Acumulação do plano da matrícula; sem plano, a soma, que é a mais exigente na alçada."""
    account = EnrollmentAccount.objects.select_related("plan").filter(enrollment_id=info.id).first()
    if account is not None and account.plan is not None:
        return str(account.plan.stacking)
    level = (
        PaymentPlanLevel.objects.select_related("plan")
        .filter(
            unit_id=info.unit_id, academic_period_id=info.academic_period_id, level_id=info.level_id, is_active=True
        )
        .first()
    )
    return str(level.plan.stacking) if level else calc.SUM


def total_with(grant: DiscountGrant, others: list[DiscountGrant], stacking: str) -> tuple[Decimal, Decimal]:
    """Maior desconto total nos meses da concessão, com e sem ela."""
    first = grant.start_month or date.min
    points = {first} | {g.start_month for g in others if g.start_month and g.start_month > first}
    best = (Decimal(0), Decimal(0))
    for month in points:
        if grant.end_month and month > grant.end_month:
            continue
        rest = percents_in(others, month)
        best = max(best, (calc.combined_pct([*rest, grant.percent], stacking), calc.combined_pct(rest, stacking)))
    return best


def approval_limit(unit_id: uuid.UUID) -> Decimal:
    return Decimal(resolve_parameter(LIMIT_PARAMETER, unit_id))


def _needs_approval(grant: DiscountGrant, others: list[DiscountGrant], info: EnrollmentInfo) -> bool:
    limit = approval_limit(info.unit_id)
    total, before = total_with(grant, others, stacking_for(info))
    # O próprio percentual conta sozinho: na regra do maior, ele pode passar a valer depois.
    return grant.percent > limit or (total > limit and total > before)


# --------------------------------------------------------------------------------------- concessões


@dataclass(frozen=True)
class GrantInput:
    discount_type_id: uuid.UUID
    percent: Decimal
    reason: str
    start_month: date | None = None
    end_month: date | None = None


def _sync(enrollment_id: uuid.UUID) -> None:
    from apps.finance.installments import sync

    sync(enrollment_id)


def _audit(grant: DiscountGrant, action: AuditAction, changes: dict[str, list[object]], reason: str) -> None:
    record(
        action, entity_type=DiscountGrant._meta.label, entity_id=grant.id, unit_id=grant.unit_id,
        changes=changes, reason=reason,
    )  # fmt: skip


def _lock_account(enrollment_id: uuid.UUID) -> None:
    list(EnrollmentAccount.objects.select_for_update().filter(enrollment_id=enrollment_id))


@transaction.atomic
def grant_discount(enrollment_id: uuid.UUID, data: GrantInput, *, actor_id: uuid.UUID) -> DiscountGrant:
    """Concede o desconto. Acima da alçada, ele fica aguardando aprovação e ainda não vale."""
    reason = check_reason(data.reason)
    info = any_enrollment_info(enrollment_id)
    if info is None:
        raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
    if info.status not in OPEN_ENROLLMENT:
        raise ConflictError("A matrícula já foi encerrada.", code="enrollment_closed")
    kind = DiscountType.objects.filter(id=data.discount_type_id, is_active=True).first()
    if kind is None:
        raise _invalid("discount_type_id", "Escolha um tipo de desconto ativo.")
    if not 0 < data.percent <= calc.HUNDRED:
        raise _invalid("percent", "Use um percentual maior que 0 e até 100.")
    start = calc.month_of(data.start_month) if data.start_month else None
    end = calc.month_of(data.end_month) if data.end_month else None
    if start and end and end < start:
        raise _invalid("end_month", "O último mês não pode ser anterior ao primeiro.")
    _lock_account(enrollment_id)
    grant = DiscountGrant(
        enrollment_id=info.id, student_id=info.student_id, unit_id=info.unit_id, discount_type=kind,
        percent=data.percent, start_month=start, end_month=end, reason=reason, requested_by=actor_id,
    )  # fmt: skip
    needs_approval = _needs_approval(grant, effective(enrollment_id), info)
    grant.status = Status.PENDING if needs_approval else Status.APPROVED
    grant.save()
    _audit(
        grant, AuditAction.CREATE,
        {"type": [None, kind.name], "percent": [None, str(grant.percent)], "status": [None, grant.status]}, reason,
    )  # fmt: skip
    _sync(enrollment_id)
    return grant


def _locked(grant_id: uuid.UUID, status: str, message: str) -> DiscountGrant:
    grant: DiscountGrant | None = (
        DiscountGrant.objects.select_for_update(of=("self",))
        .select_related("discount_type")
        .filter(id=grant_id)
        .first()
    )  # fmt: skip
    if grant is None:
        raise NotFoundError("Desconto não encontrado.", code="discount_not_found")
    if grant.status != status:
        raise ConflictError(message, code="discount_status_conflict")
    return grant


@transaction.atomic
def decide(grant_id: uuid.UUID, *, approve: bool, actor_id: uuid.UUID, reason: str = "") -> DiscountGrant:
    """Aprova ou recusa. Quem pediu não decide o próprio pedido."""
    if not approve:
        reason = check_reason(reason)
    grant = _locked(grant_id, Status.PENDING, "Este desconto já foi decidido.")
    if grant.requested_by == actor_id:
        raise PermissionDeniedError("Outra pessoa precisa decidir o desconto que você pediu.", code="own_request")
    grant.status = Status.APPROVED if approve else Status.REJECTED
    grant.decided_by, grant.decided_at, grant.decision_reason = actor_id, timezone.now(), reason.strip()
    grant.save()
    _audit(grant, AuditAction.UPDATE, {"status": [Status.PENDING.value, grant.status]}, grant.decision_reason)
    _sync(grant.enrollment_id)
    return grant


@transaction.atomic
def revoke(grant_id: uuid.UUID, *, from_month: date, reason: str) -> DiscountGrant:
    """Encerra o desconto a partir de um mês. Parcela já paga não muda."""
    reason = check_reason(reason)
    grant = _locked(grant_id, Status.APPROVED, "Só descontos aprovados podem ser encerrados.")
    last = calc.add_months(calc.month_of(from_month), -1)
    if grant.end_month is None or last < grant.end_month:
        before, grant.end_month = grant.end_month, last
    else:
        raise _invalid("from_month", "O desconto já termina antes desse mês.")
    grant.status, grant.decision_reason = Status.REVOKED, reason
    grant.save()
    _audit(
        grant, AuditAction.UPDATE,
        {"status": [Status.APPROVED.value, grant.status], "end_month": [str(before) if before else None, str(last)]},
        reason,
    )  # fmt: skip
    _sync(grant.enrollment_id)
    return grant


def grants_in_units(units: set[uuid.UUID] | None, status: str | None) -> list[DiscountGrant]:
    qs = DiscountGrant.objects.select_related("discount_type")
    if units is not None:
        qs = qs.filter(unit_id__in=units)
    if status:
        qs = qs.filter(Q(status=status))
    return list(qs)
