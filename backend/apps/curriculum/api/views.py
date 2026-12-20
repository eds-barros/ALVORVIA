"""API da estrutura acadêmica: ``/api/v1/curriculum/`` (RF-CAD-013 a 015).

Autorização:
- cursos, matrizes e disciplinas formam o catálogo do tenant: quem tem a permissão em qualquer
  unidade consulta tudo (como o cadastro de pessoas, ADR-0028). Incluir ou retirar uma unidade
  do curso exige a permissão de gestão naquela unidade;
- salas pertencem a uma unidade e seguem o escopo por unidade (ABAC). Fora do escopo, 404.
"""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Count, Prefetch, Q, QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, can_access_unit, scope_queryset
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.curriculum import services
from apps.curriculum.api import serializers as s
from apps.curriculum.models import (
    ComponentRequisite,
    Curriculum,
    CurriculumComponent,
    Program,
    Room,
    Subject,
)

TAG = ["curriculum"]
VIEW = "curriculum.structure.view"
MANAGE = "curriculum.structure.manage"
ROOM_VIEW = "curriculum.room.view"
ROOM_MANAGE = "curriculum.room.manage"
NO_CONTENT = {204: None}


class CurriculumView(APIView):
    permission_classes = [IsAuthenticated, HasPermission]


def _require_unit(request: Request, permission: str, unit_id: uuid.UUID | None) -> None:
    if not can_access_unit(request, permission, unit_id):
        raise PermissionDeniedError("Você não tem permissão nesta unidade.", code="unit_out_of_scope")


def _uuid_param(request: Request, name: str) -> uuid.UUID | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise DomainError("Parâmetro inválido.", code="validation_error", errors={name: ["UUID inválido."]}) from None


def _valid(serializer_class: type, request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


def _programs() -> QuerySet[Program]:
    qs: QuerySet[Program] = Program.objects.prefetch_related("units").annotate(curricula_total=Count("curricula"))
    return qs


def _curriculum_detail(curriculum_id: uuid.UUID) -> Curriculum:
    components = CurriculumComponent.objects.select_related("subject").prefetch_related(
        Prefetch("requisites", queryset=ComponentRequisite.objects.order_by("created_at"))
    )
    curriculum = (
        Curriculum.objects.select_related("program")
        .prefetch_related(
            "levels", Prefetch("components", queryset=components.order_by("level__sequence", "subject__name"))
        )
        .filter(id=curriculum_id)
        .first()
    )
    if curriculum is None:
        raise NotFoundError("Matriz curricular não encontrada.", code="curriculum_not_found")
    return curriculum


def _detail_response(curriculum_id: uuid.UUID, code: int = status.HTTP_200_OK) -> Response:
    return Response(s.CurriculumDetailSerializer(_curriculum_detail(curriculum_id)).data, status=code)


# ------------------------------------------------------------------ cursos


class ProgramListView(CurriculumView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("q", OpenApiTypes.STR, description="Código ou nome"),
            OpenApiParameter("education_level", OpenApiTypes.STR),
            OpenApiParameter("unit_id", OpenApiTypes.UUID, description="Cursos ofertados na unidade"),
        ],
        responses={200: s.ProgramSerializer(many=True)},
        operation_id="curriculum_programs_list",
    )
    def get(self, request: Request) -> Response:
        qs = _programs()
        q = request.query_params.get("q", "").strip()
        if q:
            qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
        level = request.query_params.get("education_level")
        if level:
            qs = qs.filter(education_level=level)
        unit_id = _uuid_param(request, "unit_id")
        if unit_id:
            qs = qs.filter(units__unit_id=unit_id)
        return Response(s.ProgramSerializer(qs.order_by("name")[:500], many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.ProgramWriteSerializer,
        responses={201: s.ProgramSerializer},
        operation_id="curriculum_programs_create",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.ProgramWriteSerializer, request)
        program = services.create_program(services.ProgramInput(**data), actor_id=actor_id(request))
        return Response(s.ProgramSerializer(_programs().get(id=program.id)).data, status=status.HTTP_201_CREATED)


class ProgramDetailView(CurriculumView):
    permission_map = {"GET": VIEW, "PUT": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.ProgramSerializer}, operation_id="curriculum_programs_retrieve")
    def get(self, request: Request, program_id: uuid.UUID) -> Response:
        program = _programs().filter(id=program_id).first()
        if program is None:
            raise NotFoundError("Curso não encontrado.", code="program_not_found")
        return Response(s.ProgramSerializer(program).data)

    @extend_schema(
        tags=TAG,
        request=s.ProgramWriteSerializer,
        responses={200: s.ProgramSerializer},
        operation_id="curriculum_programs_update",
    )
    def put(self, request: Request, program_id: uuid.UUID) -> Response:
        data = _valid(s.ProgramWriteSerializer, request)
        services.update_program(program_id, services.ProgramInput(**data), actor_id=actor_id(request))
        return Response(s.ProgramSerializer(_programs().get(id=program_id)).data)


class ProgramUnitsView(CurriculumView):
    """Unidades que ofertam o curso: cada unidade incluída ou retirada exige escopo de gestão."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.ProgramUnitsSerializer,
        responses={200: s.ProgramSerializer},
        operation_id="curriculum_programs_units",
    )
    def put(self, request: Request, program_id: uuid.UUID) -> Response:
        unit_ids = _valid(s.ProgramUnitsSerializer, request)["unit_ids"]
        services.get_program(program_id)
        for unit_id in services.changed_units(program_id, unit_ids):
            _require_unit(request, MANAGE, unit_id)
        services.set_program_units(program_id, unit_ids, actor_id=actor_id(request))
        return Response(s.ProgramSerializer(_programs().get(id=program_id)).data)


# ------------------------------------------------------------------ disciplinas


class SubjectListView(CurriculumView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("q", OpenApiTypes.STR, description="Código, nome ou área"),
            OpenApiParameter("active", OpenApiTypes.BOOL, description="Somente ativas"),
        ],
        responses={200: s.SubjectSerializer(many=True)},
        operation_id="curriculum_subjects_list",
    )
    def get(self, request: Request) -> Response:
        qs = Subject.objects.all()
        q = request.query_params.get("q", "").strip()
        if q:
            qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q) | Q(knowledge_area__icontains=q))
        if request.query_params.get("active") in {"true", "1"}:
            qs = qs.filter(is_active=True)
        return Response(s.SubjectSerializer(qs.order_by("name")[:1000], many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.SubjectWriteSerializer,
        responses={201: s.SubjectSerializer},
        operation_id="curriculum_subjects_create",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.SubjectWriteSerializer, request)
        subject = services.create_subject(services.SubjectInput(**data), actor_id=actor_id(request))
        return Response(s.SubjectSerializer(subject).data, status=status.HTTP_201_CREATED)


class SubjectDetailView(CurriculumView):
    permission_map = {"GET": VIEW, "PUT": MANAGE, "DELETE": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.SubjectSerializer}, operation_id="curriculum_subjects_retrieve")
    def get(self, request: Request, subject_id: uuid.UUID) -> Response:
        return Response(s.SubjectSerializer(services.get_subject(subject_id)).data)

    @extend_schema(
        tags=TAG,
        request=s.SubjectWriteSerializer,
        responses={200: s.SubjectSerializer},
        operation_id="curriculum_subjects_update",
    )
    def put(self, request: Request, subject_id: uuid.UUID) -> Response:
        data = _valid(s.SubjectWriteSerializer, request)
        subject = services.update_subject(subject_id, services.SubjectInput(**data), actor_id=actor_id(request))
        return Response(s.SubjectSerializer(subject).data)

    @extend_schema(tags=TAG, responses=NO_CONTENT, operation_id="curriculum_subjects_destroy")
    def delete(self, request: Request, subject_id: uuid.UUID) -> Response:
        services.delete_subject(subject_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ matrizes


class CurriculumListView(CurriculumView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("program_id", OpenApiTypes.UUID),
            OpenApiParameter("status", OpenApiTypes.STR),
        ],
        responses={200: s.CurriculumSerializer(many=True)},
        operation_id="curriculum_curricula_list",
    )
    def get(self, request: Request) -> Response:
        qs = Curriculum.objects.all()
        program_id = _uuid_param(request, "program_id")
        if program_id:
            qs = qs.filter(program_id=program_id)
        state = request.query_params.get("status")
        if state:
            qs = qs.filter(status=state)
        return Response(s.CurriculumSerializer(qs.order_by("program__name", "-version")[:500], many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.CurriculumCreateSerializer,
        responses={201: s.CurriculumDetailSerializer},
        operation_id="curriculum_curricula_create",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.CurriculumCreateSerializer, request)
        program_id = data.pop("program_id")
        curriculum = services.create_curriculum(
            program_id, services.CurriculumInput(**data), actor_id=actor_id(request)
        )
        return _detail_response(curriculum.id, status.HTTP_201_CREATED)


class CurriculumDetailView(CurriculumView):
    permission_map = {"GET": VIEW, "PUT": MANAGE, "DELETE": MANAGE}

    @extend_schema(
        tags=TAG, responses={200: s.CurriculumDetailSerializer}, operation_id="curriculum_curricula_retrieve"
    )
    def get(self, request: Request, curriculum_id: uuid.UUID) -> Response:
        return _detail_response(curriculum_id)

    @extend_schema(
        tags=TAG,
        request=s.CurriculumWriteSerializer,
        responses={200: s.CurriculumDetailSerializer},
        operation_id="curriculum_curricula_update",
    )
    def put(self, request: Request, curriculum_id: uuid.UUID) -> Response:
        data = _valid(s.CurriculumWriteSerializer, request)
        services.update_curriculum(curriculum_id, services.CurriculumInput(**data), actor_id=actor_id(request))
        return _detail_response(curriculum_id)

    @extend_schema(tags=TAG, responses=NO_CONTENT, operation_id="curriculum_curricula_destroy")
    def delete(self, request: Request, curriculum_id: uuid.UUID) -> Response:
        services.delete_curriculum(curriculum_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class CurriculumActionView(CurriculumView):
    """Ativar, descontinuar ou criar nova versão."""

    required_permission = MANAGE
    action: str = ""

    def post(self, request: Request, curriculum_id: uuid.UUID) -> Response:
        actor = actor_id(request)
        if self.action == "activate":
            curriculum = services.activate_curriculum(curriculum_id, actor_id=actor)
        elif self.action == "retire":
            curriculum = services.retire_curriculum(curriculum_id, actor_id=actor)
        else:
            curriculum = services.new_version(curriculum_id, actor_id=actor)
            return _detail_response(curriculum.id, status.HTTP_201_CREATED)
        return _detail_response(curriculum.id)


class CurriculumActivateView(CurriculumActionView):
    action = "activate"

    @extend_schema(
        tags=TAG, request=None, responses={200: s.CurriculumDetailSerializer}, operation_id="curriculum_activate"
    )
    def post(self, request: Request, curriculum_id: uuid.UUID) -> Response:
        return super().post(request, curriculum_id)


class CurriculumRetireView(CurriculumActionView):
    action = "retire"

    @extend_schema(
        tags=TAG, request=None, responses={200: s.CurriculumDetailSerializer}, operation_id="curriculum_retire"
    )
    def post(self, request: Request, curriculum_id: uuid.UUID) -> Response:
        return super().post(request, curriculum_id)


class CurriculumNewVersionView(CurriculumActionView):
    action = "new_version"

    @extend_schema(
        tags=TAG, request=None, responses={201: s.CurriculumDetailSerializer}, operation_id="curriculum_new_version"
    )
    def post(self, request: Request, curriculum_id: uuid.UUID) -> Response:
        return super().post(request, curriculum_id)


class LevelListView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.LevelWriteSerializer,
        responses={201: s.CurriculumDetailSerializer},
        operation_id="curriculum_levels_create",
    )
    def post(self, request: Request, curriculum_id: uuid.UUID) -> Response:
        data = _valid(s.LevelWriteSerializer, request)
        services.add_level(curriculum_id, services.LevelInput(**data), actor_id=actor_id(request))
        return _detail_response(curriculum_id, status.HTTP_201_CREATED)


class LevelDetailView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.LevelWriteSerializer,
        responses={200: s.CurriculumDetailSerializer},
        operation_id="curriculum_levels_update",
    )
    def put(self, request: Request, level_id: uuid.UUID) -> Response:
        data = _valid(s.LevelWriteSerializer, request)
        level = services.update_level(level_id, services.LevelInput(**data), actor_id=actor_id(request))
        return _detail_response(level.curriculum_id)

    @extend_schema(tags=TAG, responses={200: s.CurriculumDetailSerializer}, operation_id="curriculum_levels_destroy")
    def delete(self, request: Request, level_id: uuid.UUID) -> Response:
        curriculum_id = services.get_level(level_id).curriculum_id
        services.delete_level(level_id, actor_id=actor_id(request))
        return _detail_response(curriculum_id)


class ComponentListView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.ComponentWriteSerializer,
        responses={201: s.CurriculumDetailSerializer},
        operation_id="curriculum_components_create",
    )
    def post(self, request: Request, curriculum_id: uuid.UUID) -> Response:
        data = _valid(s.ComponentWriteSerializer, request)
        services.add_component(curriculum_id, services.ComponentInput(**data), actor_id=actor_id(request))
        return _detail_response(curriculum_id, status.HTTP_201_CREATED)


class ComponentDetailView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.ComponentWriteSerializer,
        responses={200: s.CurriculumDetailSerializer},
        operation_id="curriculum_components_update",
    )
    def put(self, request: Request, component_id: uuid.UUID) -> Response:
        data = _valid(s.ComponentWriteSerializer, request)
        component = services.update_component(component_id, services.ComponentInput(**data), actor_id=actor_id(request))
        return _detail_response(component.curriculum_id)

    @extend_schema(
        tags=TAG, responses={200: s.CurriculumDetailSerializer}, operation_id="curriculum_components_destroy"
    )
    def delete(self, request: Request, component_id: uuid.UUID) -> Response:
        curriculum_id = services.get_component(component_id).curriculum_id
        services.delete_component(component_id, actor_id=actor_id(request))
        return _detail_response(curriculum_id)


class RequisiteListView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.RequisiteWriteSerializer,
        responses={201: s.CurriculumDetailSerializer},
        operation_id="curriculum_requisites_create",
    )
    def post(self, request: Request, component_id: uuid.UUID) -> Response:
        data = _valid(s.RequisiteWriteSerializer, request)
        requisite = services.add_requisite(component_id, services.RequisiteInput(**data), actor_id=actor_id(request))
        return _detail_response(requisite.component.curriculum_id, status.HTTP_201_CREATED)


class RequisiteDetailView(CurriculumView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, responses={200: s.CurriculumDetailSerializer}, operation_id="curriculum_requisites_destroy"
    )
    def delete(self, request: Request, requisite_id: uuid.UUID) -> Response:
        requisite = ComponentRequisite.objects.select_related("component").filter(id=requisite_id).first()
        if requisite is None:
            raise NotFoundError("Requisito não encontrado.", code="requisite_not_found")
        curriculum_id = requisite.component.curriculum_id
        services.delete_requisite(requisite_id, actor_id=actor_id(request))
        return _detail_response(curriculum_id)


# ------------------------------------------------------------------ salas


def _room_in_scope(request: Request, room_id: uuid.UUID, permission: str) -> Room:
    room: Room | None = (
        scope_queryset(request, Room.objects.all(), permission, unit_field="unit_id").filter(id=room_id).first()
    )
    if room is None:
        raise NotFoundError("Sala não encontrada.", code="room_not_found")
    return room


class RoomListView(CurriculumView):
    permission_map = {"GET": ROOM_VIEW, "POST": ROOM_MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", OpenApiTypes.UUID),
            OpenApiParameter("active", OpenApiTypes.BOOL, description="Somente ativas"),
        ],
        responses={200: s.RoomSerializer(many=True)},
        operation_id="curriculum_rooms_list",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, Room.objects.all(), ROOM_VIEW, unit_field="unit_id")
        unit_id = _uuid_param(request, "unit_id")
        if unit_id:
            qs = qs.filter(unit_id=unit_id)
        if request.query_params.get("active") in {"true", "1"}:
            qs = qs.filter(is_active=True)
        return Response(s.RoomSerializer(qs.order_by("code")[:1000], many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.RoomWriteSerializer,
        responses={201: s.RoomSerializer},
        operation_id="curriculum_rooms_create",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.RoomWriteSerializer, request)
        _require_unit(request, ROOM_MANAGE, data["unit_id"])
        room = services.create_room(services.RoomInput(**data), actor_id=actor_id(request))
        return Response(s.RoomSerializer(room).data, status=status.HTTP_201_CREATED)


class RoomDetailView(CurriculumView):
    permission_map = {"GET": ROOM_VIEW, "PUT": ROOM_MANAGE, "DELETE": ROOM_MANAGE}

    @extend_schema(tags=TAG, responses={200: s.RoomSerializer}, operation_id="curriculum_rooms_retrieve")
    def get(self, request: Request, room_id: uuid.UUID) -> Response:
        return Response(s.RoomSerializer(_room_in_scope(request, room_id, ROOM_VIEW)).data)

    @extend_schema(
        tags=TAG,
        request=s.RoomWriteSerializer,
        responses={200: s.RoomSerializer},
        operation_id="curriculum_rooms_update",
    )
    def put(self, request: Request, room_id: uuid.UUID) -> Response:
        _room_in_scope(request, room_id, ROOM_MANAGE)
        data = _valid(s.RoomWriteSerializer, request)
        room = services.update_room(room_id, services.RoomInput(**data), actor_id=actor_id(request))
        return Response(s.RoomSerializer(room).data)

    @extend_schema(tags=TAG, responses=NO_CONTENT, operation_id="curriculum_rooms_destroy")
    def delete(self, request: Request, room_id: uuid.UUID) -> Response:
        _room_in_scope(request, room_id, ROOM_MANAGE)
        services.delete_room(room_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)
