"""API do almoxarifado: ``/api/v1/supplies/`` (RF-SUP-001, ADR-0057).

Itens valem para a escola; locais, saldos, movimentos e requisições seguem as unidades do perfil.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from django.db.models import Count, F, Q, QuerySet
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
from apps.identity.interfaces import user_display
from apps.institution.interfaces import active_units, unit_names
from apps.supplies import services
from apps.supplies.api import serializers as s
from apps.supplies.models import StockItem, StockLevel, StockLocation, StockMovement, SupplyRequest

TAG = ["supplies"]
VIEW = "supplies.stock.view"
MANAGE = "supplies.stock.manage"
REQUEST = "supplies.request.create"
NO_STORE = {"Cache-Control": "no-store"}
LOW = Q(minimum__gt=0, quantity__lte=F("minimum"))
SITUATIONS = {"low": LOW, "empty": Q(quantity=0)}
PAGING = [OpenApiParameter("page", int), OpenApiParameter("page_size", int)]
STATUS = OpenApiParameter("status", str, enum=SupplyRequest.Status.values)


class SuppliesView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
    required_module = "supplies"
    required_permission = MANAGE


def _valid(serializer_class: type, request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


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


def _choice_param(request: Request, name: str, options: Any) -> str:
    raw = request.query_params.get(name, "")
    if raw and raw not in options:
        raise _invalid_param(name, f"Use {', '.join(options)}.")
    return raw


def _page(view: APIView, request: Request, qs: QuerySet[Any]) -> tuple[list[Any], dict[str, Any]]:
    paginator = StandardPagination()
    rows = paginator.paginate_queryset(qs, request, view=view) or []
    return rows, {
        "count": paginator.page.paginator.count,  # type: ignore[union-attr]
        "next": paginator.get_next_link(),
        "previous": paginator.get_previous_link(),
    }


def _check_locations(request: Request, *location_ids: uuid.UUID | None) -> None:
    """Local de unidade fora do perfil responde como inexistente."""
    wanted = {x for x in location_ids if x}
    units = dict(StockLocation.objects.filter(id__in=wanted).values_list("id", "unit_id"))
    if any(x not in units or not can_access_unit(request, MANAGE, units[x]) for x in wanted):
        raise NotFoundError("Local não encontrado.", code="location_not_found")


# ------------------------------------------------------------------------------------------- cadastros


class StockItemListView(SuppliesView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(tags=TAG, responses=s.StockItemSerializer(many=True), operation_id="supply_items_list")
    def get(self, request: Request) -> Response:
        return Response(s.StockItemSerializer(StockItem.objects.all(), many=True).data)

    @extend_schema(
        tags=TAG, request=s.StockItemInputSerializer, responses={201: s.StockItemSerializer},
        operation_id="supply_items_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        item = services.save_item(**_valid(s.StockItemInputSerializer, request))
        return Response(s.StockItemSerializer(item).data, status=status.HTTP_201_CREATED)


class StockItemView(SuppliesView):
    @extend_schema(tags=TAG, request=s.StockItemInputSerializer, responses=s.StockItemSerializer)
    def put(self, request: Request, item_id: uuid.UUID) -> Response:
        item = services.save_item(**_valid(s.StockItemInputSerializer, request), item_id=item_id)
        return Response(s.StockItemSerializer(item).data)


def _location_rows(items: list[StockLocation]) -> list[dict[str, Any]]:
    names = unit_names({x.unit_id for x in items})
    return [
        {"id": x.id, "unit_id": x.unit_id, "unit_name": names.get(x.unit_id, ""), "name": x.name,
         "is_active": x.is_active}
        for x in items
    ]  # fmt: skip


class StockLocationListView(SuppliesView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(tags=TAG, responses=s.StockLocationSerializer(many=True), operation_id="supply_locations_list")
    def get(self, request: Request) -> Response:
        rows = _location_rows(list(scope_queryset(request, StockLocation.objects.all(), VIEW)))
        rows.sort(key=lambda x: (x["unit_name"], x["name"]))
        return Response(s.StockLocationSerializer(rows, many=True).data)

    @extend_schema(
        tags=TAG, request=s.StockLocationInputSerializer, responses={201: s.StockLocationSerializer},
        operation_id="supply_locations_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.StockLocationInputSerializer, request)
        if not can_access_unit(request, MANAGE, data["unit_id"]):
            raise PermissionDeniedError("Seu perfil não alcança esta unidade.", code="unit_out_of_scope")
        item = services.save_location(**data)
        return Response(s.StockLocationSerializer(_location_rows([item])[0]).data, status=status.HTTP_201_CREATED)


class StockLocationView(SuppliesView):
    @extend_schema(tags=TAG, request=s.StockLocationInputSerializer, responses=s.StockLocationSerializer)
    def put(self, request: Request, location_id: uuid.UUID) -> Response:
        data = _valid(s.StockLocationInputSerializer, request)
        _check_locations(request, location_id)
        item = services.save_location(**data, location_id=location_id)
        return Response(s.StockLocationSerializer(_location_rows([item])[0]).data)


# --------------------------------------------------------------------------------- saldos e movimentos


def _level_rows(request: Request, items: list[StockLevel]) -> list[dict[str, Any]]:
    unit_ids = {x.location.unit_id for x in items}
    names = unit_names(unit_ids)
    manageable = {u for u in unit_ids if can_access_unit(request, MANAGE, u)}
    return [
        {
            "id": x.id, "item": x.item, "location_id": x.location_id, "location_name": x.location.name,
            "unit_name": names.get(x.location.unit_id, ""), "quantity": x.quantity, "minimum": x.minimum,
            "is_low": 0 < x.minimum >= x.quantity,
            "can_manage": x.location.unit_id in manageable and x.item.is_active and x.location.is_active,
        }
        for x in items
    ]  # fmt: skip


class StockView(SuppliesView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("q", str, description="Nome do item"),
            OpenApiParameter("location", uuid.UUID),
            OpenApiParameter("category", str),
            OpenApiParameter("situation", str, enum=list(SITUATIONS)),
            *PAGING,
        ],
        responses=s.StockPageSerializer,
        summary="Saldo por item e local",
    )
    def get(self, request: Request) -> Response:
        live = StockLevel.objects.filter(item__is_active=True, location__is_active=True)
        scoped = scope_queryset(request, live, VIEW, unit_field="location__unit_id")
        qs = scoped
        if term := request.query_params.get("q", "").strip():
            qs = qs.filter(item__name__icontains=term)
        if location_id := _uuid_param(request, "location"):
            qs = qs.filter(location_id=location_id)
        if category := request.query_params.get("category", "").strip():
            qs = qs.filter(item__category=category)
        if situation := _choice_param(request, "situation", SITUATIONS):
            qs = qs.filter(SITUATIONS[situation])
        rows, page = _page(
            self, request, qs.select_related("item", "location").order_by("item__name", "location__name", "id")
        )
        pending = SupplyRequest.objects.filter(status=SupplyRequest.Status.PENDING)
        payload = page | {
            "results": _level_rows(request, rows),
            # Os totais não acompanham os filtros: são o que pede atenção hoje.
            "totals": scoped.aggregate(low=Count("id", filter=LOW), empty=Count("id", filter=Q(quantity=0)))
            | {"pending_requests": scope_queryset(request, pending, VIEW).count()},
            "categories": StockItem.objects.exclude(category="").order_by("category")
            .values_list("category", flat=True).distinct(),
        }  # fmt: skip
        return Response(s.StockPageSerializer(payload).data, headers=NO_STORE)


class StockMinimumView(SuppliesView):
    @extend_schema(
        tags=TAG, request=s.StockMinimumSerializer, responses={204: None}, summary="Define o estoque mínimo"
    )  # fmt: skip
    def put(self, request: Request) -> Response:
        data = _valid(s.StockMinimumSerializer, request)
        _check_locations(request, data["location_id"])
        services.set_minimum(**data)
        return Response(status=status.HTTP_204_NO_CONTENT)


def _movement_rows(items: list[StockMovement]) -> list[dict[str, Any]]:
    units = unit_names({x.location.unit_id for x in items})
    users = user_display(list({x.recorded_by for x in items}))
    fields = ("id", "created_at", "kind", "quantity", "balance", "unit_cost", "document_number")
    return [
        {f: getattr(x, f) for f in fields} | {
            "item_name": x.item.name, "measure": x.item.measure, "location_name": x.location.name,
            "other_location_name": x.other_location.name if x.other_location else "",
            "unit_name": units.get(x.location.unit_id, ""),
            "note": x.request.purpose if x.request else x.note,
            "recorded_by_name": users.get(x.recorded_by, ""),
        }
        for x in items
    ]  # fmt: skip


RELATED = ("item", "location", "other_location", "request")


class StockMovementListView(SuppliesView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("q", str, description="Item, nota ou observação"),
            OpenApiParameter("item", uuid.UUID),
            OpenApiParameter("location", uuid.UUID),
            OpenApiParameter("kind", str, enum=StockMovement.Kind.values),
            OpenApiParameter("date_from", date),
            OpenApiParameter("date_to", date),
            *PAGING,
        ],
        responses=s.StockMovementPageSerializer,
        operation_id="supply_movements_list",
        summary="Movimentos, do mais recente ao mais antigo",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, StockMovement.objects.all(), VIEW, unit_field="location__unit_id")
        if term := request.query_params.get("q", "").strip():
            # Subconsultas em vez de junções: a busca percorre o histórico inteiro.
            qs = qs.filter(
                Q(item_id__in=StockItem.objects.filter(name__icontains=term).values("id"))
                | Q(request_id__in=SupplyRequest.objects.filter(purpose__icontains=term).values("id"))
                | Q(document_number__icontains=term) | Q(note__icontains=term)
            )  # fmt: skip
        for name in ("item", "location"):
            if value := _uuid_param(request, name):
                qs = qs.filter(**{f"{name}_id": value})
        if kind := _choice_param(request, "kind", StockMovement.Kind.values):
            qs = qs.filter(kind=kind)
        if date_from := _date_param(request, "date_from"):
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to := _date_param(request, "date_to"):
            qs = qs.filter(created_at__date__lte=date_to)
        rows, page = _page(self, request, qs.select_related(*RELATED).order_by("-created_at", "-id"))
        payload = page | {"results": _movement_rows(rows)}
        return Response(s.StockMovementPageSerializer(payload).data, headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=s.StockMovementInputSerializer, responses={201: s.StockMovementSerializer},
        operation_id="supply_movements_create", summary="Registra entrada, saída, transferência ou contagem",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.StockMovementInputSerializer, request)
        if data["kind"] != StockMovement.Kind.TRANSFER:
            data["target_location_id"] = None
        _check_locations(request, data["location_id"], data["target_location_id"])
        movement = services.move(**data, actor_id=actor_id(request))
        fresh = StockMovement.objects.select_related(*RELATED).get(id=movement.id)
        return Response(
            s.StockMovementSerializer(_movement_rows([fresh])[0]).data, status=status.HTTP_201_CREATED,
            headers=NO_STORE,
        )  # fmt: skip


# ---------------------------------------------------------------------------------------- requisições


def _request_rows(request: Request, items: list[SupplyRequest]) -> list[dict[str, Any]]:
    unit_ids = {x.unit_id for x in items}
    units = unit_names(unit_ids)
    users = user_display(list({u for x in items for u in (x.requested_by, x.decided_by) if u}))
    manageable = {u for u in unit_ids if can_access_unit(request, MANAGE, u)}
    actor = actor_id(request)
    fields = ("id", "created_at", "unit_id", "purpose", "status", "decided_at", "reason")
    rows = []
    for x in items:
        is_pending = x.status == SupplyRequest.Status.PENDING
        rows.append(
            {f: getattr(x, f) for f in fields} | {
                "unit_name": units.get(x.unit_id, ""),
                "requested_by_name": users.get(x.requested_by, ""),
                "decided_by_name": users.get(x.decided_by, "") if x.decided_by else "",
                "items": [
                    {"id": i.id, "item_id": i.item_id, "item_name": i.item.name, "measure": i.item.measure,
                     "quantity": i.quantity, "delivered": i.delivered}
                    for i in x.items.all()
                ],
                "can_decide": is_pending and x.unit_id in manageable,
                "can_cancel": is_pending and x.requested_by == actor,
            }
        )  # fmt: skip
    return rows


def _request_page(view: APIView, request: Request, qs: QuerySet[SupplyRequest]) -> Response:
    if state := _choice_param(request, "status", SupplyRequest.Status.values):
        qs = qs.filter(status=state)
    rows, page = _page(view, request, qs.prefetch_related("items__item").order_by("-created_at", "-id"))
    payload = page | {"results": _request_rows(request, rows)}
    return Response(s.SupplyRequestPageSerializer(payload).data, headers=NO_STORE)


def _request_response(request: Request, item: SupplyRequest, code: int = status.HTTP_200_OK) -> Response:
    fresh = SupplyRequest.objects.prefetch_related("items__item").get(id=item.id)
    return Response(
        s.SupplyRequestSerializer(_request_rows(request, [fresh])[0]).data, status=code, headers=NO_STORE
    )  # fmt: skip


def _check_request(request: Request, request_id: uuid.UUID) -> None:
    unit_id = SupplyRequest.objects.filter(id=request_id).values_list("unit_id", flat=True).first()
    if unit_id is None or not can_access_unit(request, MANAGE, unit_id):
        raise NotFoundError("Requisição não encontrada.", code="request_not_found")


class SupplyRequestListView(SuppliesView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG, parameters=[STATUS, *PAGING], responses=s.SupplyRequestPageSerializer,
        operation_id="supply_requests_list", summary="Requisições das unidades do perfil",
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        return _request_page(self, request, scope_queryset(request, SupplyRequest.objects.all(), VIEW))


class SupplyDeliveryView(SuppliesView):
    @extend_schema(
        tags=TAG, request=s.SupplyDeliverySerializer, responses=s.SupplyRequestSerializer,
        summary="Entrega o material e baixa o estoque",
    )  # fmt: skip
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        data = _valid(s.SupplyDeliverySerializer, request)
        _check_request(request, request_id)
        _check_locations(request, data["location_id"])
        return _request_response(request, services.deliver(request_id, **data, actor_id=actor_id(request)))


class SupplyRejectionView(SuppliesView):
    @extend_schema(tags=TAG, request=s.SupplyRejectionSerializer, responses=s.SupplyRequestSerializer)
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        data = _valid(s.SupplyRejectionSerializer, request)
        _check_request(request, request_id)
        return _request_response(request, services.reject(request_id, **data, actor_id=actor_id(request)))


def _request_units(request: Request) -> list[tuple[uuid.UUID, str]]:
    """Unidades do perfil que têm almoxarifado."""
    allowed = request_access(request).units_for(REQUEST)
    stocked = set(StockLocation.objects.filter(is_active=True).values_list("unit_id", flat=True))
    return [(u, name) for u, name in active_units() if u in stocked and (allowed is None or u in allowed)]


class MySupplyRequestListView(SuppliesView):
    required_permission = REQUEST

    @extend_schema(
        tags=TAG, parameters=[STATUS, *PAGING], responses=s.SupplyRequestPageSerializer,
        operation_id="my_supply_requests_list", summary="Requisições de quem está na sessão",
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        return _request_page(self, request, SupplyRequest.objects.filter(requested_by=actor_id(request)))

    @extend_schema(
        tags=TAG, request=s.SupplyRequestInputSerializer, responses={201: s.SupplyRequestSerializer},
        operation_id="my_supply_requests_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.SupplyRequestInputSerializer, request)
        if not can_access_unit(request, REQUEST, data["unit_id"]):
            raise PermissionDeniedError("Seu perfil não alcança esta unidade.", code="unit_out_of_scope")
        item = services.create_request(**data, actor_id=actor_id(request))
        return _request_response(request, item, status.HTTP_201_CREATED)


class MySupplyRequestOptionsView(SuppliesView):
    required_permission = REQUEST

    @extend_schema(tags=TAG, responses=s.SupplyRequestOptionsSerializer, summary="Opções para pedir material")
    def get(self, request: Request) -> Response:
        payload = {
            "units": [{"id": u, "name": name} for u, name in _request_units(request)],
            "items": StockItem.objects.filter(is_active=True),
        }
        return Response(s.SupplyRequestOptionsSerializer(payload).data, headers=NO_STORE)


class MySupplyRequestCancelView(SuppliesView):
    required_permission = REQUEST

    @extend_schema(tags=TAG, request=None, responses=s.SupplyRequestSerializer, summary="Desiste do pedido")
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        return _request_response(request, services.cancel(request_id, actor_id=actor_id(request)))
