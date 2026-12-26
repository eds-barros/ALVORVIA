"""Planos de pagamento oferecidos à família na rematrícula (RF-POR-005, ADR-0047)."""

from __future__ import annotations

import uuid
from collections import defaultdict

from django.db import connection
from django.utils import timezone

from apps.core.ports import PlanLine, PlanOffer
from apps.finance import calc
from apps.finance.models import PaymentPlan, PaymentPlanLevel
from apps.finance.plans import terms
from apps.platform.interfaces import schema_has_module


def _offer(plan: PaymentPlan) -> PlanOffer:
    """O que seria cobrado se a matrícula fosse efetivada hoje, pela mesma conta da geração."""
    today = timezone.localdate()
    lines = calc.schedule(terms(plan), since=today, not_before=today)
    return PlanOffer(
        id=plan.id, name=plan.name, version=plan.updated_at.isoformat(), is_main=not plan.is_option,
        first_on_enrollment=plan.first_on_enrollment, punctuality_pct=plan.punctuality_pct,
        lines=tuple(PlanLine(x.sequence, x.due_date, x.amount) for x in lines),
    )  # fmt: skip


class PaymentPlans:
    """Implementa ``core.ports.PaymentPlanPort``."""

    def offers(
        self, unit_id: uuid.UUID, period_id: uuid.UUID, level_ids: set[uuid.UUID]
    ) -> dict[uuid.UUID, list[PlanOffer]]:
        if not schema_has_module(connection.schema_name, "finance"):  # type: ignore[attr-defined]
            return {}
        rows = PaymentPlanLevel.objects.filter(
            unit_id=unit_id, academic_period_id=period_id, level_id__in=level_ids, is_active=True
        ).select_related("plan")
        found: dict[uuid.UUID, list[PlanOffer]] = defaultdict(list)
        for row in rows.order_by("is_option", "plan__name"):
            # Sem mês a cobrar, a matrícula não geraria parcelas com este plano.
            if (offer := _offer(row.plan)).lines:
                found[row.level_id].append(offer)
        return dict(found)

    def offer(self, plan_id: uuid.UUID) -> PlanOffer | None:
        plan = PaymentPlan.objects.filter(id=plan_id).first()
        return _offer(plan) if plan else None

    def names(self, plan_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
        return dict(PaymentPlan.objects.filter(id__in=plan_ids).values_list("id", "name"))

    def lock(self, plan_id: uuid.UUID) -> None:
        PaymentPlan.objects.select_for_update().filter(id=plan_id).first()
