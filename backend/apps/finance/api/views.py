"""API do Financeiro: ``/api/v1/finance/`` (HU-FIN-001; RF-FIN-001, RF-FIN-002, RF-FIN-014)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import Count, F, Q, QuerySet, Sum
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, ModuleEnabled, can_access_unit, request_access, scope_queryset
from apps.core.api.pagination import StandardPagination
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import curriculum_options, level_steps
from apps.enrollment.interfaces import EnrollmentInfo, active_enrollments, any_enrollment_info, enrollment_infos
from apps.finance import calc, discounts, installments, payments, plans
from apps.finance.adapters import registry
from apps.finance.api import serializers as s
from apps.finance.models import Charge, DiscountGrant, DiscountType, EnrollmentAccount, Installment, PaymentPlan
from apps.identity.interfaces import user_display
from apps.institution.interfaces import PeriodInfo, active_units, period_names, unit_names, unit_periods
from apps.people.interfaces import find_payers, person_names, student_infos

TAG = ["finance"]
PLAN = "finance.plan.manage"
VIEW = "finance.installment.view"
MANAGE = "finance.installment.manage"
RECEIVE = "finance.payment.manage"
GRANT = "finance.discount.grant"
APPROVE = "finance.discount.approve"
PENDING_LIMIT = 200
DISCOUNT_LIMIT = 200
NO_STORE = {"Cache-Control": "no-store"}
OVERDUE = "overdue"
DUE = "due"
REVIEW = "review"
FILTERS = (DUE, OVERDUE, "paid", "waived", "cancelled", REVIEW)


class FinanceView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
    required_module = "finance"


def _invalid_param(name: str, message: str) -> DomainError:
    return DomainError("Parâmetro inválido.", code="validation_error", errors={name: [message]})


def _uuid_param(request: Request, name: str) -> uuid.UUID | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise _invalid_param(name, "UUID inválido.") from None


def _date_param(request: Request, name: str) -> date | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise _invalid_param(name, "Data inválida.") from None


def _valid(serializer_class: type, request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


def _units(request: Request, permission: str) -> list[tuple[uuid.UUID, str]]:
    allowed = request_access(request).units_for(permission)
    return [(uid, name) for uid, name in active_units() if allowed is None or uid in allowed]


def _options(rows: Iterable[tuple[uuid.UUID, str]]) -> list[dict[str, Any]]:
    return [{"id": i, "name": name} for i, name in rows]


# ------------------------------------------------------------------------------------------- planos


def _plan_rows(items: list[PaymentPlan]) -> list[dict[str, Any]]:
    units = unit_names({p.unit_id for p in items})
    periods = period_names({p.academic_period_id for p in items})
    levels = {p.id: [x.level_id for x in p.levels.all()] for p in items}
    steps = level_steps({x for group in levels.values() for x in group})
    used = plans.used_plans([p.id for p in items])
    rows = []
    for p in items:
        row = {
            f: getattr(p, f)
            for f in ("id", "name", "is_active", "is_option", *plans.TERMS)
        }  # fmt: skip
        found = sorted((steps[x], x) for x in levels[p.id] if x in steps)
        row |= {
            "unit_name": units.get(p.unit_id, ""),
            "period_name": periods.get(p.academic_period_id, ""),
            "installment_amount": calc.split(p.total_amount, p.installments_count)[0],
            "is_in_use": p.id in used,
            "levels": [{"id": x, "name": name} for (_, name), x in found],
        }
        rows.append(row)
    return rows


def _plan_response(plan: PaymentPlan, code: int = status.HTTP_200_OK) -> Response:
    return Response(s.PaymentPlanSerializer(_plan_rows([plan])[0]).data, status=code)


def _check_plan_unit(request: Request, unit_id: uuid.UUID) -> None:
    if not can_access_unit(request, PLAN, unit_id):
        raise PermissionDeniedError("Seu perfil não alcança esta unidade.", code="unit_out_of_scope")


def _plan(request: Request, plan_id: uuid.UUID) -> PaymentPlan:
    plan = plans.get_plan(plan_id)
    _check_plan_unit(request, plan.unit_id)
    return plan


class PlanOptionsView(FinanceView):
    required_permission = PLAN

    @extend_schema(tags=TAG, responses=s.PlanOptionsSerializer, summary="Opções do plano de pagamento")
    def get(self, request: Request) -> Response:
        units = _units(request, PLAN)
        periods = [
            {"id": p.id, "name": p.name, "unit_id": uid, "start_date": p.start_date}
            for uid, _ in units
            for p in unit_periods(uid)
        ]
        curricula = [{"id": c.id, "name": c.label, "levels": _options(c.levels)} for c in curriculum_options()]
        payload = {"units": _options(units), "periods": periods, "curricula": curricula}
        return Response(s.PlanOptionsSerializer(payload).data)


class PlanListView(FinanceView):
    required_permission = PLAN

    @extend_schema(tags=TAG, responses=s.PaymentPlanSerializer(many=True), summary="Planos de pagamento")
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, PaymentPlan.objects.prefetch_related("levels"), PLAN)
        rows = _plan_rows(list(qs.order_by("-is_active", "-first_month", "name")))
        return Response(s.PaymentPlanSerializer(rows, many=True).data)

    @extend_schema(
        tags=TAG, request=s.PaymentPlanInputSerializer, responses={201: s.PaymentPlanSerializer}, summary="Cria o plano"
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = plans.PlanInput(**_valid(s.PaymentPlanInputSerializer, request))
        _check_plan_unit(request, data.unit_id)
        return _plan_response(plans.save_plan(data), status.HTTP_201_CREATED)


class PlanPreviewView(FinanceView):
    required_permission = PLAN

    @extend_schema(
        tags=TAG, request=s.PlanTermsSerializer, responses=s.PlanPreviewLineSerializer(many=True),
        summary="Simula as parcelas de quem entra no início do período",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.PlanTermsSerializer, request)
        plans.check_terms(data["installments_count"], data["due_day"], data["total_amount"])
        first = calc.month_of(data["first_month"])
        terms = calc.Terms(data["total_amount"], data["installments_count"], first, data["due_day"])
        return Response(
            s.PlanPreviewLineSerializer(calc.schedule(terms, since=first, not_before=first), many=True).data
        )


class PlanView(FinanceView):
    required_permission = PLAN

    @extend_schema(tags=TAG, responses=s.PaymentPlanSerializer, summary="Plano de pagamento")
    def get(self, request: Request, plan_id: uuid.UUID) -> Response:
        return _plan_response(_plan(request, plan_id))

    @extend_schema(
        tags=TAG, request=s.PaymentPlanInputSerializer, responses=s.PaymentPlanSerializer, summary="Altera o plano"
    )
    def put(self, request: Request, plan_id: uuid.UUID) -> Response:
        plan = _plan(request, plan_id)
        data = plans.PlanInput(**_valid(s.PaymentPlanInputSerializer, request))
        _check_plan_unit(request, data.unit_id)
        return _plan_response(plans.save_plan(data, plan))

    @extend_schema(tags=TAG, responses={204: None}, summary="Exclui o plano sem uso")
    def delete(self, request: Request, plan_id: uuid.UUID) -> Response:
        plans.delete_plan(_plan(request, plan_id))
        return Response(status=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------------------- parcelas


def _is_stale(charge: Charge, today: date) -> bool:
    return charge.status == Charge.Status.ISSUED and charge.is_day_only and charge.due_date < today


def _charge_row(charge: Charge) -> dict[str, Any]:
    return {
        "id": charge.id, "status": charge.status, "error": charge.last_error, "is_day_only": charge.is_day_only,
        "can_simulate": charge.status == Charge.Status.ISSUED and charge.provider == registry.FAKE
        and registry.FAKE in registry.providers(),
    }  # fmt: skip


def _installment_rows(request: Request, items: Iterable[Installment]) -> list[dict[str, Any]]:
    rows = list(items)
    accounts = [x.account for x in rows]
    students = student_infos({a.student_id for a in accounts})
    payers = person_names({a.payer_person_id for a in accounts})
    units = unit_names({a.unit_id for a in accounts})
    unit_ids = {a.unit_id for a in accounts}
    manageable = {uid for uid in unit_ids if can_access_unit(request, MANAGE, uid)}
    payable = {uid for uid in unit_ids if can_access_unit(request, RECEIVE, uid)}
    today = timezone.localdate()
    live = {
        c.installment_id: c
        for c in Charge.objects.filter(installment__in=rows, status__in=[*Charge.CURRENT, Charge.Status.REVIEW])
    }
    has_gateway = registry.active_config() is not None
    result = []
    for x in rows:
        charge = live.get(x.id)
        student = students.get(x.account.student_id)
        is_open = x.status == Installment.Status.OPEN
        result.append(
            {
                "id": x.id,
                "enrollment_id": x.account.enrollment_id,
                "student_name": student.name if student else "",
                "registration_number": student.registration_number if student else "",
                "payer_name": payers.get(x.account.payer_person_id, ""),
                "unit_name": units.get(x.account.unit_id, ""),
                "plan_name": x.account.plan_name,
                "sequence": x.sequence,
                "installments_count": x.account.installments_count,
                "description": x.description,
                "competence": x.competence,
                "due_date": x.due_date,
                "original_amount": x.original_amount,
                "amount": x.amount,
                "discount_amount": x.discount_amount,
                "net_amount": x.net_amount,
                "due_today": payments.quote_for(x, today).total if is_open else None,
                "paid_on": x.paid_on,
                "paid_amount": x.paid_amount,
                "needs_review": x.needs_review,
                "status": x.status,
                "is_overdue": is_open and x.due_date < today,
                "cancel_label": x.get_cancel_source_display() if x.cancel_source else "",
                "cancel_reason": x.cancel_reason,
                "can_manage": is_open and x.account.unit_id in manageable,
                "can_receive": is_open and x.account.unit_id in payable,
                "can_reverse": x.status == Installment.Status.PAID and x.account.unit_id in payable,
                "charge": _charge_row(charge) if charge else None,
                "can_charge": is_open
                and has_gateway
                and x.account.unit_id in payable
                and (charge is None or charge.status == Charge.Status.FAILED or _is_stale(charge, today)),
            }
        )
    return result


def _installment_response(request: Request, item: Installment) -> Response:
    fresh = Installment.objects.select_related("account__plan").get(id=item.id)
    return Response(s.InstallmentSerializer(_installment_rows(request, [fresh])[0]).data, headers=NO_STORE)


def _filtered(request: Request) -> QuerySet[Installment]:
    qs = scope_queryset(request, Installment.objects.all(), VIEW, unit_field="account__unit_id")
    if unit_id := _uuid_param(request, "unit"):
        qs = qs.filter(account__unit_id=unit_id)
    if due_from := _date_param(request, "due_from"):
        qs = qs.filter(due_date__gte=due_from)
    if due_to := _date_param(request, "due_to"):
        qs = qs.filter(due_date__lte=due_to)
    if term := request.query_params.get("q", "").strip():
        students, persons = find_payers(term)
        qs = qs.filter(Q(account__student_id__in=students) | Q(account__payer_person_id__in=persons))
    if state := request.query_params.get("status"):
        if state not in FILTERS:
            raise _invalid_param("status", f"Use {', '.join(FILTERS)}.")
        today = timezone.localdate()
        if state == REVIEW:
            qs = qs.filter(needs_review=True)
        elif state in Installment.Status.values:
            qs = qs.filter(status=state)
        else:
            qs = qs.filter(status=Installment.Status.OPEN)
            qs = qs.filter(due_date__lt=today) if state == OVERDUE else qs.filter(due_date__gte=today)
    return qs


def _totals(qs: QuerySet[Installment]) -> dict[str, Any]:
    is_open = Q(status=Installment.Status.OPEN)
    is_overdue = is_open & Q(due_date__lt=timezone.localdate())
    found = qs.aggregate(
        open_count=Count("id", filter=is_open),
        open_amount=Sum(F("amount") - F("discount_amount"), filter=is_open),
        overdue_count=Count("id", filter=is_overdue),
        overdue_amount=Sum(F("amount") - F("discount_amount"), filter=is_overdue),
        paid_count=Count("id", filter=Q(status=Installment.Status.PAID)),
        paid_amount=Sum("paid_amount"),
        review_count=Count("id", filter=Q(needs_review=True)),
    )
    return {k: v if v is not None else calc.ZERO for k, v in found.items()}


class InstallmentListView(FinanceView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("q", str, description="Aluno, RA ou responsável financeiro"),
            OpenApiParameter("unit", uuid.UUID),
            OpenApiParameter("status", str, enum=FILTERS),
            OpenApiParameter("due_from", date),
            OpenApiParameter("due_to", date),
            OpenApiParameter("page", int),
            OpenApiParameter("page_size", int),
        ],
        responses=s.InstallmentPageSerializer,
        summary="Parcelas",
    )
    def get(self, request: Request) -> Response:
        qs = _filtered(request)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(
            qs.select_related("account__plan").order_by("due_date", "account_id", "sequence"), request, view=self
        )
        payload = {
            "count": paginator.page.paginator.count,  # type: ignore[union-attr]
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": _installment_rows(request, page or []),
            "totals": _totals(qs),
            "units": _options(_units(request, VIEW)),
        }
        return Response(s.InstallmentPageSerializer(payload).data, headers=NO_STORE)


def _check_installment(request: Request, installment_id: uuid.UUID, permission: str = MANAGE) -> None:
    unit_id = Installment.objects.filter(id=installment_id).values_list("account__unit_id", flat=True).first()
    if unit_id is None or not can_access_unit(request, permission, unit_id):
        raise NotFoundError("Parcela não encontrada.", code="installment_not_found")


class InstallmentDueDateView(FinanceView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.InstallmentDueDateSerializer, responses=s.InstallmentSerializer, summary="Muda o vencimento"
    )  # fmt: skip
    def post(self, request: Request, installment_id: uuid.UUID) -> Response:
        data = _valid(s.InstallmentDueDateSerializer, request)
        _check_installment(request, installment_id)
        return _installment_response(request, installments.change_due_date(installment_id, **data))


class InstallmentCancelView(FinanceView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.InstallmentCancelSerializer, responses=s.InstallmentSerializer, summary="Cancela a parcela"
    )  # fmt: skip
    def post(self, request: Request, installment_id: uuid.UUID) -> Response:
        data = _valid(s.InstallmentCancelSerializer, request)
        _check_installment(request, installment_id)
        return _installment_response(request, installments.cancel(installment_id, **data))


# ---------------------------------------------------------------------------------------- pagamentos


class PaymentQuoteView(FinanceView):
    required_permission = RECEIVE

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("on", date, description="Data do pagamento; hoje, se vazia")],
        responses=s.PaymentQuoteSerializer,
        summary="Valor da parcela em uma data",
    )
    def get(self, request: Request, installment_id: uuid.UUID) -> Response:
        _check_installment(request, installment_id, RECEIVE)
        item = Installment.objects.select_related("account__plan").get(id=installment_id)
        due = payments.quote_for(item, _date_param(request, "on") or timezone.localdate())
        return Response(s.PaymentQuoteSerializer(due).data, headers=NO_STORE)


class PaymentCreateView(FinanceView):
    required_permission = RECEIVE

    @extend_schema(
        tags=TAG, request=s.PaymentInputSerializer, responses=s.InstallmentSerializer, summary="Registra o pagamento"
    )  # fmt: skip
    def post(self, request: Request, installment_id: uuid.UUID) -> Response:
        data = payments.PaymentInput(**_valid(s.PaymentInputSerializer, request))
        _check_installment(request, installment_id, RECEIVE)
        return _installment_response(
            request, payments.receive(installment_id, data, actor_id=actor_id(request)).installment
        )


class PaymentReversalView(FinanceView):
    required_permission = RECEIVE

    @extend_schema(
        tags=TAG, request=s.PaymentReversalSerializer, responses=s.InstallmentSerializer, summary="Estorna o pagamento"
    )  # fmt: skip
    def post(self, request: Request, installment_id: uuid.UUID) -> Response:
        data = _valid(s.PaymentReversalSerializer, request)
        _check_installment(request, installment_id, RECEIVE)
        return _installment_response(
            request, payments.reverse(installment_id, data["reason"], actor_id=actor_id(request)).installment
        )


# ----------------------------------------------------------------------------------------- descontos


def _total_if_approved(grant: DiscountGrant) -> Decimal | None:
    info = any_enrollment_info(grant.enrollment_id)
    if grant.status != DiscountGrant.Status.PENDING or info is None:
        return None
    total, _ = discounts.total_with(grant, discounts.effective(info.id), discounts.stacking_for(info))
    return total.quantize(calc.CENT)


def _grant_rows(request: Request, items: list[DiscountGrant]) -> list[dict[str, Any]]:
    students = student_infos({g.student_id for g in items})
    units = unit_names({g.unit_id for g in items})
    users = user_display(list({g.requested_by for g in items}))
    actor = actor_id(request)
    rows = []
    for g in items:
        student = students.get(g.student_id)
        is_pending = g.status == DiscountGrant.Status.PENDING
        fields = ("id", "enrollment_id", "percent", "start_month", "end_month", "status", "reason", "decision_reason",
                  "created_at")  # fmt: skip
        rows.append(
            {f: getattr(g, f) for f in fields}
            | {
                "student_name": student.name if student else "",
                "registration_number": student.registration_number if student else "",
                "unit_name": units.get(g.unit_id, ""),
                "type_name": g.discount_type.name,
                "total_percent": _total_if_approved(g),
                "requested_by_name": users.get(g.requested_by, ""),
                "can_decide": is_pending and g.requested_by != actor and can_access_unit(request, APPROVE, g.unit_id),
                "can_revoke": g.status == DiscountGrant.Status.APPROVED and can_access_unit(request, GRANT, g.unit_id),
            }
        )
    return rows


def _grant(request: Request, grant_id: uuid.UUID, permission: str) -> None:
    unit_id = DiscountGrant.objects.filter(id=grant_id).values_list("unit_id", flat=True).first()
    if unit_id is None or not can_access_unit(request, permission, unit_id):
        raise NotFoundError("Desconto não encontrado.", code="discount_not_found")


def _grant_response(request: Request, grant: DiscountGrant, code: int = status.HTTP_200_OK) -> Response:
    return Response(s.DiscountGrantSerializer(_grant_rows(request, [grant])[0]).data, status=code, headers=NO_STORE)


class DiscountTypeListView(FinanceView):
    required_permission = PLAN

    @extend_schema(tags=TAG, responses=s.DiscountTypeSerializer(many=True), summary="Tipos de desconto")
    def get(self, request: Request) -> Response:
        return Response(s.DiscountTypeSerializer(DiscountType.objects.all(), many=True).data)

    @extend_schema(
        tags=TAG, request=s.DiscountTypeInputSerializer, responses={201: s.DiscountTypeSerializer},
        summary="Cria o tipo de desconto",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        item = discounts.save_type(**_valid(s.DiscountTypeInputSerializer, request))
        return Response(s.DiscountTypeSerializer(item).data, status=status.HTTP_201_CREATED)


class DiscountTypeView(FinanceView):
    required_permission = PLAN

    @extend_schema(
        tags=TAG, request=s.DiscountTypeInputSerializer, responses=s.DiscountTypeSerializer,
        summary="Altera o tipo de desconto",
    )  # fmt: skip
    def put(self, request: Request, type_id: uuid.UUID) -> Response:
        item = DiscountType.objects.filter(id=type_id).first()
        if item is None:
            raise NotFoundError("Tipo não encontrado.", code="discount_type_not_found")
        data = _valid(s.DiscountTypeInputSerializer, request)
        return Response(s.DiscountTypeSerializer(discounts.save_type(**data, item=item)).data)


class DiscountListView(APIView):
    """Quem consulta parcelas ou aprova descontos vê os das unidades em que tem a permissão."""

    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "finance"

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("status", str, enum=DiscountGrant.Status.values)],
        responses=s.DiscountGrantSerializer(many=True),
        summary="Bolsas e descontos concedidos",
    )
    def get(self, request: Request) -> Response:
        state = request.query_params.get("status") or None
        if state is not None and state not in DiscountGrant.Status.values:
            raise _invalid_param("status", f"Use {', '.join(DiscountGrant.Status.values)}.")
        access = request_access(request)
        scopes = [access.units_for(p) for p in (VIEW, APPROVE) if access.has(p)]
        if not scopes:
            raise PermissionDeniedError("Você não tem permissão para consultar descontos.")
        units = None if any(x is None for x in scopes) else {u for x in scopes if x is not None for u in x}
        found = discounts.grants_in_units(units, state)[:DISCOUNT_LIMIT]
        return Response(s.DiscountGrantSerializer(_grant_rows(request, found), many=True).data, headers=NO_STORE)


class DiscountDecisionView(FinanceView):
    required_permission = APPROVE

    @extend_schema(
        tags=TAG, request=s.DiscountDecisionSerializer, responses=s.DiscountGrantSerializer,
        summary="Aprova ou recusa o desconto",
    )  # fmt: skip
    def post(self, request: Request, grant_id: uuid.UUID) -> Response:
        data = _valid(s.DiscountDecisionSerializer, request)
        _grant(request, grant_id, APPROVE)
        return _grant_response(request, discounts.decide(grant_id, actor_id=actor_id(request), **data))


class DiscountRevokeView(FinanceView):
    required_permission = GRANT

    @extend_schema(
        tags=TAG, request=s.DiscountRevokeSerializer, responses=s.DiscountGrantSerializer, summary="Encerra o desconto"
    )  # fmt: skip
    def post(self, request: Request, grant_id: uuid.UUID) -> Response:
        data = _valid(s.DiscountRevokeSerializer, request)
        _grant(request, grant_id, GRANT)
        return _grant_response(request, discounts.revoke(grant_id, **data))


class EnrollmentDiscountView(FinanceView):
    required_permission = GRANT

    @extend_schema(
        tags=TAG, request=s.DiscountGrantInputSerializer, responses={201: s.DiscountGrantSerializer},
        summary="Concede bolsa ou desconto",
    )  # fmt: skip
    def post(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        data = discounts.GrantInput(**_valid(s.DiscountGrantInputSerializer, request))
        _enrollment(request, enrollment_id, GRANT)
        grant = discounts.grant_discount(enrollment_id, data, actor_id=actor_id(request))
        return _grant_response(request, grant, status.HTTP_201_CREATED)


# ------------------------------------------------------------------------- matrículas sem parcelas


def _pending(request: Request) -> tuple[list[EnrollmentInfo], dict[uuid.UUID, PeriodInfo]]:
    """Matrículas ativas sem conta, nos períodos não encerrados das unidades do ator."""
    periods = {p.id: p for uid, _ in _units(request, VIEW) for p in unit_periods(uid)}
    found = active_enrollments(periods)
    billed = set(
        EnrollmentAccount.objects.filter(enrollment_id__in=[e.id for e in found]).values_list(
            "enrollment_id", flat=True
        )
    )
    # A importada não gera parcelas: as dívidas dela vieram pelos saldos (ADR-0050).
    return [e for e in found if e.id not in billed and e.confirmed_on is not None and not e.imported], periods


class PendingListView(FinanceView):
    required_permission = VIEW

    @extend_schema(tags=TAG, responses=s.PendingListSerializer, summary="Matrículas ativas sem parcelas")
    def get(self, request: Request) -> Response:
        found, periods = _pending(request)
        ready = plans.with_plan(found)
        students = student_infos({e.student_id for e in found})
        steps = level_steps({e.level_id for e in found})
        units = unit_names({e.unit_id for e in found})
        rows = [
            {
                "enrollment_id": e.id,
                "student_name": students[e.student_id].name,
                "registration_number": students[e.student_id].registration_number,
                "unit_name": units.get(e.unit_id, ""),
                "period_name": periods[e.academic_period_id].name,
                "level_name": steps[e.level_id][1] if e.level_id in steps else "",
                "confirmed_on": e.confirmed_on,
                "has_plan": e.id in ready,
            }
            for e in found
            if e.student_id in students
        ]
        rows.sort(key=lambda r: (not r["has_plan"], r["student_name"]))
        payload = {
            "total": len(rows),
            "ready_total": sum(1 for r in rows if r["has_plan"]),
            "can_manage": request_access(request).has(MANAGE),
            "items": rows[:PENDING_LIMIT],
        }
        return Response(s.PendingListSerializer(payload).data, headers=NO_STORE)


class GenerateView(FinanceView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.GenerateInstallmentsSerializer, responses=s.GenerateInstallmentsResultSerializer,
        summary="Gera as parcelas de matrículas ativas",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.GenerateInstallmentsSerializer, request)
        ids = set(data["enrollment_ids"])
        found = enrollment_infos(ids)
        if len(found) != len(ids) or not all(can_access_unit(request, MANAGE, e.unit_id) for e in found.values()):
            raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
        generated = sum(1 for i in ids if installments.generate(i, start_month=data.get("start_month")) is not None)
        payload = {"generated": generated, "skipped": len(ids) - generated}
        return Response(s.GenerateInstallmentsResultSerializer(payload).data)


def _enrollment(request: Request, enrollment_id: uuid.UUID, permission: str) -> EnrollmentInfo:
    info = any_enrollment_info(enrollment_id)
    if info is None or not can_access_unit(request, permission, info.unit_id):
        raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
    return info


class EnrollmentFinanceView(FinanceView):
    required_permission = VIEW

    @extend_schema(tags=TAG, responses=s.EnrollmentFinanceSerializer, summary="Parcelas e descontos da matrícula")
    def get(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        info = _enrollment(request, enrollment_id, VIEW)
        items = list(
            Installment.objects.filter(account__enrollment_id=enrollment_id)
            .select_related("account__plan")
            .order_by("sequence")
        )
        rows = _installment_rows(request, items)
        payload = {
            "plan_name": rows[0]["plan_name"] if rows else "",
            "payer_name": rows[0]["payer_name"] if rows else "",
            "can_manage": can_access_unit(request, MANAGE, info.unit_id),
            "can_grant": can_access_unit(request, GRANT, info.unit_id) and info.status in discounts.OPEN_ENROLLMENT,
            "approval_limit": discounts.approval_limit(info.unit_id),
            "discount_types": DiscountType.objects.filter(is_active=True),
            "discounts": _grant_rows(
                request, list(DiscountGrant.objects.filter(enrollment_id=info.id).select_related("discount_type"))
            ),
            "installments": rows,
        }
        return Response(s.EnrollmentFinanceSerializer(payload).data, headers=NO_STORE)
