"""API da inadimplência e da régua de cobrança (HU-FIN-005, T-151)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from django.db.models import Count, Q, QuerySet
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access.interfaces import request_access, scope_queryset
from apps.core.api.pagination import StandardPagination
from apps.core.api.request import actor_id
from apps.finance import delinquency, dunning
from apps.finance.api import serializers as s
from apps.finance.api.views import NO_STORE, TAG, FinanceView, _options, _units, _uuid_param, _valid
from apps.finance.models import DunningNotice, DunningStep, Installment
from apps.people.interfaces import find_payers, person_names, student_infos

DELINQUENCY = "finance.delinquency.view"
DUNNING = "finance.dunning.manage"
RECENT = timedelta(days=30)


def delinquency_scope(request: Request) -> QuerySet[Installment]:
    """Parcelas das unidades do perfil, com os filtros de unidade e busca."""
    scope = scope_queryset(request, Installment.objects.all(), DELINQUENCY, unit_field="account__unit_id")
    if unit_id := _uuid_param(request, "unit"):
        scope = scope.filter(account__unit_id=unit_id)
    if term := request.query_params.get("q", "").strip():
        students, persons = find_payers(term)
        scope = scope.filter(Q(account__student_id__in=students) | Q(account__payer_person_id__in=persons))
    return scope


class MonthlyView(FinanceView):
    """Previsto e recebido nos últimos seis meses, para o gráfico do painel de início."""

    required_permission = DELINQUENCY

    @extend_schema(tags=TAG, responses=s.FinanceMonthSerializer(many=True), operation_id="finance_monthly")
    def get(self, request: Request) -> Response:
        scope = scope_queryset(request, Installment.objects.all(), DELINQUENCY, unit_field="account__unit_id")
        rows = delinquency.monthly(scope, timezone.localdate())
        return Response(s.FinanceMonthSerializer(rows, many=True).data, headers=NO_STORE)


class DelinquencyView(FinanceView):
    required_permission = DELINQUENCY

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("q", str, description="Aluno, RA ou responsável financeiro"),
            OpenApiParameter("unit", uuid.UUID),
            OpenApiParameter("page", int),
            OpenApiParameter("page_size", int),
        ],
        responses=s.DelinquencySerializer,
        summary="Inadimplência por responsável",
    )
    def get(self, request: Request) -> Response:
        today = timezone.localdate()
        scope = delinquency_scope(request)
        found = delinquency.report(scope, today)
        paginator = StandardPagination()
        page: list[delinquency.Debtor] = list(paginator.paginate_queryset(found.debtors, request, view=self) or [])  # type: ignore[arg-type]
        payload = {
            "amount": found.amount,
            "updated_amount": found.updated_amount,
            "installments": found.installments,
            "rate": delinquency.rate(scope, today),
            "buckets": found.buckets,
            "count": len(found.debtors),
            "results": self._rows(request, page),
            "units": _options(_units(request, DELINQUENCY)),
        }
        return Response(s.DelinquencySerializer(payload).data, headers=NO_STORE)

    def _rows(self, request: Request, page: list[delinquency.Debtor]) -> list[dict[str, Any]]:
        payers = person_names({d.payer_person_id for d in page})
        students = student_infos({x for d in page for x in d.student_ids})
        notices = delinquency.last_notices(d.payer_person_id for d in page)
        can_remind = request_access(request).has(DUNNING)
        rows = []
        for d in page:
            last = notices.get(d.payer_person_id)
            sent_today = last is not None and last.sent_on == timezone.localdate() and last.outcome == "sent"
            rows.append(
                {
                    "payer_id": d.payer_person_id,
                    "payer_name": payers.get(d.payer_person_id, ""),
                    "students": sorted(students[x].name for x in d.student_ids if x in students),
                    "installments": d.installments,
                    "amount": d.amount,
                    "updated_amount": d.updated_amount,
                    "max_delay": d.max_delay,
                    "last_notice": last,
                    "can_remind": can_remind and not sent_today,
                }
            )
        return rows


class ReminderView(FinanceView):
    required_permission = DUNNING

    @extend_schema(
        tags=TAG, request=None, responses=s.ReminderResultSerializer,
        summary="Envia um lembrete com as parcelas vencidas do responsável",
    )  # fmt: skip
    def post(self, request: Request, payer_id: uuid.UUID) -> Response:
        units = request_access(request).units_for(DUNNING)
        outcome = dunning.remind(payer_id, None if units is None else set(units), actor_id=actor_id(request))
        return Response(s.ReminderResultSerializer({"outcome": outcome}).data, headers=NO_STORE)


class DunningView(FinanceView):
    required_permission = DUNNING

    @extend_schema(tags=TAG, responses=s.DunningSerializer, summary="Régua de cobrança")
    def get(self, request: Request) -> Response:
        window = dunning.contact_window(None)
        recent = scope_queryset(
            request, DunningNotice.objects.filter(sent_on__gte=timezone.localdate() - RECENT), DUNNING,
            unit_field="installment__account__unit_id",
        )  # fmt: skip
        totals = dict(recent.order_by().values_list("outcome").annotate(total=Count("id")))
        payload = {
            "steps": DunningStep.objects.all(),
            "start_hour": window.start_hour,
            "end_hour": window.end_hour,
            "weekdays_only": window.weekdays_only,
            **{o: totals.get(o, 0) for o in DunningNotice.Outcome.values},
        }
        return Response(s.DunningSerializer(payload).data)


class DunningStepListView(FinanceView):
    required_permission = DUNNING

    @extend_schema(
        tags=TAG, request=s.DunningStepInputSerializer, responses={201: s.DunningStepSerializer}, summary="Cria a etapa"
    )
    def post(self, request: Request) -> Response:
        step = dunning.save_step(dunning.StepInput(**_valid(s.DunningStepInputSerializer, request)))
        return Response(s.DunningStepSerializer(step).data, status=status.HTTP_201_CREATED)


class DunningSuggestedView(FinanceView):
    required_permission = DUNNING

    @extend_schema(
        tags=TAG, request=None, responses={201: s.DunningStepSerializer(many=True)},
        summary="Cria a régua sugerida, desligada",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        steps = dunning.create_suggested()
        return Response(s.DunningStepSerializer(steps, many=True).data, status=status.HTTP_201_CREATED)


class DunningStepView(FinanceView):
    required_permission = DUNNING

    @extend_schema(
        tags=TAG, request=s.DunningStepInputSerializer, responses=s.DunningStepSerializer, summary="Altera a etapa"
    )
    def put(self, request: Request, step_id: uuid.UUID) -> Response:
        data = dunning.StepInput(**_valid(s.DunningStepInputSerializer, request))
        return Response(s.DunningStepSerializer(dunning.save_step(data, dunning.get_step(step_id))).data)

    @extend_schema(tags=TAG, responses={204: None}, summary="Exclui a etapa")
    def delete(self, request: Request, step_id: uuid.UUID) -> Response:
        dunning.delete_step(dunning.get_step(step_id))
        return Response(status=status.HTTP_204_NO_CONTENT)
