"""API de matrícula: ``/api/v1/enrollment/`` (HU-MAT-002).

Autorização: módulo ``enrollment`` contratado e permissões ``enrollment.enrollment.view`` /
``manage`` com escopo por unidade (ABAC). A vaga excedente exige ``enrollment.capacity.override``
na unidade da turma (RN-MAT-001).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from django.db.models import Count
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, ModuleEnabled, can_access_unit, request_access, scope_queryset
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import class_group_names, class_groups_for
from apps.enrollment import services
from apps.enrollment.api import serializers as s
from apps.enrollment.models import Enrollment, SectionEnrollment
from apps.institution.interfaces import period_info, period_names, unit_names
from apps.people.interfaces import (
    financial_guardian_options,
    person_names,
    search_students,
    student_info,
    student_infos,
)

TAG = ["enrollment"]
VIEW = "enrollment.enrollment.view"
MANAGE = "enrollment.enrollment.manage"
OVERRIDE = "enrollment.capacity.override"
LIST_LIMIT = 500


def _uuid_param(request: Request, name: str) -> uuid.UUID | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise DomainError("Parâmetro inválido.", code="validation_error", errors={name: ["UUID inválido."]}) from None


def _require_unit(request: Request, permission: str, unit_id: uuid.UUID | None) -> None:
    if not can_access_unit(request, permission, unit_id):
        raise PermissionDeniedError("Você não tem permissão nesta unidade.", code="unit_out_of_scope")


def _valid(serializer_class: type, request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


def _rows(enrollments: Iterable[Enrollment]) -> list[dict[str, Any]]:
    items = list(enrollments)
    students = student_infos({e.student_id for e in items})
    units = unit_names({e.unit_id for e in items})
    periods = period_names({e.academic_period_id for e in items})
    groups = class_group_names({e.class_group_id for e in items if e.class_group_id})
    guardians = person_names({e.financial_guardian_id for e in items})
    sections = dict(
        SectionEnrollment.objects.filter(enrollment__in=items, status=SectionEnrollment.Status.ACTIVE)
        .values("enrollment_id")
        .annotate(total=Count("id"))
        .values_list("enrollment_id", "total")
    )
    rows = []
    for e in items:
        student = students.get(e.student_id)
        rows.append(
            {
                "id": e.id,
                "student_id": e.student_id,
                "student_name": student.name if student else "",
                "registration_number": student.registration_number if student else "",
                "unit_id": e.unit_id,
                "unit_name": units.get(e.unit_id, ""),
                "academic_period_id": e.academic_period_id,
                "period_name": periods.get(e.academic_period_id, ""),
                "class_group_id": e.class_group_id,
                "class_group_name": groups.get(e.class_group_id, "") if e.class_group_id else "",
                "financial_guardian_id": e.financial_guardian_id,
                "financial_guardian_name": guardians.get(e.financial_guardian_id, ""),
                "kind": e.kind,
                "status": e.status,
                "over_capacity": e.over_capacity,
                "over_capacity_reason": e.over_capacity_reason,
                "notes": e.notes,
                "sections_total": sections.get(e.id, 0),
                "created_at": e.created_at,
                "confirmed_at": e.confirmed_at,
                "cancelled_at": e.cancelled_at,
                "cancel_reason": e.cancel_reason,
            }
        )
    return [dict(s.EnrollmentSerializer(r).data) for r in rows]


def _scoped(request: Request, enrollment_id: uuid.UUID, permission: str) -> Enrollment:
    enrollment: Enrollment | None = (
        scope_queryset(request, Enrollment.objects.all(), permission).filter(id=enrollment_id).first()
    )
    if enrollment is None:
        raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
    return enrollment


class EnrollmentView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
    required_module = "enrollment"


LIST_PARAMS = [
    OpenApiParameter("unit_id", uuid.UUID, required=False),
    OpenApiParameter("academic_period_id", uuid.UUID, required=False),
    OpenApiParameter("class_group_id", uuid.UUID, required=False),
    OpenApiParameter("status", str, required=False, enum=Enrollment.Status.values),
    OpenApiParameter("q", str, required=False, description="Nome ou RA do aluno"),
]


class EnrollmentListView(EnrollmentView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=LIST_PARAMS,
        responses={200: s.EnrollmentSerializer(many=True)},
        operation_id="enrollment_enrollments_list",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, Enrollment.objects.all(), VIEW)
        for name in ("unit_id", "academic_period_id", "class_group_id"):
            value = _uuid_param(request, name)
            if value:
                qs = qs.filter(**{name: value})
        if state := request.query_params.get("status"):
            qs = qs.filter(status=state)
        if term := request.query_params.get("q", "").strip():
            ids = [st.id for st in search_students(term, None, limit=LIST_LIMIT)]
            qs = qs.filter(student_id__in=ids)
        return Response(_rows(qs.order_by("-created_at")[:LIST_LIMIT]))

    @extend_schema(
        tags=TAG,
        request=s.EnrollmentWriteSerializer,
        responses={201: s.EnrollmentSerializer},
        operation_id="enrollment_enrollments_create",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.EnrollmentWriteSerializer, request)
        group = services.target_class_group(data["class_group_id"])
        _require_unit(request, MANAGE, group.unit_id)
        enrollment = services.create_enrollment(
            services.EnrollmentInput(**data),
            can_override_capacity=can_access_unit(request, OVERRIDE, group.unit_id),
        )
        return Response(_rows([enrollment])[0], status=status.HTTP_201_CREATED)


class EnrollmentDetailView(EnrollmentView):
    required_permission = VIEW

    @extend_schema(tags=TAG, responses={200: s.EnrollmentSerializer}, operation_id="enrollment_enrollments_retrieve")
    def get(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        return Response(_rows([_scoped(request, enrollment_id, VIEW)])[0])


class EnrollmentConfirmView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=None, responses={200: s.EnrollmentSerializer}, operation_id="enrollment_enrollments_confirm"
    )
    def post(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        _scoped(request, enrollment_id, MANAGE)
        enrollment = services.confirm_enrollment(enrollment_id, actor_id(request))
        return Response(_rows([enrollment])[0])


class EnrollmentCancelView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.CancelSerializer,
        responses={200: s.EnrollmentSerializer},
        operation_id="enrollment_enrollments_cancel",
    )
    def post(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        _scoped(request, enrollment_id, MANAGE)
        data = _valid(s.CancelSerializer, request)
        return Response(_rows([services.cancel_enrollment(enrollment_id, data["reason"])])[0])


class ClassGroupOccupancyView(EnrollmentView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", uuid.UUID, required=True),
            OpenApiParameter("academic_period_id", uuid.UUID, required=True),
        ],
        responses={200: s.ClassGroupOccupancySerializer(many=True)},
        operation_id="enrollment_class_groups_list",
    )
    def get(self, request: Request) -> Response:
        unit_id = _uuid_param(request, "unit_id")
        period_id = _uuid_param(request, "academic_period_id")
        if unit_id is None or period_id is None:
            raise DomainError(
                "Informe a unidade e o período.",
                code="validation_error",
                errors={"unit_id": ["Obrigatório."], "academic_period_id": ["Obrigatório."]},
            )
        _require_unit(request, VIEW, unit_id)
        groups = class_groups_for(unit_id, period_id)
        taken = services.seats_taken([g.id for g in groups])
        rows = [
            {
                "id": g.id,
                "name": g.name,
                "level_name": g.level_name,
                "program_name": g.program_name,
                "education_level": g.education_level,
                "status": g.status,
                "capacity": g.capacity,
                "taken": taken.get(g.id, 0),
                "available": max(g.capacity - taken.get(g.id, 0), 0),
            }
            for g in groups
        ]
        return Response(s.ClassGroupOccupancySerializer(rows, many=True).data)


class StudentOptionsView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("q", str, required=False, description="Nome ou RA")],
        responses={200: s.StudentOptionSerializer(many=True)},
        operation_id="enrollment_students_list",
    )
    def get(self, request: Request) -> Response:
        units = request_access(request).units_for(MANAGE)
        found = search_students(request.query_params.get("q", ""), None if units is None else list(units))
        return Response(s.StudentOptionSerializer(found, many=True).data)


class GuardianOptionsView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("academic_period_id", uuid.UUID, required=False)],
        responses={200: s.GuardianOptionSerializer(many=True)},
        operation_id="enrollment_student_guardians",
    )
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        student = student_info(student_id)
        if student is None or not can_access_unit(request, MANAGE, student.unit_id):
            raise NotFoundError("Aluno não encontrado.", code="student_not_found")
        on = timezone.localdate()
        period_id = _uuid_param(request, "academic_period_id")
        period = period_info(period_id) if period_id else None
        if period is not None:
            on = max(on, period.start_date)
        return Response(s.GuardianOptionSerializer(financial_guardian_options(student_id, on), many=True).data)
