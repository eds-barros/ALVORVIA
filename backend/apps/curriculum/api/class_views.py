"""API de turmas, turmas-disciplina e alocação docente (RF-CAD-014, RN-ACA-006, RN-MAT-001).

Autorização:
- turmas e turmas-disciplina pertencem a uma unidade: escopo por unidade (ABAC) com
  ``curriculum.class.view`` / ``curriculum.class.manage``. Fora do escopo, 404;
- ``my-sections/`` atende o professor: lista só as turmas-disciplina em que ele tem alocação
  vigente na data (RN-ACA-006), sem exigir permissão de unidade.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from django.db.models import Count, Prefetch, QuerySet
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import can_access_unit, scope_queryset
from apps.core.api.request import actor_id
from apps.core.exceptions import NotFoundError
from apps.curriculum import class_services as cs
from apps.curriculum.api import class_serializers as s
from apps.curriculum.api.views import CurriculumView, _require_unit, _uuid_param, _valid
from apps.curriculum.models import (
    ClassGroup,
    Curriculum,
    CurriculumComponent,
    CurriculumLevel,
    EducationLevel,
    Room,
    Section,
    TeachingAssignment,
)
from apps.institution.interfaces import period_names, unit_periods
from apps.people.interfaces import active_teachers, teacher_for_user, teacher_names

TAG = ["curriculum"]
VIEW = "curriculum.class.view"
MANAGE = "curriculum.class.manage"
NO_CONTENT = {204: None}
LIST_LIMIT = 500


def _sections_qs() -> QuerySet[Section]:
    qs: QuerySet[Section] = Section.objects.select_related(
        "component__subject", "class_group__default_room", "room"
    ).prefetch_related(Prefetch("teaching_assignments", queryset=TeachingAssignment.objects.all()))
    return qs


def _groups_qs() -> QuerySet[ClassGroup]:
    qs: QuerySet[ClassGroup] = ClassGroup.objects.select_related("level__curriculum__program").annotate(
        sections_total=Count("sections")
    )
    return qs


def _context(groups: Sequence[Any] = (), sections: Sequence[Any] = ()) -> dict[str, Any]:
    all_sections = list(sections) + [x for g in groups for x in getattr(g, "_prefetched_sections", [])]
    period_ids = {g.academic_period_id for g in groups} | {x.academic_period_id for x in all_sections}
    teacher_ids = {a.teacher_id for x in all_sections for a in x.teaching_assignments.all()}
    return {"period_names": period_names(period_ids), "teacher_names": teacher_names(teacher_ids)}


def _group_in_scope(request: Request, group_id: uuid.UUID, permission: str) -> ClassGroup:
    group: ClassGroup | None = scope_queryset(request, _groups_qs(), permission).filter(id=group_id).first()
    if group is None:
        raise NotFoundError("Turma não encontrada.", code="class_group_not_found")
    return group


def _section_in_scope(request: Request, section_id: uuid.UUID, permission: str) -> Section:
    section: Section | None = scope_queryset(request, _sections_qs(), permission).filter(id=section_id).first()
    if section is None:
        raise NotFoundError("Turma-disciplina não encontrada.", code="section_not_found")
    return section


def _group_detail(request: Request, group_id: uuid.UUID, code: int = status.HTTP_200_OK) -> Response:
    group = _group_in_scope(request, group_id, VIEW if request.method == "GET" else MANAGE)
    sections = list(_sections_qs().filter(class_group_id=group.id).order_by("code"))
    group._prefetched_sections = sections  # type: ignore[attr-defined]
    ctx = _context(groups=[group])
    data = dict(s.ClassGroupSerializer(group, context=ctx).data)
    data["sections"] = s.SectionSerializer(sections, many=True, context=ctx).data
    return Response(data, status=code)


def _section_response(request: Request, section_id: uuid.UUID, code: int = status.HTTP_200_OK) -> Response:
    section = _section_in_scope(request, section_id, VIEW if request.method == "GET" else MANAGE)
    return Response(s.SectionSerializer(section, context=_context(sections=[section])).data, status=code)


def _filtered(request: Request, qs: QuerySet[Any]) -> QuerySet[Any]:
    unit_id = _uuid_param(request, "unit_id")
    period_id = _uuid_param(request, "academic_period_id")
    if unit_id:
        qs = qs.filter(unit_id=unit_id)
    if period_id:
        qs = qs.filter(academic_period_id=period_id)
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])
    return qs


FILTERS = [
    OpenApiParameter("unit_id", OpenApiTypes.UUID),
    OpenApiParameter("academic_period_id", OpenApiTypes.UUID),
    OpenApiParameter("status", OpenApiTypes.STR),
]


# ------------------------------------------------------------------ turmas


class ClassGroupListView(CurriculumView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=FILTERS,
        responses={200: s.ClassGroupSerializer(many=True)},
        operation_id="curriculum_class_groups_list",
    )
    def get(self, request: Request) -> Response:
        qs = _filtered(request, scope_queryset(request, _groups_qs(), VIEW))
        groups = list(qs.order_by("name")[:LIST_LIMIT])
        return Response(s.ClassGroupSerializer(groups, many=True, context=_context(groups=groups)).data)

    @extend_schema(
        tags=TAG,
        request=s.ClassGroupWriteSerializer,
        responses={201: s.ClassGroupDetailSerializer},
        operation_id="curriculum_class_groups_create",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.ClassGroupWriteSerializer, request)
        _require_unit(request, MANAGE, data["unit_id"])
        group = cs.create_class_group(cs.ClassGroupInput(**data), actor_id=actor_id(request))
        return _group_detail(request, group.id, status.HTTP_201_CREATED)


class ClassGroupDetailView(CurriculumView):
    permission_map = {"GET": VIEW, "PUT": MANAGE, "DELETE": MANAGE}

    @extend_schema(
        tags=TAG, responses={200: s.ClassGroupDetailSerializer}, operation_id="curriculum_class_groups_retrieve"
    )
    def get(self, request: Request, group_id: uuid.UUID) -> Response:
        return _group_detail(request, group_id)

    @extend_schema(
        tags=TAG,
        request=s.ClassGroupUpdateSerializer,
        responses={200: s.ClassGroupDetailSerializer},
        operation_id="curriculum_class_groups_update",
    )
    def put(self, request: Request, group_id: uuid.UUID) -> Response:
        _group_in_scope(request, group_id, MANAGE)
        data = _valid(s.ClassGroupUpdateSerializer, request)
        cs.update_class_group(group_id, cs.ClassGroupUpdate(**data), actor_id=actor_id(request))
        return _group_detail(request, group_id)

    @extend_schema(tags=TAG, responses=NO_CONTENT, operation_id="curriculum_class_groups_destroy")
    def delete(self, request: Request, group_id: uuid.UUID) -> Response:
        _group_in_scope(request, group_id, MANAGE)
        cs.delete_class_group(group_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ClassGroupStatusView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.ClassGroupStatusSerializer,
        responses={200: s.ClassGroupDetailSerializer},
        operation_id="curriculum_class_groups_status",
    )
    def post(self, request: Request, group_id: uuid.UUID) -> Response:
        _group_in_scope(request, group_id, MANAGE)
        data = _valid(s.ClassGroupStatusSerializer, request)
        cs.set_class_group_status(group_id, data["status"], actor_id=actor_id(request))
        return _group_detail(request, group_id)


# ------------------------------------------------------------------ turmas-disciplina


class SectionListView(CurriculumView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[
            *FILTERS,
            OpenApiParameter("class_group_id", OpenApiTypes.UUID),
            OpenApiParameter("standalone", OpenApiTypes.BOOL, description="Somente ofertas sem turma (superior)"),
        ],
        responses={200: s.SectionSerializer(many=True)},
        operation_id="curriculum_sections_list",
    )
    def get(self, request: Request) -> Response:
        qs = _filtered(request, scope_queryset(request, _sections_qs(), VIEW))
        group_id = _uuid_param(request, "class_group_id")
        if group_id:
            qs = qs.filter(class_group_id=group_id)
        if request.query_params.get("standalone") in {"true", "1"}:
            qs = qs.filter(class_group__isnull=True)
        sections = list(qs.order_by("code")[:LIST_LIMIT])
        return Response(s.SectionSerializer(sections, many=True, context=_context(sections=sections)).data)

    @extend_schema(
        tags=TAG,
        request=s.SectionWriteSerializer,
        responses={201: s.SectionSerializer},
        operation_id="curriculum_sections_create",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.SectionWriteSerializer, request)
        _require_unit(request, MANAGE, data["unit_id"])
        section = cs.create_section(cs.SectionInput(**data), actor_id=actor_id(request))
        return _section_response(request, section.id, status.HTTP_201_CREATED)


class SectionDetailView(CurriculumView):
    permission_map = {"GET": VIEW, "PUT": MANAGE, "DELETE": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.SectionSerializer}, operation_id="curriculum_sections_retrieve")
    def get(self, request: Request, section_id: uuid.UUID) -> Response:
        return _section_response(request, section_id)

    @extend_schema(
        tags=TAG,
        request=s.SectionUpdateSerializer,
        responses={200: s.SectionSerializer},
        operation_id="curriculum_sections_update",
    )
    def put(self, request: Request, section_id: uuid.UUID) -> Response:
        _section_in_scope(request, section_id, MANAGE)
        data = _valid(s.SectionUpdateSerializer, request)
        cs.update_section(section_id, cs.SectionUpdate(**data), actor_id=actor_id(request))
        return _section_response(request, section_id)

    @extend_schema(tags=TAG, responses=NO_CONTENT, operation_id="curriculum_sections_destroy")
    def delete(self, request: Request, section_id: uuid.UUID) -> Response:
        _section_in_scope(request, section_id, MANAGE)
        cs.delete_section(section_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class SectionStatusView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.SectionStatusSerializer,
        responses={200: s.SectionSerializer},
        operation_id="curriculum_sections_status",
    )
    def post(self, request: Request, section_id: uuid.UUID) -> Response:
        _section_in_scope(request, section_id, MANAGE)
        data = _valid(s.SectionStatusSerializer, request)
        cs.set_section_status(section_id, data["status"], actor_id=actor_id(request))
        return _section_response(request, section_id)


# ------------------------------------------------------------------ alocação docente


class AssignmentListView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.TeachingAssignmentWriteSerializer,
        responses={201: s.SectionSerializer},
        operation_id="curriculum_assignments_create",
    )
    def post(self, request: Request, section_id: uuid.UUID) -> Response:
        _section_in_scope(request, section_id, MANAGE)
        data = _valid(s.TeachingAssignmentWriteSerializer, request)
        cs.assign_teacher(section_id, cs.AssignmentInput(**data), actor_id=actor_id(request))
        return _section_response(request, section_id, status.HTTP_201_CREATED)


def _assignment_section(request: Request, assignment_id: uuid.UUID) -> uuid.UUID:
    section_id = TeachingAssignment.objects.filter(id=assignment_id).values_list("section_id", flat=True).first()
    if section_id is None:
        raise NotFoundError("Alocação não encontrada.", code="assignment_not_found")
    _section_in_scope(request, section_id, MANAGE)
    return section_id


class AssignmentDetailView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.TeachingAssignmentWriteSerializer,
        responses={200: s.SectionSerializer},
        operation_id="curriculum_assignments_update",
    )
    def put(self, request: Request, assignment_id: uuid.UUID) -> Response:
        section_id = _assignment_section(request, assignment_id)
        data = _valid(s.TeachingAssignmentWriteSerializer, request)
        cs.update_assignment(assignment_id, cs.AssignmentInput(**data), actor_id=actor_id(request))
        return _section_response(request, section_id)

    @extend_schema(tags=TAG, responses={200: s.SectionSerializer}, operation_id="curriculum_assignments_destroy")
    def delete(self, request: Request, assignment_id: uuid.UUID) -> Response:
        section_id = _assignment_section(request, assignment_id)
        cs.delete_assignment(assignment_id, actor_id=actor_id(request))
        return _section_response(request, section_id)


# ------------------------------------------------------------------ professor


class MySectionsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=TAG, responses={200: s.SectionSerializer(many=True)}, operation_id="curriculum_my_sections")
    def get(self, request: Request) -> Response:
        teacher_id = teacher_for_user(actor_id(request))
        if teacher_id is None:
            return Response([])
        ids = cs.teacher_sections(teacher_id, timezone.localdate()).values("id")
        sections = list(_sections_qs().filter(id__in=ids).order_by("code"))
        return Response(s.SectionSerializer(sections, many=True, context=_context(sections=sections)).data)


# ------------------------------------------------------------------ opções dos formulários


class OfferOptionsView(CurriculumView):
    """Opções para turmas, ofertas e alocação na unidade: períodos, séries, disciplinas, salas e professores."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("unit_id", OpenApiTypes.UUID, required=True)],
        responses={200: s.OfferOptionsSerializer},
        operation_id="curriculum_offer_options",
    )
    def get(self, request: Request) -> Response:
        unit_id = _uuid_param(request, "unit_id")
        if unit_id is None or not can_access_unit(request, VIEW, unit_id):
            raise NotFoundError("Unidade não encontrada.", code="unit_not_found")
        offered = {
            "curriculum__status": Curriculum.Status.ACTIVE,
            "curriculum__program__is_active": True,
            "curriculum__program__units__unit_id": unit_id,
        }
        levels = (
            CurriculumLevel.objects.filter(**offered, curriculum__program__education_level=EducationLevel.BASIC)
            .select_related("curriculum__program")
            .order_by("curriculum__program__name", "sequence")
        )
        components = (
            CurriculumComponent.objects.filter(**offered, curriculum__program__education_level=EducationLevel.HIGHER)
            .select_related("subject", "curriculum__program")
            .order_by("subject__code")
        )
        rooms = Room.objects.filter(unit_id=unit_id, is_active=True).order_by("code")
        data = {
            "periods": [
                {"id": p.id, "name": p.name, "education_level": p.education_level, "status": p.status,
                 "start_date": p.start_date, "end_date": p.end_date}
                for p in unit_periods(unit_id)
            ],
            "levels": [
                {"id": lv.id, "name": f"{lv.curriculum.program.name} — {lv.name} ({lv.curriculum.code})"}
                for lv in levels
            ],
            "components": [
                {"id": c.id, "name": f"{c.subject.code} — {c.subject.name} ({c.curriculum.program.name})"}
                for c in components
            ],
            "rooms": [{"id": r.id, "name": f"{r.code} — {r.name} ({r.capacity} lugares)"} for r in rooms],
            "teachers": [{"id": tid, "name": name} for tid, name in active_teachers()],
        }  # fmt: skip
        return Response(s.OfferOptionsSerializer(data).data)
