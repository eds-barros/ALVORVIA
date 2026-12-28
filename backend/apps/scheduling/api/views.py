"""API do quadro de horários: ``/api/v1/scheduling/`` (RF-ACA-012, RN-ACA-011, ADR-0056).

A gestão alcança as unidades do perfil. O professor vê o próprio horário e o portal, o do aluno vinculado.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, ModuleEnabled, can_access_unit, request_access, scope_queryset
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError
from apps.curriculum.interfaces import (
    SectionInfo,
    default_rooms,
    offerings,
    room_infos,
    section_allocations,
    section_infos,
    sections_of_teachers,
    teacher_allocations,
    unit_rooms,
    unit_teacher_ids,
)
from apps.enrollment.interfaces import enrollment_members, student_enrollments
from apps.institution.interfaces import open_periods, period_info, period_school_dates, unit_names
from apps.people.interfaces import portal_students, teacher_for_user, teacher_names
from apps.scheduling import board, services
from apps.scheduling.api import serializers as s
from apps.scheduling.models import BellSchedule, Timetable

TAG = ["scheduling"]
VIEW = "scheduling.timetable.view"
MANAGE = "scheduling.timetable.manage"
TEACH = "academic.diary.edit"
NO_STORE = {"Cache-Control": "no-store"}
Status = Timetable.Status


class SchedulingView(APIView):
    """O módulo contratado é o acadêmico: o quadro de horários não é vendido à parte."""

    permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
    required_module = "academic"
    required_permission = MANAGE


def _valid(serializer_class: type, request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


def _uuid_param(request: Request, name: str) -> uuid.UUID | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise DomainError("Parâmetro inválido.", code="validation_error", errors={name: ["UUID inválido."]}) from None


def _units(request: Request, permission: str) -> list[uuid.UUID] | None:
    units = request_access(request).units_for(permission)
    return None if units is None else list(units)


def _today_school_periods(period_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    today = timezone.localdate()
    return {p for p in set(period_ids) if today in period_school_dates(p)}


# ------------------------------------------------------------------ horários de aula


def _bell_rows(items: Iterable[BellSchedule]) -> list[dict[str, Any]]:
    found = list(items)
    names = unit_names({x.unit_id for x in found})
    usage = {
        x.id: x for x in BellSchedule.objects.filter(id__in=[x.id for x in found]).annotate(
            total=Count("timetables"), live=Count("timetables", filter=~Q(timetables__status=Status.DRAFT))
        )
    }  # fmt: skip
    return [
        {
            "id": x.id, "unit_id": x.unit_id, "unit_name": names.get(x.unit_id, ""), "name": x.name,
            "has_saturday": x.has_saturday, "slots": x.slots.all(),
            "is_locked": usage[x.id].live > 0, "timetable_count": usage[x.id].total,
        }
        for x in found
    ]  # fmt: skip


def _bell_input(data: dict[str, Any]) -> services.BellScheduleInput:
    return services.BellScheduleInput(
        data["name"], data["has_saturday"], [services.SlotInput(**x) for x in data["slots"]]
    )


class BellScheduleListView(SchedulingView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG, responses={200: s.BellScheduleSerializer(many=True)}, operation_id="bell_schedules_list"
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        items = scope_queryset(request, BellSchedule.objects.prefetch_related("slots"), VIEW)
        return Response(s.BellScheduleSerializer(_bell_rows(items), many=True).data)

    @extend_schema(
        tags=TAG, request=s.BellScheduleCreateSerializer, responses={201: s.BellScheduleSerializer},
        operation_id="bell_schedules_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.BellScheduleCreateSerializer, request)
        if not can_access_unit(request, MANAGE, data["unit_id"]):
            raise NotFoundError("Unidade não encontrada.", code="unit_not_found")
        item = services.create_bell_schedule(data["unit_id"], _bell_input(data))
        return Response(s.BellScheduleSerializer(_bell_rows([item])[0]).data, status=status.HTTP_201_CREATED)


class BellScheduleView(SchedulingView):
    def _check(self, request: Request, bell_schedule_id: uuid.UUID) -> None:
        if not can_access_unit(request, MANAGE, services.get_bell_schedule(bell_schedule_id).unit_id):
            raise NotFoundError("Conjunto de horários não encontrado.", code="bell_schedule_not_found")

    @extend_schema(
        tags=TAG, request=s.BellScheduleWriteSerializer, responses={200: s.BellScheduleSerializer},
        operation_id="bell_schedules_update",
    )  # fmt: skip
    def put(self, request: Request, bell_schedule_id: uuid.UUID) -> Response:
        self._check(request, bell_schedule_id)
        item = services.update_bell_schedule(
            bell_schedule_id, _bell_input(_valid(s.BellScheduleWriteSerializer, request))
        )
        return Response(s.BellScheduleSerializer(_bell_rows([item])[0]).data)

    @extend_schema(tags=TAG, responses={204: None}, operation_id="bell_schedules_destroy")
    def delete(self, request: Request, bell_schedule_id: uuid.UUID) -> Response:
        self._check(request, bell_schedule_id)
        services.delete_bell_schedule(bell_schedule_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ turmas


def _owner(request: Request, owner_id: uuid.UUID, permission: str) -> services.Owner:
    owner = services.get_owner(owner_id)
    if not can_access_unit(request, permission, owner.unit_id):
        raise NotFoundError("Turma não encontrada.", code="class_group_not_found")
    return owner


class ClassListView(SchedulingView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG, responses={200: s.TimetableClassSerializer(many=True)}, operation_id="timetable_classes_list"
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        """Turmas e ofertas dos períodos não encerrados, com a situação do quadro."""
        periods, today = open_periods(), timezone.localdate()
        found = offerings(_units(request, VIEW), list(periods))
        names = unit_names({x.unit_id for x in found})
        versions: dict[uuid.UUID, list[Timetable]] = defaultdict(list)
        live = Timetable.objects.filter(academic_period_id__in=list(periods)).exclude(status=Status.REPLACED)
        for t in live.order_by("valid_from"):
            versions[t.owner_id].append(t)
        conflicts = board.conflicts_by_owner()
        rows = []
        for x in found:
            published = [t for t in versions[x.id] if t.status == Status.PUBLISHED]
            current = [t for t in published if t.valid_from <= today and (not t.valid_until or t.valid_until >= today)]
            coming = [t for t in published if t.valid_from > today]
            rows.append(
                {
                    "id": x.id, "name": x.name, "is_class_group": x.is_class_group, "unit_id": x.unit_id,
                    "unit_name": names.get(x.unit_id, ""), "period_name": periods.get(x.academic_period_id, ""),
                    "shift_label": x.shift_label,
                    "current_from": current[0].valid_from if current else None,
                    "next_from": coming[0].valid_from if coming else None,
                    "has_draft": any(t.status == Status.DRAFT for t in versions[x.id]),
                    "conflicts": conflicts[x.id],
                    "can_manage": can_access_unit(request, MANAGE, x.unit_id),
                }
            )  # fmt: skip
        rows.sort(key=lambda r: (r["period_name"], r["name"]))
        return Response(s.TimetableClassSerializer(rows, many=True).data)


def _teachers_by_section(section_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    """Professores com alocação em aberto ou futura em cada turma-disciplina."""
    today = timezone.localdate()
    current = [a for a in section_allocations(section_ids) if a.valid_until is None or a.valid_until >= today]
    names = teacher_names({a.teacher_id for a in current})
    found: dict[uuid.UUID, list[str]] = defaultdict(list)
    for a in current:
        if (name := names.get(a.teacher_id)) and name not in found[a.section_id]:
            found[a.section_id].append(name)
    return found


def _version(item: Timetable) -> dict[str, Any]:
    today = timezone.localdate()
    return {
        "id": item.id, "status": item.status, "valid_from": item.valid_from, "valid_until": item.valid_until,
        "is_current": item.status == Status.PUBLISHED and item.valid_from <= today
        and (item.valid_until is None or item.valid_until >= today),
    }  # fmt: skip


class ClassView(SchedulingView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG, responses={200: s.TimetableClassDetailSerializer}, operation_id="timetable_classes_retrieve"
    )  # fmt: skip
    def get(self, request: Request, owner_id: uuid.UUID) -> Response:
        owner = _owner(request, owner_id, VIEW)
        period = period_info(owner.academic_period_id)
        if period is None:  # pragma: no cover - período removido
            raise NotFoundError("Turma não encontrada.", code="class_group_not_found")
        ids = [x.id for x in owner.sections]
        teachers, default = _teachers_by_section(ids), default_rooms(ids)
        rooms = room_infos(default.values())
        versions = Timetable.objects.filter(services.owned_by(owner.id))
        body = {
            "id": owner.id, "name": owner.name, "unit_name": unit_names([owner.unit_id]).get(owner.unit_id, ""),
            "period_name": period.name, "period_start": period.start_date, "period_end": period.end_date,
            "shift_label": owner.shift_label,
            "can_manage": can_access_unit(request, MANAGE, owner.unit_id) and period.status != services.CLOSED,
            "sections": [
                {
                    "id": x.id, "subject_name": x.subject_name, "teacher_names": teachers[x.id],
                    "default_room_name": rooms[default[x.id]].name if default.get(x.id) in rooms else "",
                }
                for x in owner.sections
            ],
            "rooms": unit_rooms([owner.unit_id]),
            "bell_schedules": BellSchedule.objects.filter(unit_id=owner.unit_id),
            "versions": [_version(t) for t in versions.order_by("-valid_from", "-id")],
        }  # fmt: skip
        return Response(s.TimetableClassDetailSerializer(body).data)


# ------------------------------------------------------------------ quadro


def _conflict_rows(request: Request, item: Timetable) -> list[dict[str, Any]]:
    found = board.find_conflicts(item)
    teachers = teacher_names({c.resource_id for c in found if c.kind == board.TEACHER})
    rooms = room_infos({c.resource_id for c in found if c.kind == board.ROOM})
    sections = section_infos({c.other.section_id for c in found})

    def other_class(lesson: board.Lesson) -> str:
        if lesson.timetable_id == item.id:
            return "esta turma"
        if not can_access_unit(request, VIEW, lesson.unit_id):
            return "turma de outra unidade"
        section = sections.get(lesson.section_id)
        return (section.class_group_name or section.subject_name) if section else ""

    return [
        {
            "kind": c.kind, "weekday": c.lesson.weekday, "start_time": c.lesson.start_time,
            "entry_ids": [x.id for x in (c.lesson, c.other) if x.timetable_id == item.id],
            "resource_name": teachers.get(c.resource_id, "") if c.kind == board.TEACHER else rooms[c.resource_id].name,
            "other_class": other_class(c.other),
            "other_start_time": c.other.start_time, "other_end_time": c.other.end_time,
        }
        for c in found
        if c.kind == board.TEACHER or c.resource_id in rooms
    ]  # fmt: skip


def _detail(request: Request, item: Timetable, code: int = status.HTTP_200_OK) -> Response:
    valid = {x.id for x in services.get_owner(item.owner_id).sections}
    body = _version(item) | {
        "owner_id": item.owner_id,
        "bell_schedule": _bell_rows(BellSchedule.objects.filter(id=item.bell_schedule_id))[0],
        "entries": [e for e in item.entries.all() if e.section_id in valid],
        # Versão encerrada é histórico: não há conflito a resolver.
        "conflicts": _conflict_rows(request, item) if _is_live(item) else [],
    }
    return Response(s.TimetableDetailSerializer(body).data, status=code)


def _is_live(item: Timetable) -> bool:
    if item.status == Status.REPLACED:
        return False
    return item.valid_until is None or item.valid_until >= timezone.localdate()


def _timetable(request: Request, timetable_id: uuid.UUID, permission: str) -> Timetable:
    item = services.get_timetable(timetable_id)
    if not can_access_unit(request, permission, item.unit_id):
        raise NotFoundError("Quadro de horários não encontrado.", code="timetable_not_found")
    return item


class TimetableListView(SchedulingView):
    @extend_schema(
        tags=TAG, request=s.TimetableCreateSerializer, responses={201: s.TimetableDetailSerializer},
        operation_id="timetables_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.TimetableCreateSerializer, request)
        owner = _owner(request, data["owner_id"], MANAGE)
        item = services.create_draft(owner, data["bell_schedule_id"], data["valid_from"])
        return _detail(request, item, status.HTTP_201_CREATED)


class TimetableView(SchedulingView):
    permission_map = {"GET": VIEW, "PATCH": MANAGE, "DELETE": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.TimetableDetailSerializer}, operation_id="timetables_retrieve")
    def get(self, request: Request, timetable_id: uuid.UUID) -> Response:
        return _detail(request, _timetable(request, timetable_id, VIEW))

    @extend_schema(
        tags=TAG, request=s.TimetableStartSerializer, responses={200: s.TimetableDetailSerializer},
        operation_id="timetables_set_start",
    )  # fmt: skip
    def patch(self, request: Request, timetable_id: uuid.UUID) -> Response:
        _timetable(request, timetable_id, MANAGE)
        data = _valid(s.TimetableStartSerializer, request)
        return _detail(request, services.set_start(timetable_id, data["valid_from"]))

    @extend_schema(tags=TAG, responses={204: None}, operation_id="timetables_destroy")
    def delete(self, request: Request, timetable_id: uuid.UUID) -> Response:
        _timetable(request, timetable_id, MANAGE)
        services.delete_draft(timetable_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TimetableCellView(SchedulingView):
    @extend_schema(
        tags=TAG, request=s.TimetableCellSerializer, responses={200: s.TimetableDetailSerializer},
        operation_id="timetables_set_cell",
    )  # fmt: skip
    def put(self, request: Request, timetable_id: uuid.UUID) -> Response:
        _timetable(request, timetable_id, MANAGE)
        data = _valid(s.TimetableCellSerializer, request)
        lessons = [services.CellLesson(**x) for x in data["lessons"]]
        return _detail(request, services.set_cell(timetable_id, data["weekday"], data["slot_id"], lessons))


class TimetablePublishView(SchedulingView):
    @extend_schema(
        tags=TAG, request=None, responses={200: s.TimetableDetailSerializer}, operation_id="timetables_publish"
    )  # fmt: skip
    def post(self, request: Request, timetable_id: uuid.UUID) -> Response:
        _timetable(request, timetable_id, MANAGE)
        return _detail(request, services.publish(timetable_id))


# ------------------------------------------------------------------ semana


def _week_rows(lessons: Iterable[board.Lesson]) -> list[dict[str, Any]]:
    found = list(lessons)
    today = timezone.localdate()
    sections: dict[uuid.UUID, SectionInfo] = section_infos({x.section_id for x in found})
    rooms = room_infos({x.room_id for x in found if x.room_id})
    teachers = _teachers_by_section(list(sections))
    school_today = _today_school_periods(x.academic_period_id for x in found)
    return [
        {
            "id": x.id, "weekday": x.weekday, "start_time": x.start_time, "end_time": x.end_time,
            "section_id": x.section_id, "subject_name": sections[x.section_id].subject_name,
            "class_group_name": sections[x.section_id].class_group_name or sections[x.section_id].code,
            "room_name": rooms[x.room_id].name if x.room_id in rooms else "",
            "teacher_names": teachers[x.section_id],
            "starts_on": x.first_day if x.first_day > today else None,
            "is_today": x.weekday == today.isoweekday() and x.first_day <= today
            and x.academic_period_id in school_today,
        }
        for x in found
        if x.section_id in sections  # turma-disciplina cancelada sai do quadro
    ]  # fmt: skip


def _taught_by(teacher_id: uuid.UUID) -> list[board.Lesson]:
    """Aulas em que o professor está alocado hoje ou, no quadro que ainda não começou, no primeiro dia."""
    today = timezone.localdate()
    allocations = teacher_allocations(teacher_id)
    return [
        x
        for x in board.current_lessons(sections_of_teachers([teacher_id]))
        if any(a.section_id == x.section_id and a.covers(max(today, x.first_day)) for a in allocations)
    ]


class WeekView(SchedulingView):
    """Semana de um professor ou de uma sala, nas unidades do perfil."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("teacher_id", uuid.UUID), OpenApiParameter("room_id", uuid.UUID)],
        responses={200: s.WeekSerializer},
        operation_id="timetable_week",
    )
    def get(self, request: Request) -> Response:
        teacher_id, room_id = _uuid_param(request, "teacher_id"), _uuid_param(request, "room_id")
        units = _units(request, VIEW)
        chosen: list[board.Lesson] = []
        if teacher_id:
            chosen = _taught_by(teacher_id)
        elif room_id:
            chosen = board.room_lessons(room_id)
        teachers = teacher_names(unit_teacher_ids(units, list(open_periods()), timezone.localdate()))
        body = {
            "teachers": sorted(({"id": i, "name": n} for i, n in teachers.items()), key=lambda r: str(r["name"])),
            "rooms": unit_rooms(units),
            "lessons": _week_rows(x for x in chosen if can_access_unit(request, VIEW, x.unit_id)),
        }
        return Response(s.WeekSerializer(body).data)


class MyWeekView(SchedulingView):
    """Horário do professor da sessão."""

    required_permission = TEACH

    @extend_schema(tags=TAG, responses={200: s.WeekLessonSerializer(many=True)}, operation_id="timetable_my_week")
    def get(self, request: Request) -> Response:
        teacher_id = teacher_for_user(actor_id(request))
        if teacher_id is None:
            return Response([])
        rows = _week_rows(_taught_by(teacher_id))
        return Response(s.WeekLessonSerializer(rows, many=True).data, headers=NO_STORE)


class PortalWeekView(APIView):
    """Horário do aluno, para ele e para os responsáveis sem restrição (RN-CAD-005)."""

    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "academic"

    @extend_schema(
        tags=TAG, responses={200: s.PortalWeekLessonSerializer(many=True)}, operation_id="portal_timetable"
    )  # fmt: skip
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        today = timezone.localdate()
        if student_id not in {x.student_id for x in portal_students(actor_id(request), today)}:
            raise NotFoundError("Aluno não encontrado.", code="student_not_found")
        active = [e.id for e in student_enrollments([student_id]) if e.status == "active"]
        members = enrollment_members(active)
        lessons = [
            x
            for x in board.current_lessons({m.section_id for m in members})
            if any(m.section_id == x.section_id and m.is_member_on(max(today, x.first_day)) for m in members)
        ]
        return Response(s.PortalWeekLessonSerializer(_week_rows(lessons), many=True).data, headers=NO_STORE)
