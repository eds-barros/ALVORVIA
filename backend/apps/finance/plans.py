"""Planos de pagamento (HU-FIN-001; RF-FIN-001; RN-FIN-001, RN-FIN-008)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.interfaces import level_steps
from apps.enrollment.interfaces import EnrollmentInfo, chosen_plans
from apps.finance import calc
from apps.finance.models import EnrollmentAccount, PaymentPlan, PaymentPlanLevel
from apps.institution.interfaces import period_info

MAX_INSTALLMENTS = 24
MAX_DAY = 31


@dataclass(frozen=True)
class PlanInput:
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    name: str
    total_amount: Decimal
    installments_count: int
    first_month: date
    due_day: int
    level_ids: list[uuid.UUID]
    first_on_enrollment: bool = False
    late_entry: str = PaymentPlan.LateEntry.REMAINING
    exit_policy: str = calc.CANCEL_FUTURE
    lock_policy: str = calc.CANCEL_FUTURE
    late_fee_pct: Decimal = calc.ZERO
    late_interest_pct: Decimal = calc.ZERO
    punctuality_pct: Decimal = calc.ZERO
    stacking: str = calc.HIGHEST
    is_active: bool = True
    is_option: bool = False


# Depois da primeira escolha ou matrícula, só estes campos mudam (RN-FIN-001).
FREE = {"name", "is_active", "is_option", "level_ids"}
TERMS = [f.name for f in fields(PlanInput) if f.name not in FREE]


def _invalid(field: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field: [message]})


def terms(plan: PaymentPlan | PlanInput) -> calc.Terms:
    return calc.Terms(
        total=plan.total_amount,
        count=plan.installments_count,
        first_month=calc.month_of(plan.first_month),
        due_day=plan.due_day,
        first_on_enrollment=plan.first_on_enrollment,
        only_remaining=plan.late_entry == PaymentPlan.LateEntry.REMAINING,
    )


def late_terms(plan: PaymentPlan | None) -> calc.LateTerms:
    """Encargos do plano. O saldo importado já vem com o valor em aberto e não recebe outros."""
    if plan is None:
        return calc.LateTerms()
    return calc.LateTerms(plan.late_fee_pct, plan.late_interest_pct, plan.punctuality_pct)


def check_terms(count: int, due_day: int, total: Decimal) -> None:
    if not 1 <= count <= MAX_INSTALLMENTS:
        raise _invalid("installments_count", f"Use de 1 a {MAX_INSTALLMENTS} parcelas.")
    if not 1 <= due_day <= MAX_DAY:
        raise _invalid("due_day", "Use um dia de 1 a 31.")
    if total < calc.CENT * count:
        raise _invalid("total_amount", "Informe um valor maior que zero em cada parcela.")


def _values(data: PlanInput) -> dict[str, object]:
    check_terms(data.installments_count, data.due_day, data.total_amount)
    name = data.name.strip()
    if not name:
        raise _invalid("name", "Informe o nome.")
    if not data.level_ids:
        raise _invalid("level_ids", "Escolha ao menos uma série.")
    if len(level_steps(data.level_ids)) != len(set(data.level_ids)):
        raise _invalid("level_ids", "Série não encontrada.")
    period = period_info(data.academic_period_id)
    if period is None or period.unit_id != data.unit_id:
        raise _invalid("academic_period_id", "O período letivo não é desta unidade.")
    values: dict[str, object] = {f: getattr(data, f) for f in TERMS}
    return values | {
        "name": name, "is_active": data.is_active, "is_option": data.is_option,
        "first_month": calc.month_of(data.first_month),
    }  # fmt: skip


def get_plan(plan_id: uuid.UUID) -> PaymentPlan:
    plan: PaymentPlan | None = PaymentPlan.objects.filter(id=plan_id).first()
    if plan is None:
        raise NotFoundError("Plano não encontrado.", code="plan_not_found")
    return plan


def used_plans(plan_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    """Planos com parcelas geradas ou já escolhidos por uma família (ADR-0047)."""
    billed = EnrollmentAccount.objects.filter(plan_id__in=plan_ids).values_list("plan_id", flat=True)
    return set(billed) | chosen_plans(plan_ids)


@transaction.atomic
def save_plan(data: PlanInput, plan: PaymentPlan | None = None) -> PaymentPlan:
    values = _values(data)
    if plan is None:
        item, action = PaymentPlan(), AuditAction.CREATE
    else:
        # A trava impede que uma matrícula comece a usar o plano enquanto as condições mudam.
        item, action = PaymentPlan.objects.select_for_update().get(id=plan.id), AuditAction.UPDATE
        if used_plans([item.id]) and any(getattr(item, f) != values[f] for f in TERMS):
            raise ConflictError(
                "O plano já foi escolhido ou tem parcelas. Mude só o nome, a situação e as séries, ou crie outro.",
                code="plan_in_use",
            )
    changes = {
        f: [None if plan is None else str(getattr(item, f)), str(v)]
        for f, v in values.items()
        if plan is None or getattr(item, f) != v
    }
    for name, value in values.items():
        setattr(item, name, value)
    if PaymentPlan.objects.filter(
        unit_id=item.unit_id, academic_period_id=item.academic_period_id, name__iexact=item.name
    ).exclude(id=item.id).exists():  # fmt: skip
        raise _invalid("name", "Já existe um plano com este nome neste período.")
    item.save()
    before = {str(x) for x in item.levels.values_list("level_id", flat=True)}
    after = {str(x) for x in data.level_ids}
    item.levels.all().delete()
    try:
        with transaction.atomic():
            PaymentPlanLevel.objects.bulk_create(
                PaymentPlanLevel(
                    plan=item, level_id=level_id, unit_id=item.unit_id,
                    academic_period_id=item.academic_period_id, is_active=item.is_active, is_option=item.is_option,
                )
                for level_id in set(data.level_ids)
            )  # fmt: skip
    except IntegrityError as exc:
        raise ConflictError(
            "Uma das séries já tem outro plano principal ativo neste período. Desative-o ou marque este como opção.",
            code="plan_level_conflict",
        ) from exc
    if before != after:
        changes["level_ids"] = [sorted(before), sorted(after)]  # type: ignore[list-item]
    record(action, entity_type=PaymentPlan._meta.label, entity_id=item.id, unit_id=item.unit_id, changes=changes)
    return item


@transaction.atomic
def delete_plan(plan: PaymentPlan) -> None:
    item = PaymentPlan.objects.select_for_update().get(id=plan.id)
    if used_plans([item.id]):
        raise ConflictError("O plano já foi escolhido ou tem parcelas. Desative-o.", code="plan_in_use")
    record(
        AuditAction.DELETE, entity_type=PaymentPlan._meta.label, entity_id=item.id, unit_id=item.unit_id,
        changes={"name": [item.name, None]},
    )  # fmt: skip
    item.delete()


def plan_for(info: EnrollmentInfo) -> PaymentPlan | None:
    """Plano da matrícula, travado contra mudança das condições. Chamar dentro da transação.

    Vale o que a família escolheu, mesmo que tenha sido desativado depois. Sem escolha, ou se a matrícula
    mudou de unidade antes de gerar as parcelas, vale o plano principal da série.
    """
    if info.payment_plan_id is not None:
        chosen: PaymentPlan | None = (
            PaymentPlan.objects.select_for_update()
            .filter(id=info.payment_plan_id, unit_id=info.unit_id, academic_period_id=info.academic_period_id)
            .first()
        )
        if chosen is not None:
            return chosen
    found = PaymentPlanLevel.objects.filter(
        unit_id=info.unit_id, academic_period_id=info.academic_period_id, level_id=info.level_id,
        is_active=True, is_option=False,
    ).first()  # fmt: skip
    if found is None:
        return None
    plan: PaymentPlan = PaymentPlan.objects.select_for_update().get(id=found.plan_id)
    return plan if plan.is_active else None


def with_plan(enrollments: list[EnrollmentInfo]) -> set[uuid.UUID]:
    """Matrículas para as quais ``plan_for`` acharia um plano."""
    main = set(
        PaymentPlanLevel.objects.filter(
            academic_period_id__in={e.academic_period_id for e in enrollments}, is_active=True, is_option=False
        ).values_list("unit_id", "academic_period_id", "level_id")
    )
    chosen = set(
        PaymentPlan.objects.filter(id__in={e.payment_plan_id for e in enrollments if e.payment_plan_id}).values_list(
            "id", "unit_id", "academic_period_id"
        )
    )
    return {
        e.id
        for e in enrollments
        if (e.unit_id, e.academic_period_id, e.level_id) in main
        or (e.payment_plan_id, e.unit_id, e.academic_period_id) in chosen
    }
