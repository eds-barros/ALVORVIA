"""API do núcleo do tenant: ``/api/v1/institution/`` (RF-NUC-001 a 006).

Autorização: RBAC por ``permission_map`` e escopo por unidade (ABAC). Objetos fora das unidades
do ator respondem 404, para não revelar a existência.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict
from datetime import date
from typing import Any

from django.db.models import QuerySet
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, can_access_unit, request_access, scope_queryset
from apps.core.api.request import actor_id, tenant_of
from apps.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.documents.interfaces import UploadedFile
from apps.institution import branding, services
from apps.institution.api import serializers as s
from apps.institution.models import AcademicPeriod, CalendarEvent, GradingPeriod, Unit
from apps.institution.parameters import BRAND_COLOR
from apps.institution.selectors import resolve_parameter, resolve_parameters, school_days_summary

TAG = ["institution"]
UNIT_VIEW = "institution.unit.view"
UNIT_MANAGE = "institution.unit.manage"
PARAM_VIEW = "institution.parameter.view"
PARAM_MANAGE = "institution.parameter.manage"
CAL_VIEW = "institution.calendar.view"
CAL_MANAGE = "institution.calendar.manage"
PERIOD_REOPEN = "institution.period.reopen"
MAX_EVENTS = 1000


class InstitutionView(APIView):
    permission_classes = [IsAuthenticated, HasPermission]


def _require_unit(request: Request, permission: str, unit_id: uuid.UUID | None) -> None:
    """Exige a permissão na unidade (``None`` = em todas as unidades)."""
    if not can_access_unit(request, permission, unit_id):
        raise PermissionDeniedError("Você não tem permissão nesta unidade.", code="unit_out_of_scope")


def _in_scope(request: Request, qs: QuerySet[Any], obj_id: uuid.UUID, permission: str, unit_field: str) -> Any:
    obj = scope_queryset(request, qs, permission, unit_field=unit_field).filter(id=obj_id).first()
    if obj is None:
        raise NotFoundError("Registro não encontrado.")
    return obj


def _uuid_param(request: Request, name: str) -> uuid.UUID | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise DomainError("Parâmetro inválido.", code="validation_error", errors={name: ["UUID inválido."]}) from None


def _date_param(request: Request, name: str) -> date | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise DomainError("Parâmetro inválido.", code="validation_error", errors={name: ["Data inválida."]}) from None


# ------------------------------------------------------------------ unidades


class UnitListView(InstitutionView):
    permission_map = {"GET": UNIT_VIEW, "POST": UNIT_MANAGE}

    @extend_schema(tags=TAG, responses={200: s.UnitSerializer(many=True)}, operation_id="institution_units_list")
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, Unit.objects.all(), UNIT_VIEW, unit_field="id")
        return Response(s.UnitSerializer(qs, many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.UnitWriteSerializer,
        responses={201: s.UnitSerializer},
        operation_id="institution_units_create",
    )
    def post(self, request: Request) -> Response:
        _require_unit(request, UNIT_MANAGE, None)
        data = s.UnitWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        unit = services.create_unit(services.UnitInput(**data.validated_data), actor_id=actor_id(request))
        return Response(s.UnitSerializer(unit).data, status=status.HTTP_201_CREATED)


class UnitOptionsView(InstitutionView):
    """Unidades para seletores (calendário e períodos), no escopo de consulta do calendário."""

    required_permission = CAL_VIEW

    @extend_schema(
        tags=TAG, responses={200: s.UnitOptionSerializer(many=True)}, operation_id="institution_units_options"
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, Unit.objects.filter(is_active=True), CAL_VIEW, unit_field="id")
        return Response(s.UnitOptionSerializer(qs, many=True).data)


class UnitDetailView(InstitutionView):
    permission_map = {"GET": UNIT_VIEW, "PUT": UNIT_MANAGE}

    @extend_schema(tags=TAG, responses={200: s.UnitSerializer}, operation_id="institution_units_retrieve")
    def get(self, request: Request, unit_id: uuid.UUID) -> Response:
        return Response(s.UnitSerializer(_in_scope(request, Unit.objects.all(), unit_id, UNIT_VIEW, "id")).data)

    @extend_schema(
        tags=TAG,
        request=s.UnitWriteSerializer,
        responses={200: s.UnitSerializer},
        operation_id="institution_units_update",
    )
    def put(self, request: Request, unit_id: uuid.UUID) -> Response:
        _in_scope(request, Unit.objects.all(), unit_id, UNIT_MANAGE, "id")
        data = s.UnitWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        unit = services.update_unit(unit_id, services.UnitInput(**data.validated_data), actor_id=actor_id(request))
        return Response(s.UnitSerializer(unit).data)


# ------------------------------------------------------------------ períodos letivos e etapas


def _periods() -> QuerySet[AcademicPeriod]:
    return AcademicPeriod.objects.select_related("unit")


def _period_input(data: dict[str, Any]) -> services.PeriodInput:
    return services.PeriodInput(**{**data, "school_weekdays": tuple(data["school_weekdays"])})


class PeriodListView(InstitutionView):
    permission_map = {"GET": CAL_VIEW, "POST": CAL_MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", OpenApiTypes.UUID),
            OpenApiParameter("education_level", OpenApiTypes.STR),
            OpenApiParameter("status", OpenApiTypes.STR),
            OpenApiParameter("year", OpenApiTypes.INT),
        ],
        responses={200: s.PeriodSerializer(many=True)},
        operation_id="institution_periods_list",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, _periods(), CAL_VIEW)
        unit_id = _uuid_param(request, "unit_id")
        if unit_id:
            qs = qs.filter(unit_id=unit_id)
        for name in ("education_level", "status"):
            value = request.query_params.get(name)
            if value:
                qs = qs.filter(**{name: value[:20]})
        year = request.query_params.get("year", "")
        if year.isdigit():
            qs = qs.filter(year=int(year))
        return Response(s.PeriodSerializer(qs, many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.PeriodWriteSerializer,
        responses={201: s.PeriodDetailSerializer},
        operation_id="institution_periods_create",
    )
    def post(self, request: Request) -> Response:
        data = s.PeriodWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        _require_unit(request, CAL_MANAGE, data.validated_data["unit_id"])
        period = services.create_period(_period_input(data.validated_data), actor_id=actor_id(request))
        return Response(s.PeriodDetailSerializer(_periods().get(id=period.id)).data, status=status.HTTP_201_CREATED)


class PeriodDetailView(InstitutionView):
    permission_map = {"GET": CAL_VIEW, "PUT": CAL_MANAGE}

    @extend_schema(tags=TAG, responses={200: s.PeriodDetailSerializer}, operation_id="institution_periods_retrieve")
    def get(self, request: Request, period_id: uuid.UUID) -> Response:
        period = _in_scope(request, _periods().prefetch_related("grading_periods"), period_id, CAL_VIEW, "unit_id")
        return Response(s.PeriodDetailSerializer(period).data)

    @extend_schema(
        tags=TAG,
        request=s.PeriodWriteSerializer,
        responses={200: s.PeriodDetailSerializer},
        operation_id="institution_periods_update",
    )
    def put(self, request: Request, period_id: uuid.UUID) -> Response:
        _in_scope(request, _periods(), period_id, CAL_MANAGE, "unit_id")
        data = s.PeriodWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.update_period(period_id, _period_input(data.validated_data), actor_id=actor_id(request))
        return Response(s.PeriodDetailSerializer(_periods().get(id=period_id)).data)


class PeriodStatusView(InstitutionView):
    required_permission = CAL_MANAGE

    @extend_schema(
        tags=TAG,
        request=s.PeriodStatusSerializer,
        responses={200: s.PeriodDetailSerializer},
        operation_id="institution_periods_change_status",
    )
    def post(self, request: Request, period_id: uuid.UUID) -> Response:
        period = _in_scope(request, _periods(), period_id, CAL_MANAGE, "unit_id")
        data = s.PeriodStatusSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.change_period_status(
            period_id,
            data.validated_data["status"],
            reason=data.validated_data["reason"],
            can_reopen=can_access_unit(request, PERIOD_REOPEN, period.unit_id),
            actor_id=actor_id(request),
        )
        return Response(s.PeriodDetailSerializer(_periods().get(id=period_id)).data)


class PeriodSchoolDaysView(InstitutionView):
    required_permission = CAL_VIEW

    @extend_schema(tags=TAG, responses={200: s.SchoolDaysSerializer}, operation_id="institution_periods_school_days")
    def get(self, request: Request, period_id: uuid.UUID) -> Response:
        period = _in_scope(request, _periods(), period_id, CAL_VIEW, "unit_id")
        return Response(s.SchoolDaysSerializer(asdict(school_days_summary(period))).data)


def _grading_input(data: dict[str, Any]) -> services.GradingPeriodInput:
    return services.GradingPeriodInput(**data)


class GradingPeriodListView(InstitutionView):
    required_permission = CAL_MANAGE

    @extend_schema(
        tags=TAG,
        request=s.GradingPeriodWriteSerializer,
        responses={201: s.GradingPeriodSerializer},
        operation_id="institution_grading_periods_create",
    )
    def post(self, request: Request, period_id: uuid.UUID) -> Response:
        _in_scope(request, _periods(), period_id, CAL_MANAGE, "unit_id")
        data = s.GradingPeriodWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        grading = services.create_grading_period(
            period_id, _grading_input(data.validated_data), actor_id=actor_id(request)
        )
        return Response(s.GradingPeriodSerializer(grading).data, status=status.HTTP_201_CREATED)


class GradingPeriodDetailView(InstitutionView):
    required_permission = CAL_MANAGE

    def _check(self, request: Request, grading_id: uuid.UUID) -> None:
        _in_scope(request, GradingPeriod.objects.all(), grading_id, CAL_MANAGE, "academic_period__unit_id")

    @extend_schema(
        tags=TAG,
        request=s.GradingPeriodWriteSerializer,
        responses={200: s.GradingPeriodSerializer},
        operation_id="institution_grading_periods_update",
    )
    def put(self, request: Request, grading_id: uuid.UUID) -> Response:
        self._check(request, grading_id)
        data = s.GradingPeriodWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        grading = services.update_grading_period(
            grading_id, _grading_input(data.validated_data), actor_id=actor_id(request)
        )
        return Response(s.GradingPeriodSerializer(grading).data)

    @extend_schema(tags=TAG, responses={204: None}, operation_id="institution_grading_periods_destroy")
    def delete(self, request: Request, grading_id: uuid.UUID) -> Response:
        self._check(request, grading_id)
        services.delete_grading_period(grading_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ calendário


class EventListView(InstitutionView):
    permission_map = {"GET": CAL_VIEW, "POST": CAL_MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", OpenApiTypes.UUID),
            OpenApiParameter("academic_period_id", OpenApiTypes.UUID),
            OpenApiParameter("kind", OpenApiTypes.STR),
            OpenApiParameter("date_from", OpenApiTypes.DATE),
            OpenApiParameter("date_to", OpenApiTypes.DATE),
        ],
        responses={200: s.EventSerializer(many=True)},
        operation_id="institution_events_list",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, CalendarEvent.objects.all(), CAL_VIEW)
        if not request_access(request).has(CAL_MANAGE):
            qs = qs.filter(is_public=True)
        for name in ("unit_id", "academic_period_id"):
            value = _uuid_param(request, name)
            if value:
                qs = qs.filter(**{name: value})
        kind = request.query_params.get("kind")
        if kind:
            qs = qs.filter(kind=kind[:20])
        date_from, date_to = _date_param(request, "date_from"), _date_param(request, "date_to")
        if date_from:
            qs = qs.filter(end_date__gte=date_from)
        if date_to:
            qs = qs.filter(start_date__lte=date_to)
        return Response(s.EventSerializer(qs[:MAX_EVENTS], many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.EventWriteSerializer,
        responses={201: s.EventSerializer},
        operation_id="institution_events_create",
    )
    def post(self, request: Request) -> Response:
        data = s.EventWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        _require_unit(request, CAL_MANAGE, data.validated_data["unit_id"])
        event = services.create_event(services.EventInput(**data.validated_data), actor_id=actor_id(request))
        return Response(s.EventSerializer(event).data, status=status.HTTP_201_CREATED)


class EventDetailView(InstitutionView):
    required_permission = CAL_MANAGE

    @extend_schema(
        tags=TAG,
        request=s.EventWriteSerializer,
        responses={200: s.EventSerializer},
        operation_id="institution_events_update",
    )
    def put(self, request: Request, event_id: uuid.UUID) -> Response:
        _in_scope(request, CalendarEvent.objects.all(), event_id, CAL_MANAGE, "unit_id")
        data = s.EventWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        _require_unit(request, CAL_MANAGE, data.validated_data["unit_id"])
        event = services.update_event(event_id, services.EventInput(**data.validated_data), actor_id=actor_id(request))
        return Response(s.EventSerializer(event).data)

    @extend_schema(tags=TAG, responses={204: None}, operation_id="institution_events_destroy")
    def delete(self, request: Request, event_id: uuid.UUID) -> Response:
        _in_scope(request, CalendarEvent.objects.all(), event_id, CAL_MANAGE, "unit_id")
        services.delete_event(event_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ parâmetros


class BrandingView(APIView):
    """Nome, cor e logotipo da escola. Pública: a tela de entrada usa a marca antes do login (HU-PLT-004)."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["institution"],
        responses={200: s.BrandingSerializer},
        auth=[],
        operation_id="institution_branding_retrieve",
    )
    def get(self, request: Request) -> Response:
        tenant = tenant_of(request)
        logo = branding.current_logo(tenant.id)
        return Response(
            {
                "primary_color": resolve_parameter(BRAND_COLOR),
                "display_name": tenant.display_name,
                "logo_version": logo.id if logo else None,
            }
        )


class LogoView(InstitutionView):
    """Logotipo da escola. Ler é público, porque a tela de entrada o mostra; trocar exige a escola inteira."""

    permission_map = {"PUT": PARAM_MANAGE, "DELETE": PARAM_MANAGE}

    def get_authenticators(self) -> list[Any]:
        return [] if self.request is not None and self.request.method == "GET" else super().get_authenticators()

    def get_permissions(self) -> Any:
        return [AllowAny()] if self.request.method == "GET" else super().get_permissions()

    @extend_schema(
        tags=["institution"], responses={(200, "image/*"): bytes}, auth=[], operation_id="institution_logo_retrieve"
    )
    def get(self, request: Request) -> HttpResponse:
        data, content_type = branding.logo_file(tenant_of(request).id)
        # O endereço leva a versão (?v=): cada envio tem o seu, e o arquivo pode ficar em cache.
        return HttpResponse(
            data,
            content_type=content_type,
            headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"},
        )

    @extend_schema(
        tags=TAG,
        request={"multipart/form-data": s.LogoUploadSerializer},
        responses={200: s.LogoSavedSerializer},
        operation_id="institution_logo_update",
    )
    def put(self, request: Request) -> Response:
        _require_unit(request, PARAM_MANAGE, None)
        body = s.LogoUploadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        file = body.validated_data["file"]
        upload = UploadedFile(filename=str(file.name), data=file.read(branding.MAX_LOGO_BYTES + 1))
        return Response({"visible": branding.save_logo(tenant_of(request).id, upload)})

    @extend_schema(tags=TAG, responses={204: None}, operation_id="institution_logo_delete")
    def delete(self, request: Request) -> Response:
        _require_unit(request, PARAM_MANAGE, None)
        branding.delete_logo(tenant_of(request).id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ParameterListView(InstitutionView):
    required_permission = PARAM_VIEW

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("unit_id", OpenApiTypes.UUID)],
        responses={200: s.ParameterSerializer(many=True)},
        operation_id="institution_parameters_list",
    )
    def get(self, request: Request) -> Response:
        unit_id = _uuid_param(request, "unit_id")
        if unit_id is not None:
            _in_scope(request, Unit.objects.all(), unit_id, PARAM_VIEW, "id")
        body = [s.parameter_body(r) for r in resolve_parameters(unit_id)]
        return Response(s.ParameterSerializer(body, many=True).data)


class ParameterDetailView(InstitutionView):
    required_permission = PARAM_MANAGE

    @extend_schema(
        tags=TAG,
        request=s.ParameterWriteSerializer,
        responses={200: s.ParameterSerializer},
        operation_id="institution_parameters_set",
    )
    def put(self, request: Request, code: str) -> Response:
        data = s.ParameterWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        unit_id = data.validated_data["unit_id"]
        _require_unit(request, PARAM_MANAGE, unit_id)
        services.set_parameter(code, data.validated_data["value"], unit_id=unit_id, actor_id=actor_id(request))
        return Response(s.ParameterSerializer(self._body(code, unit_id)).data)

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("unit_id", OpenApiTypes.UUID)],
        responses={200: s.ParameterSerializer},
        operation_id="institution_parameters_clear",
    )
    def delete(self, request: Request, code: str) -> Response:
        unit_id = _uuid_param(request, "unit_id")
        _require_unit(request, PARAM_MANAGE, unit_id)
        services.clear_parameter(code, unit_id=unit_id, actor_id=actor_id(request))
        return Response(s.ParameterSerializer(self._body(code, unit_id)).data)

    @staticmethod
    def _body(code: str, unit_id: uuid.UUID | None) -> dict[str, Any]:
        resolved = next(r for r in resolve_parameters(unit_id) if r.definition.code == code)
        return s.parameter_body(resolved)
