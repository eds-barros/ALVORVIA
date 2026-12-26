"""API das movimentações da matrícula (HU-MAT-005, T-125). Usa ``enrollment.enrollment.view``/``manage``."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access.interfaces import can_access_unit, scope_queryset
from apps.core.api.pagination import PAGE_PARAMS, paged, paginated_schema
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError
from apps.curriculum.interfaces import class_group_info, class_group_names
from apps.enrollment import movements
from apps.enrollment.api import serializers as s
from apps.enrollment.api.views import (
    MANAGE,
    OVERRIDE,
    TAG,
    VIEW,
    EnrollmentView,
    _require_unit,
    _scoped,
    _uuid_param,
    _valid,
)
from apps.enrollment.models import Enrollment, EnrollmentMovement
from apps.institution.interfaces import unit_names
from apps.people.interfaces import student_infos


def _rows(items: Iterable[EnrollmentMovement]) -> list[dict[str, Any]]:
    rows = list(items)
    students = student_infos({m.enrollment.student_id for m in rows})
    units = unit_names({u for m in rows for u in (m.unit_id, m.to_unit_id) if u})
    groups = class_group_names({g for m in rows for g in (m.class_group_id, m.to_class_group_id) if g})
    out = []
    for m in rows:
        student = students.get(m.enrollment.student_id)
        out.append(
            {
                "id": m.id,
                "enrollment_id": m.enrollment_id,
                "student_name": student.name if student else "",
                "registration_number": student.registration_number if student else "",
                "kind": m.kind,
                "status": m.status,
                "effective_date": m.effective_date,
                "reason": m.reason,
                "unit_name": units.get(m.unit_id, ""),
                "class_group_name": groups.get(m.class_group_id, "") if m.class_group_id else "",
                "to_unit_name": units.get(m.to_unit_id, "") if m.to_unit_id else "",
                "to_class_group_name": groups.get(m.to_class_group_id, "") if m.to_class_group_id else "",
                "destination_school": m.destination_school,
                "created_at": m.created_at,
                "has_statement": m.kind == movements.K.EXTERNAL_TRANSFER and m.status == movements.S.APPLIED,
            }
        )
    return out


def _payload(enrollment: Enrollment) -> dict[str, Any]:
    items = list(enrollment.movements.select_related("enrollment").order_by("-created_at"))
    is_blocked = any(m.status == movements.S.SCHEDULED for m in items)
    allowed = [k for k, states in movements.ALLOWED_FROM.items() if enrollment.status in states]
    body = {
        "movements": _rows(items),
        "allowed_kinds": [] if is_blocked else allowed,
        "other_enrollments": movements.other_enrollments(enrollment),
    }
    return dict(s.EnrollmentMovementsSerializer(body).data)


def _scoped_movement(request: Request, movement_id: uuid.UUID) -> EnrollmentMovement:
    """O escopo é o da matrícula: depois de mudar de unidade, quem cuida dela é o destino."""
    qs = EnrollmentMovement.objects.select_related("enrollment")
    movement: EnrollmentMovement | None = (
        scope_queryset(request, qs, MANAGE, unit_field="enrollment__unit_id").filter(id=movement_id).first()
    )
    if movement is None:
        raise NotFoundError("Movimentação não encontrada.", code="movement_not_found")
    return movement


class EnrollmentMovementsView(EnrollmentView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG, responses={200: s.EnrollmentMovementsSerializer}, operation_id="enrollment_movements_retrieve"
    )
    def get(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        return Response(_payload(_scoped(request, enrollment_id, VIEW)))

    @extend_schema(
        tags=TAG, request=s.MovementWriteSerializer, responses={201: s.MovementSerializer},
        operation_id="enrollment_movements_create",
    )  # fmt: skip
    def post(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        _scoped(request, enrollment_id, MANAGE)
        data = movements.MovementInput(**_valid(s.MovementWriteSerializer, request))
        if data.kind == movements.K.INTERNAL_TRANSFER and data.class_group_id:
            group = class_group_info(data.class_group_id)
            if group is not None:
                _require_unit(request, MANAGE, group.unit_id)
        movement = movements.register(
            enrollment_id,
            data,
            actor=actor_id(request),
            can_override=lambda unit_id: can_access_unit(request, OVERRIDE, unit_id),
        )
        return Response(s.MovementSerializer(_rows([movement])[0]).data, status=status.HTTP_201_CREATED)


class TransferOptionsView(EnrollmentView):
    """Turmas da mesma série para onde o ator pode transferir o aluno."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG, responses={200: s.TransferOptionSerializer(many=True)}, operation_id="enrollment_transfer_options"
    )
    def get(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        enrollment = _scoped(request, enrollment_id, MANAGE)
        options = movements.transfer_options(enrollment, lambda unit_id: can_access_unit(request, MANAGE, unit_id))
        rows = [
            {
                "id": o.group.id,
                "name": o.group.name,
                "shift_label": o.group.shift_label,
                "unit_name": o.unit_name,
                "period_name": o.period_name,
                "capacity": o.group.capacity,
                "taken": o.taken,
                "available": max(o.group.capacity - o.taken, 0),
            }
            for o in options
        ]
        return Response(s.TransferOptionSerializer(rows, many=True).data)


class MovementListView(EnrollmentView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", uuid.UUID, required=False),
            OpenApiParameter("kind", str, required=False, enum=EnrollmentMovement.Kind.values),
            OpenApiParameter("status", str, required=False, enum=EnrollmentMovement.Status.values),
            *PAGE_PARAMS,
        ],
        responses={200: paginated_schema("MovementPage", s.MovementSerializer)},
        operation_id="movements_list",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, EnrollmentMovement.objects.select_related("enrollment"), VIEW)
        if unit_id := _uuid_param(request, "unit_id"):
            qs = qs.filter(unit_id=unit_id)
        for name, values in (("kind", EnrollmentMovement.Kind.values), ("status", EnrollmentMovement.Status.values)):
            if value := request.query_params.get(name):
                if value not in values:
                    raise DomainError("Filtro inválido.", code="validation_error", errors={name: ["Valor inválido."]})
                qs = qs.filter(**{name: value})
        qs = qs.order_by("-effective_date", "-created_at")
        return paged(self, request, qs, lambda page: s.MovementSerializer(_rows(page), many=True).data)


class MovementWithdrawView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(tags=TAG, request=None, responses={200: s.MovementSerializer}, operation_id="movements_withdraw")
    def post(self, request: Request, movement_id: uuid.UUID) -> Response:
        _scoped_movement(request, movement_id)
        return Response(s.MovementSerializer(_rows([movements.withdraw(movement_id)])[0]).data)


class MovementStatementView(EnrollmentView):
    """Link temporário da declaração de transferência; a consulta é auditada."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=None, responses={200: s.ContractDownloadSerializer}, operation_id="movements_statement"
    )
    def post(self, request: Request, movement_id: uuid.UUID) -> Response:
        _scoped_movement(request, movement_id)
        return Response(s.ContractDownloadSerializer(movements.transfer_statement(movement_id)).data)
