"""API das ocorrências: ``/api/v1/pedagogical/`` (RF-EAD-002, RF-POR-009 em parte, ADR-0054).

Quem analisa (``manage``) alcança as unidades do perfil. Quem só registra (o professor) escolhe entre os
alunos que ensina hoje e vê apenas os próprios registros. No portal vale o vínculo: o responsável legal
do menor ou o aluno maior de idade; fora disso, 404.
"""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Q, QuerySet
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, ModuleEnabled, can_access_unit, request_access, scope_queryset
from apps.core.api.pagination import PAGE_PARAMS, paged, paginated_schema
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError
from apps.curriculum.interfaces import class_group_names, teacher_section_ids
from apps.enrollment.interfaces import active_members, student_enrollments, students_enrolled_in
from apps.identity.interfaces import user_display
from apps.institution.interfaces import unit_names
from apps.pedagogical import services
from apps.pedagogical.api import serializers as s
from apps.pedagogical.models import Occurrence, OccurrenceAcknowledgement, OccurrenceType
from apps.people.interfaces import (
    StudentInfo,
    matching_students,
    student_info,
    student_infos,
    teacher_for_user,
    titulars_for_user,
)

TAG = ["pedagogical"]
REGISTER = "pedagogical.occurrence.register"
MANAGE = "pedagogical.occurrence.manage"
NO_STORE = {"Cache-Control": "no-store"}
AWAITING, LATE = "awaiting", "late"
FILTERS = (*Occurrence.Status.values, AWAITING, LATE)
SEARCH_LIMIT = 20
Status = Occurrence.Status


class PedagogicalView(APIView):
    """O módulo contratado é o acadêmico: ocorrências não são vendidas à parte."""

    permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
    required_module = "academic"
    required_permission = MANAGE


class PortalView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "academic"


def _valid(serializer_class: type, request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


def _taught(request: Request) -> dict[uuid.UUID, uuid.UUID]:
    """Matrículas das turmas em que a pessoa leciona hoje, com o aluno de cada uma."""
    teacher_id = teacher_for_user(actor_id(request))
    if teacher_id is None:
        return {}
    members = active_members(teacher_section_ids(teacher_id, timezone.localdate())).filter(end_date__isnull=True)
    return dict(members.values_list("enrollment_id", "enrollment__student_id"))


def _visible(request: Request) -> QuerySet[Occurrence]:
    mine = Occurrence.objects.filter(recorded_by=actor_id(request))
    if not request_access(request).has(MANAGE):
        return mine
    return mine | scope_queryset(request, Occurrence.objects.all(), MANAGE)


def _find(request: Request, occurrence_id: uuid.UUID) -> Occurrence:
    item = _visible(request).filter(id=occurrence_id).first()
    if item is None:
        raise NotFoundError("Ocorrência não encontrada.", code="occurrence_not_found")
    return item


def _managed(request: Request, occurrence_id: uuid.UUID) -> None:
    item = _find(request, occurrence_id)
    if not can_access_unit(request, MANAGE, item.unit_id):
        raise NotFoundError("Ocorrência não encontrada.", code="occurrence_not_found")


ROW = ("id", "student_id", "type_id", "occurred_on", "status", "measure", "requires_acknowledgement", "published_at")
DETAIL = ("occurred_at_time", "description", "suspension_start", "suspension_end", "family_message",
          "closed_reason", "created_at")  # fmt: skip


def _rows(items: list[Occurrence]) -> list[dict[str, Any]]:
    students = student_infos({x.student_id for x in items})
    units = unit_names({x.unit_id for x in items})
    groups = class_group_names({x.class_group_id for x in items if x.class_group_id})
    users = user_display(list({x.recorded_by for x in items}))
    acked = set(
        OccurrenceAcknowledgement.objects.filter(occurrence_id__in=[x.id for x in items])
        .values_list("occurrence_id", flat=True)
    )  # fmt: skip
    limit = services.late_since()
    rows = []
    for x in items:
        student = students.get(x.student_id)
        pending = x.status == Status.PUBLISHED and x.requires_acknowledgement and x.id not in acked
        rows.append(
            {f: getattr(x, f) for f in ROW}
            | {
                "student_name": student.name if student else "",
                "registration_number": student.registration_number if student else "",
                "unit_name": units.get(x.unit_id, ""),
                "class_group_name": groups.get(x.class_group_id, "") if x.class_group_id else "",
                "type_name": x.type.name,
                "severity": x.type.severity,
                "acknowledged": x.id in acked,
                "is_late": bool(pending and x.published_at and timezone.localdate(x.published_at) < limit),
                "recorded_by_name": users.get(x.recorded_by, ""),
            }
        )
    return rows


def _detail(request: Request, occurrence_id: uuid.UUID, code: int = status.HTTP_200_OK) -> Response:
    item = Occurrence.objects.select_related("type").get(id=occurrence_id)
    can_manage = can_access_unit(request, MANAGE, item.unit_id)
    users = user_display([u for u in (item.decided_by, item.cancelled_by) if u])
    body = (
        _rows([item])[0]
        | {f: getattr(item, f) for f in DETAIL}
        | {
            "decided_by_name": users.get(item.decided_by, "") if item.decided_by else "",
            "cancelled_by_name": users.get(item.cancelled_by, "") if item.cancelled_by else "",
            "acknowledgements": item.acknowledgements.all(),
            "can_edit": item.status == Status.OPEN and (can_manage or item.recorded_by == actor_id(request)),
            "can_manage": can_manage,
        }
    )
    return Response(s.OccurrenceDetailSerializer(body).data, status=code, headers=NO_STORE)


# ------------------------------------------------------------------ tipos


class TypeListView(PedagogicalView):
    permission_map = {"GET": REGISTER, "POST": MANAGE}

    @extend_schema(
        tags=TAG, responses={200: s.OccurrenceTypeSerializer(many=True)}, operation_id="occurrence_types_list"
    )
    def get(self, request: Request) -> Response:
        return Response(s.OccurrenceTypeSerializer(OccurrenceType.objects.all(), many=True).data)

    @extend_schema(
        tags=TAG, request=s.OccurrenceTypeInputSerializer, responses={201: s.OccurrenceTypeSerializer},
        operation_id="occurrence_types_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        item = services.save_type(None, **_valid(s.OccurrenceTypeInputSerializer, request))
        return Response(s.OccurrenceTypeSerializer(item).data, status=status.HTTP_201_CREATED)


class TypeView(PedagogicalView):
    @extend_schema(
        tags=TAG, request=s.OccurrenceTypeInputSerializer, responses={200: s.OccurrenceTypeSerializer},
        operation_id="occurrence_types_update",
    )  # fmt: skip
    def put(self, request: Request, type_id: uuid.UUID) -> Response:
        item = services.save_type(type_id, **_valid(s.OccurrenceTypeInputSerializer, request))
        return Response(s.OccurrenceTypeSerializer(item).data)


# ------------------------------------------------------------------ registro e análise


class StudentSearchView(PedagogicalView):
    """Alunos que a pessoa pode escolher no registro."""

    required_permission = REGISTER

    @extend_schema(
        tags=TAG, parameters=[OpenApiParameter("q", str, description="Nome ou RA")],
        responses={200: s.OccurrenceStudentSerializer(many=True)}, operation_id="occurrence_students",
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        term = request.query_params.get("q", "").strip()
        found: dict[uuid.UUID, StudentInfo] = {}
        access = request_access(request)
        if access.has(MANAGE) and term:
            units = access.units_for(MANAGE)
            matches = matching_students(term)
            if units is not None:
                matches = matches.filter(Q(unit_id__in=units) | Q(id__in=students_enrolled_in(units)))
            found = student_infos(set(matches.order_by("person__full_name")[:SEARCH_LIMIT]))
        taught = set(_taught(request).values())
        if term:
            taught &= set(matching_students(term).filter(id__in=taught))
        found |= student_infos(taught)
        chosen = sorted(found.values(), key=lambda x: x.name.casefold())
        # Sem busca, o professor recebe a lista inteira dos seus alunos.
        chosen = chosen[:SEARCH_LIMIT] if term else chosen
        active = {e.student_id: e.class_group_id for e in student_enrollments([x.id for x in chosen])
                  if e.status == "active" and e.class_group_id}  # fmt: skip
        groups = class_group_names(set(active.values()))
        rows = [
            {
                "id": x.id, "name": x.name, "registration_number": x.registration_number,
                "class_group_name": groups.get(active[x.id], "") if x.id in active else "",
            }
            for x in chosen
        ]  # fmt: skip
        return Response(s.OccurrenceStudentSerializer(rows, many=True).data, headers=NO_STORE)


class OccurrenceListView(PedagogicalView):
    required_permission = REGISTER

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("q", str, description="Aluno: nome ou RA"),
            OpenApiParameter("status", str, enum=FILTERS),
            OpenApiParameter("type", uuid.UUID),
            *PAGE_PARAMS,
        ],
        responses={200: paginated_schema("OccurrencePage", s.OccurrenceSerializer)},
        operation_id="occurrences_list",
    )
    def get(self, request: Request) -> Response:
        qs = _visible(request).select_related("type")
        if term := request.query_params.get("q", "").strip():
            qs = qs.filter(student_id__in=matching_students(term))
        if raw := request.query_params.get("type"):
            try:
                qs = qs.filter(type_id=uuid.UUID(raw))
            except ValueError:
                raise DomainError(
                    "Parâmetro inválido.", code="validation_error", errors={"type": ["UUID inválido."]}
                ) from None
        if state := request.query_params.get("status"):
            if state not in FILTERS:
                raise DomainError(
                    "Parâmetro inválido.", code="validation_error", errors={"status": [f"Use {', '.join(FILTERS)}."]}
                )
            if state in (AWAITING, LATE):
                qs = services.awaiting(qs)
                if state == LATE:
                    qs = qs.filter(published_at__date__lt=services.late_since())
            else:
                qs = qs.filter(status=state)
        response = paged(
            self, request, qs.order_by("-occurred_on", "-created_at", "id"),
            lambda page: s.OccurrenceSerializer(_rows(page), many=True).data,
        )  # fmt: skip
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(
        tags=TAG, request=s.OccurrenceInputSerializer, responses={201: s.OccurrenceDetailSerializer},
        operation_id="occurrences_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.OccurrenceInputSerializer, request)
        student_id = data.pop("student_id")
        taught = _taught(request)
        place = next(
            (
                p
                for p in services.student_places(student_id, data["occurred_on"])
                if can_access_unit(request, MANAGE, p.unit_id) or p.enrollment_id in taught
            ),
            None,
        )
        if place is None:
            raise NotFoundError("Aluno não encontrado.", code="student_not_found")
        item = services.register(student_id, place, services.OccurrenceInput(**data), actor_id=actor_id(request))
        return _detail(request, item.id, status.HTTP_201_CREATED)


class OccurrenceSummaryView(PedagogicalView):
    @extend_schema(tags=TAG, responses={200: s.OccurrenceSummarySerializer}, operation_id="occurrences_summary")
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, Occurrence.objects.all(), MANAGE)
        pending = services.awaiting(qs)
        body = {
            "open": qs.filter(status=Status.OPEN).count(),
            "awaiting": pending.count(),
            "late": pending.filter(published_at__date__lt=services.late_since()).count(),
        }
        return Response(body, headers=NO_STORE)


class OccurrenceView(PedagogicalView):
    required_permission = REGISTER

    @extend_schema(tags=TAG, responses={200: s.OccurrenceDetailSerializer}, operation_id="occurrences_retrieve")
    def get(self, request: Request, occurrence_id: uuid.UUID) -> Response:
        return _detail(request, _find(request, occurrence_id).id)

    @extend_schema(
        tags=TAG, request=s.OccurrenceUpdateSerializer, responses={200: s.OccurrenceDetailSerializer},
        operation_id="occurrences_update",
    )  # fmt: skip
    def put(self, request: Request, occurrence_id: uuid.UUID) -> Response:
        data = _valid(s.OccurrenceUpdateSerializer, request)
        _find(request, occurrence_id)
        return _detail(request, services.update(occurrence_id, services.OccurrenceInput(**data)).id)


class OccurrencePublishView(PedagogicalView):
    @extend_schema(
        tags=TAG, request=s.OccurrencePublishSerializer, responses={200: s.OccurrenceDetailSerializer},
        operation_id="occurrences_publish",
    )  # fmt: skip
    def post(self, request: Request, occurrence_id: uuid.UUID) -> Response:
        data = services.PublishInput(**_valid(s.OccurrencePublishSerializer, request))
        _managed(request, occurrence_id)
        services.publish_occurrence(occurrence_id, data, actor_id=actor_id(request))
        return _detail(request, occurrence_id)


class OccurrenceDismissView(PedagogicalView):
    @extend_schema(
        tags=TAG, request=s.OccurrenceReasonSerializer, responses={200: s.OccurrenceDetailSerializer},
        operation_id="occurrences_dismiss",
    )  # fmt: skip
    def post(self, request: Request, occurrence_id: uuid.UUID) -> Response:
        reason = _valid(s.OccurrenceReasonSerializer, request)["reason"]
        _managed(request, occurrence_id)
        services.dismiss(occurrence_id, reason, actor_id=actor_id(request))
        return _detail(request, occurrence_id)


class OccurrenceCancelView(PedagogicalView):
    @extend_schema(
        tags=TAG, request=s.OccurrenceReasonSerializer, responses={200: s.OccurrenceDetailSerializer},
        operation_id="occurrences_cancel",
    )  # fmt: skip
    def post(self, request: Request, occurrence_id: uuid.UUID) -> Response:
        reason = _valid(s.OccurrenceReasonSerializer, request)["reason"]
        _managed(request, occurrence_id)
        services.cancel(occurrence_id, reason, actor_id=actor_id(request))
        return _detail(request, occurrence_id)


class OccurrenceInPersonView(PedagogicalView):
    @extend_schema(
        tags=TAG, request=s.OccurrenceInPersonSerializer, responses={200: s.OccurrenceDetailSerializer},
        operation_id="occurrences_acknowledge_in_person",
    )  # fmt: skip
    def post(self, request: Request, occurrence_id: uuid.UUID) -> Response:
        data = _valid(s.OccurrenceInPersonSerializer, request)
        _managed(request, occurrence_id)
        services.acknowledge_in_person(occurrence_id, **data, actor_id=actor_id(request))
        return _detail(request, occurrence_id)


# ------------------------------------------------------------------ portal


def _entitled(request: Request, student_id: uuid.UUID) -> None:
    """O responsável legal do menor ou o próprio aluno maior, sem restrição de acesso (RN-CAD-005)."""
    student = student_info(student_id)
    titulars = titulars_for_user(actor_id(request), timezone.localdate())
    if student is None or student.person_id not in {t.person_id for t in titulars}:
        raise NotFoundError("Aluno não encontrado.", code="student_not_found")


def _portal_rows(request: Request, qs: QuerySet[Occurrence]) -> list[dict[str, Any]]:
    items = list(qs.filter(status__in=(Status.PUBLISHED, Status.CANCELLED)).select_related("type"))
    mine = dict(
        OccurrenceAcknowledgement.objects.filter(
            occurrence_id__in=[x.id for x in items], user_id=actor_id(request)
        ).values_list("occurrence_id", "created_at")
    )
    fields = ("id", "occurred_on", "status", "measure", "suspension_start", "suspension_end", "family_message",
              "published_at", "requires_acknowledgement")  # fmt: skip
    return [
        {f: getattr(x, f) for f in fields}
        | {
            "type_name": x.type.name,
            "acknowledged_at": mine.get(x.id),
            "can_acknowledge": x.status == Status.PUBLISHED and x.requires_acknowledgement and x.id not in mine,
        }
        for x in items
    ]


class PortalOccurrencesView(PortalView):
    @extend_schema(
        tags=TAG, responses={200: s.PortalOccurrenceSerializer(many=True)}, operation_id="portal_occurrences"
    )  # fmt: skip
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        _entitled(request, student_id)
        rows = _portal_rows(request, Occurrence.objects.filter(student_id=student_id))
        return Response(s.PortalOccurrenceSerializer(rows, many=True).data, headers=NO_STORE)


class PortalAcknowledgeView(PortalView):
    @extend_schema(
        tags=TAG,
        request=None,
        responses={200: s.PortalOccurrenceSerializer},
        operation_id="portal_occurrence_acknowledge",
    )
    def post(self, request: Request, occurrence_id: uuid.UUID) -> Response:
        item = Occurrence.objects.filter(
            id=occurrence_id, status__in=(Status.PUBLISHED, Status.CANCELLED)
        ).first()  # fmt: skip
        if item is None:
            raise NotFoundError("Ocorrência não encontrada.", code="occurrence_not_found")
        _entitled(request, item.student_id)
        user_id = actor_id(request)
        services.acknowledge_portal(item.id, user_id=user_id, person_name=user_display([user_id]).get(user_id, ""))
        [row] = _portal_rows(request, Occurrence.objects.filter(id=item.id))
        return Response(s.PortalOccurrenceSerializer(row).data, headers=NO_STORE)
