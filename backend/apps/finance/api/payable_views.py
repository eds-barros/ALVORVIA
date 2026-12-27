"""Contas a pagar, fornecedores, categorias e fluxo de caixa (RF-FIN-010, ADR-0052)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from django.db.models import Count, Q, QuerySet, Sum
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access.interfaces import can_access_unit, common_units, request_access, scope_queryset
from apps.audit.interfaces import export_report
from apps.core.api.pagination import StandardPagination
from apps.core.api.reports import FILE_FORMAT, REPORT_FILE
from apps.core.api.request import actor_id
from apps.core.exceptions import NotFoundError, PermissionDeniedError
from apps.core.tabular import Column, TableReport, ensure_exportable, parse_format
from apps.finance import calc, cashflow, payables
from apps.finance.api import payable_serializers as s
from apps.finance.api.report_views import EXPORT, _head, _trail
from apps.finance.api.views import (
    DUE,
    NO_STORE,
    OVERDUE,
    TAG,
    FinanceView,
    _date_param,
    _invalid_param,
    _options,
    _units,
    _uuid_param,
    _valid,
)
from apps.finance.models import ExpenseCategory, Payable, Supplier
from apps.identity.interfaces import user_display
from apps.institution.interfaces import unit_names

VIEW = "finance.payable.view"
MANAGE = "finance.payable.manage"
APPROVE = "finance.payable.approve"
CASHFLOW = "finance.cashflow.view"
FILTERS = ("pending", DUE, OVERDUE, "paid", "rejected", "cancelled")
STATE_LABELS = {
    "pending": "Aguardando aprovação", DUE: "A vencer", OVERDUE: "Vencidas", "paid": "Pagas",
    "rejected": "Recusadas", "cancelled": "Canceladas",
}  # fmt: skip
Status = Payable.Status
UNIT = OpenApiParameter("unit", uuid.UUID)
LIST_PARAMS = [
    OpenApiParameter("q", str, description="Fornecedor, descrição ou número do documento"),
    UNIT,
    OpenApiParameter("category", uuid.UUID),
    OpenApiParameter("status", str, enum=FILTERS),
    OpenApiParameter("due_from", date),
    OpenApiParameter("due_to", date),
]
COLUMNS = (
    Column("Vencimento", "date", 1.9), Column("Fornecedor", width=4), Column("Descrição", width=4.6),
    Column("Documento", excel_only=True), Column("Categoria", width=2.8), Column("Unidade", excel_only=True),
    Column("Competência", "date", excel_only=True), Column("Valor", "money", 2.1), Column("Situação", width=2.4),
    Column("Pago em", "date", 1.9), Column("Valor pago", "money", 2.1),
)  # fmt: skip


def _check_unit(request: Request, permission: str, unit_id: uuid.UUID) -> None:
    if not can_access_unit(request, permission, unit_id):
        raise PermissionDeniedError("Seu perfil não alcança esta unidade.", code="unit_out_of_scope")


def _check_payable(request: Request, payable_id: uuid.UUID, permission: str) -> None:
    unit_id = Payable.objects.filter(id=payable_id).values_list("unit_id", flat=True).first()
    if unit_id is None or not can_access_unit(request, permission, unit_id):
        raise NotFoundError("Conta não encontrada.", code="payable_not_found")


def _rows(request: Request, items: list[Payable]) -> list[dict[str, Any]]:
    unit_ids = {x.unit_id for x in items}
    units = unit_names(unit_ids)
    manageable = {u for u in unit_ids if can_access_unit(request, MANAGE, u)}
    approvable = {u for u in unit_ids if can_access_unit(request, APPROVE, u)}
    users = user_display(list({u for x in items for u in (x.requested_by, x.decided_by) if u}))
    paid = payables.current_payments([x.id for x in items if x.status == Status.PAID])
    totals = payables.series_totals(items)
    actor, today = actor_id(request), timezone.localdate()
    fields = ("id", "unit_id", "supplier_id", "category_id", "description", "document_number", "competence",
              "due_date", "amount", "status", "sequence", "series_count", "status_reason")  # fmt: skip
    rows = []
    for x in items:
        payment, can_manage = paid.get(x.id), x.unit_id in manageable
        row = {f: getattr(x, f) for f in fields} | {
            "unit_name": units.get(x.unit_id, ""),
            "supplier_name": x.supplier.name,
            "category_name": x.category.name,
            "is_overdue": x.status in payables.UNPAID and x.due_date < today,
            "series_total": totals.get(x.series_id) if x.status == Status.PENDING else None,
            "requested_by_name": users.get(x.requested_by, ""),
            "decided_by_name": users.get(x.decided_by, "") if x.decided_by else "",
            "paid_on": payment.paid_on if payment else None,
            "paid_amount": payment.amount if payment else None,
            "can_edit": can_manage and x.status in payables.EDITABLE,
            "can_pay": can_manage and x.status == Status.OPEN,
            "can_reverse": can_manage and x.status == Status.PAID,
            "can_decide": x.status == Status.PENDING and x.requested_by != actor and x.unit_id in approvable,
        }
        rows.append(row)
    return rows


def _response(request: Request, item: Payable) -> Response:
    fresh = Payable.objects.select_related("supplier", "category").get(id=item.id)
    return Response(s.PayableSerializer(_rows(request, [fresh])[0]).data, headers=NO_STORE)


def _filtered(request: Request) -> QuerySet[Payable]:
    qs = scope_queryset(request, Payable.objects.all(), VIEW, unit_field="unit_id")
    if unit_id := _uuid_param(request, "unit"):
        qs = qs.filter(unit_id=unit_id)
    if category_id := _uuid_param(request, "category"):
        qs = qs.filter(category_id=category_id)
    if due_from := _date_param(request, "due_from"):
        qs = qs.filter(due_date__gte=due_from)
    if due_to := _date_param(request, "due_to"):
        qs = qs.filter(due_date__lte=due_to)
    if term := request.query_params.get("q", "").strip():
        qs = qs.filter(
            Q(supplier__name__icontains=term) | Q(description__icontains=term) | Q(document_number__icontains=term)
        )
    if state := request.query_params.get("status"):
        if state not in FILTERS:
            raise _invalid_param("status", f"Use {', '.join(FILTERS)}.")
        today = timezone.localdate()
        if state == OVERDUE:
            qs = qs.filter(status__in=payables.UNPAID, due_date__lt=today)
        elif state == DUE:
            qs = qs.filter(status=Status.OPEN, due_date__gte=today)
        else:
            qs = qs.filter(status=state)
    return qs


def _totals(qs: QuerySet[Payable]) -> dict[str, Any]:
    unpaid = Q(status__in=payables.UNPAID)
    overdue, pending = unpaid & Q(due_date__lt=timezone.localdate()), Q(status=Status.PENDING)
    found = qs.aggregate(
        unpaid_count=Count("id", filter=unpaid), unpaid_amount=Sum("amount", filter=unpaid),
        overdue_count=Count("id", filter=overdue), overdue_amount=Sum("amount", filter=overdue),
        pending_count=Count("id", filter=pending), pending_amount=Sum("amount", filter=pending),
    )  # fmt: skip
    return {k: v if v is not None else calc.ZERO for k, v in found.items()}


class PayableOptionsView(FinanceView):
    required_permission = MANAGE

    @extend_schema(tags=TAG, responses=s.PayableOptionsSerializer, summary="Opções para lançar uma conta")
    def get(self, request: Request) -> Response:
        payload = {
            "units": [{"id": u, "name": n, "approval_limit": payables.approval_limit(u)}
                      for u, n in _units(request, MANAGE)],
            "suppliers": Supplier.objects.filter(is_active=True),
            "categories": ExpenseCategory.objects.filter(is_active=True),
        }  # fmt: skip
        return Response(s.PayableOptionsSerializer(payload).data, headers=NO_STORE)


class PayableListView(FinanceView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[*LIST_PARAMS, OpenApiParameter("page", int), OpenApiParameter("page_size", int)],
        responses=s.PayablePageSerializer,
        summary="Contas a pagar",
    )
    def get(self, request: Request) -> Response:
        qs = _filtered(request)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(
            qs.select_related("supplier", "category").order_by("due_date", "created_at", "id"), request, view=self
        )
        payload = {
            "count": paginator.page.paginator.count,  # type: ignore[union-attr]
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": _rows(request, page or []),
            "totals": _totals(qs),
            "units": _options(_units(request, VIEW)),
            "categories": ExpenseCategory.objects.all(),
        }
        return Response(s.PayablePageSerializer(payload).data, headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=s.PayableInputSerializer, responses={201: s.PayableSerializer(many=True)},
        summary="Lança uma conta ou uma série mensal",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.PayableInputSerializer, request)
        count, mode = data.pop("count"), data.pop("mode")
        _check_unit(request, MANAGE, data["unit_id"])
        items = payables.create(payables.PayableInput(**data), actor_id=actor_id(request), count=count, mode=mode)
        found = list(Payable.objects.select_related("supplier", "category").filter(series_id=items[0].series_id))
        rows = _rows(request, sorted(found, key=lambda x: x.sequence))
        return Response(s.PayableSerializer(rows, many=True).data, status=status.HTTP_201_CREATED, headers=NO_STORE)


class PayableView(FinanceView):
    required_permission = MANAGE

    @extend_schema(tags=TAG, request=s.PayableUpdateSerializer, responses=s.PayableSerializer, summary="Altera a conta")
    def put(self, request: Request, payable_id: uuid.UUID) -> Response:
        data = payables.PayableInput(**_valid(s.PayableUpdateSerializer, request))
        _check_payable(request, payable_id, MANAGE)
        _check_unit(request, MANAGE, data.unit_id)
        return _response(request, payables.update(payable_id, data, actor_id=actor_id(request)))


class PayableDecisionView(FinanceView):
    required_permission = APPROVE

    @extend_schema(
        tags=TAG, request=s.PayableDecisionSerializer, responses=s.PayableSerializer,
        summary="Aprova ou recusa as contas pendentes do lançamento",
    )  # fmt: skip
    def post(self, request: Request, payable_id: uuid.UUID) -> Response:
        data = _valid(s.PayableDecisionSerializer, request)
        _check_payable(request, payable_id, APPROVE)
        return _response(request, payables.decide(payable_id, actor_id=actor_id(request), **data))


class PayableCancelView(FinanceView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.PayableCancelSerializer, responses=s.PayableSerializer, summary="Cancela a conta"
    )  # fmt: skip
    def post(self, request: Request, payable_id: uuid.UUID) -> Response:
        data = _valid(s.PayableCancelSerializer, request)
        _check_payable(request, payable_id, MANAGE)
        return _response(request, payables.cancel(payable_id, **data))


class PayablePayView(FinanceView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.PayablePaymentSerializer, responses=s.PayableSerializer,
        summary="Registra o pagamento da conta",
    )  # fmt: skip
    def post(self, request: Request, payable_id: uuid.UUID) -> Response:
        data = payables.PaymentInput(**_valid(s.PayablePaymentSerializer, request))
        _check_payable(request, payable_id, MANAGE)
        return _response(request, payables.pay(payable_id, data, actor_id=actor_id(request)))


class PayableReversalView(FinanceView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.PayableReversalSerializer, responses=s.PayableSerializer,
        summary="Estorna o pagamento da conta",
    )  # fmt: skip
    def post(self, request: Request, payable_id: uuid.UUID) -> Response:
        data = _valid(s.PayableReversalSerializer, request)
        _check_payable(request, payable_id, MANAGE)
        return _response(request, payables.reverse(payable_id, reason=data["reason"], actor_id=actor_id(request)))


# ------------------------------------------------------------------------------ fornecedores e categorias


class SupplierListView(FinanceView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(tags=TAG, responses=s.SupplierSerializer(many=True), summary="Fornecedores")
    def get(self, request: Request) -> Response:
        return Response(s.SupplierSerializer(Supplier.objects.all(), many=True).data, headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=s.SupplierInputSerializer, responses={201: s.SupplierSerializer}, summary="Cria o fornecedor"
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        item = payables.save_supplier(**_valid(s.SupplierInputSerializer, request))
        return Response(s.SupplierSerializer(item).data, status=status.HTTP_201_CREATED, headers=NO_STORE)


class SupplierView(FinanceView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.SupplierInputSerializer, responses=s.SupplierSerializer, summary="Altera o fornecedor"
    )  # fmt: skip
    def put(self, request: Request, supplier_id: uuid.UUID) -> Response:
        item = Supplier.objects.filter(id=supplier_id).first()
        if item is None:
            raise NotFoundError("Fornecedor não encontrado.", code="supplier_not_found")
        data = _valid(s.SupplierInputSerializer, request)
        return Response(s.SupplierSerializer(payables.save_supplier(**data, item=item)).data, headers=NO_STORE)


class CategoryListView(FinanceView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(tags=TAG, responses=s.ExpenseCategorySerializer(many=True), summary="Categorias de despesa")
    def get(self, request: Request) -> Response:
        return Response(s.ExpenseCategorySerializer(ExpenseCategory.objects.all(), many=True).data)

    @extend_schema(
        tags=TAG, request=s.ExpenseCategoryInputSerializer, responses={201: s.ExpenseCategorySerializer},
        summary="Cria a categoria de despesa",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        item = payables.save_category(**_valid(s.ExpenseCategoryInputSerializer, request))
        return Response(s.ExpenseCategorySerializer(item).data, status=status.HTTP_201_CREATED)


class CategoryView(FinanceView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.ExpenseCategoryInputSerializer, responses=s.ExpenseCategorySerializer,
        summary="Altera a categoria de despesa",
    )  # fmt: skip
    def put(self, request: Request, category_id: uuid.UUID) -> Response:
        item = ExpenseCategory.objects.filter(id=category_id).first()
        if item is None:
            raise NotFoundError("Categoria não encontrada.", code="expense_category_not_found")
        data = _valid(s.ExpenseCategoryInputSerializer, request)
        return Response(s.ExpenseCategorySerializer(payables.save_category(**data, item=item)).data)


# ------------------------------------------------------------------------------------- caixa e relatório


class CashFlowView(FinanceView):
    required_permission = CASHFLOW

    @extend_schema(
        tags=TAG, parameters=[UNIT], responses=s.CashFlowSerializer,
        summary="Fluxo de caixa: dois meses atrás até três à frente",
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        units = request_access(request).units_for(CASHFLOW)
        if unit_id := _uuid_param(request, "unit"):
            _check_unit(request, CASHFLOW, unit_id)
            units = frozenset({unit_id})
        found = cashflow.flow(None if units is None else set(units), timezone.localdate())
        payload = {
            "months": found.months, "categories": found.categories, "units": _options(_units(request, CASHFLOW)),
        }  # fmt: skip
        return Response(s.CashFlowSerializer(payload).data, headers=NO_STORE)


def _state(item: Payable, today: date) -> str:
    if item.status == Status.OPEN:
        return "Vencida" if item.due_date < today else "A vencer"
    return str(item.get_status_display())


class PayableReportView(FinanceView):
    """As contas com os mesmos filtros da lista."""

    required_permission = EXPORT

    @extend_schema(
        tags=TAG, parameters=[*LIST_PARAMS, FILE_FORMAT], responses=REPORT_FILE, summary="Exporta as contas a pagar"
    )  # fmt: skip
    def get(self, request: Request) -> HttpResponse:
        fmt = parse_format(request.query_params.get("file_format"))
        qs, units = _filtered(request), common_units(request, EXPORT, VIEW)
        if units is not None:
            qs = qs.filter(unit_id__in=list(units))
        ensure_exportable(qs.count(), fmt)
        items = list(qs.select_related("supplier", "category").order_by("due_date", "created_at", "id"))
        names, today = unit_names({x.unit_id for x in items}), timezone.localdate()
        paid = payables.current_payments([x.id for x in items if x.status == Status.PAID])
        rows: list[list[Any]] = []
        for x in items:
            payment = paid.get(x.id)
            part = f" ({x.sequence}/{x.series_count})" if x.series_count > 1 else ""
            rows.append(
                [
                    x.due_date, x.supplier.name, f"{x.description}{part}", x.document_number, x.category.name,
                    names.get(x.unit_id), x.competence, x.amount, _state(x, today),
                    payment.paid_on if payment else None, payment.amount if payment else None,
                ]
            )  # fmt: skip
        valid = [x.amount for x in items if x.status not in (Status.CANCELLED, Status.REJECTED)]
        total: list[Any] = [
            "Total", None, None, None, None, None, None, sum(valid, calc.ZERO), None, None,
            sum((p.amount for p in paid.values()), calc.ZERO),
        ]  # fmt: skip
        report = TableReport(
            "Contas a pagar", COLUMNS, rows, self._filters(request), total,
            ["O total não soma contas canceladas nem recusadas."],
        )  # fmt: skip
        trail = _trail(request, "unit", "category", "status", "due_from", "due_to")
        return export_report(request, report, fmt, entity_type=Payable._meta.label, filters=trail)

    def _filters(self, request: Request) -> list[tuple[str, str]]:
        rows = _head(request, request.query_params.get("unit", ""))
        since, until = _date_param(request, "due_from"), _date_param(request, "due_to")
        if since or until:
            parts = [f"de {since:%d/%m/%Y}" if since else "", f"até {until:%d/%m/%Y}" if until else ""]
            rows.append(("Vencimento", " ".join(p for p in parts if p)))
        if category_id := _uuid_param(request, "category"):
            name = ExpenseCategory.objects.filter(id=category_id).values_list("name", flat=True).first()
            rows.append(("Categoria", name or ""))
        rows.append(("Situação", STATE_LABELS.get(request.query_params.get("status", ""), "Todas")))
        return rows
