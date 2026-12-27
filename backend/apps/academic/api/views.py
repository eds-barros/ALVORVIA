"""API do diário de classe: ``/api/v1/academic/`` (HU-ACA-001, HU-ACA-006).

Autorização em dois níveis: a permissão (``academic.diary.*``) e o escopo. Direção, Secretaria e
Orientação alcançam as unidades do perfil; o Professor, só as turmas-disciplina em que está alocado
(RN-ACA-006). A regra por data da aula fica em ``diary._authorize``.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date
from typing import Any

from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academic import diary, frequency
from apps.academic.api import serializers as s
from apps.academic.models import Attendance, AttendanceAlert, Lesson
from apps.academic.overview import charts, overview
from apps.access.interfaces import HasPermission, ModuleEnabled, can_access_unit, scope_queryset
from apps.core.api.pagination import PAGE_PARAMS, paged, paginated_schema
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import (
    SectionInfo,
    class_group_names,
    section_allocations,
    section_infos,
    sections_in,
    teacher_allocations,
)
from apps.enrollment.interfaces import section_members
from apps.institution.interfaces import (
    active_units,
    period_info,
    period_names,
    period_stages,
    running_periods,
    unit_names,
)
from apps.people.interfaces import (
    classroom_accommodations,
    portal_students,
    student_infos,
    teacher_for_user,
    teacher_names,
)

TAG = ["academic"]
VIEW = "academic.diary.view"
EDIT = "academic.diary.edit"
OVERRIDE = "academic.diary.override"
ACCOMMODATION = "people.accommodation.view"
PENDING_LIMIT = 50
NO_STORE = {"Cache-Control": "no-store"}


class AcademicView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
    required_module = "academic"


class DiaryBaseView(APIView):
    """Rotas do diário: a permissão depende da turma e é conferida em ``_scope``."""

    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "academic"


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


def _author(request: Request, section: SectionInfo, reason: str = "") -> diary.Author:
    teacher_id = teacher_for_user(actor_id(request)) if can_access_unit(request, EDIT, section.unit_id) else None
    return diary.Author(teacher_id, can_access_unit(request, OVERRIDE, section.unit_id), reason)


def _scope(request: Request, section_id: uuid.UUID) -> tuple[SectionInfo, diary.Author]:
    """Turma-disciplina que o ator pode consultar, e em que condição ele escreve."""
    section = diary.get_section(section_id)
    author = _author(request, section)
    if not can_access_unit(request, VIEW, section.unit_id) and not diary.is_allocated(author.teacher_id, section_id):
        raise PermissionDeniedError("Você não está alocado nesta turma.", code="section_out_of_scope")
    return section, author


def _section_rows(sections: Iterable[SectionInfo]) -> list[dict[str, Any]]:
    items = list(sections)
    ids = [x.id for x in items]
    today = timezone.localdate()
    units = unit_names({x.unit_id for x in items})
    periods = period_names({x.academic_period_id for x in items})
    summaries = frequency.lesson_summaries(ids, today)
    students = Counter(m.section_id for m in section_members(ids) if m.end_date is None)
    teachers: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for a in section_allocations(ids):
        if a.covers(today):
            teachers[a.section_id].append(a.teacher_id)
    names = teacher_names({t for group in teachers.values() for t in group})
    rows = []
    for x in items:
        summary = summaries.get(x.id, frequency.LessonSummary())
        rows.append(
            {
                "id": x.id,
                "code": x.code,
                "subject_name": x.subject_name,
                "class_group_name": x.class_group_name,
                "shift_label": x.shift_label,
                "unit_name": units.get(x.unit_id, ""),
                "period_name": periods.get(x.academic_period_id, ""),
                "teacher_names": [names[t] for t in teachers[x.id] if t in names],
                "students_total": students[x.id],
                "lessons_total": summary.total,
                "lessons_pending": summary.pending,
                "last_lesson_date": summary.last_date,
            }
        )
    return rows


def _lesson_rows(lessons: Any) -> list[dict[str, Any]]:
    absent = Count("attendances", filter=~Q(attendances__status=Attendance.Status.PRESENT))
    fields = [f for f in s.LessonSerializer().fields if str(f) != "absent_total"]
    return list(lessons.annotate(absent_total=absent).values(*fields, "absent_total"))


def _taught(request: Request, on: date | None = None) -> tuple[list[SectionInfo], list[Any]]:
    """Turmas-disciplina do professor em períodos não encerrados (na data, se informada)."""
    teacher_id = teacher_for_user(actor_id(request))
    if teacher_id is None:
        return [], []
    today = timezone.localdate()
    allocations = [a for a in teacher_allocations(teacher_id) if a.valid_from <= today]
    if on is not None:
        allocations = [a for a in allocations if a.covers(on)]
    found = section_infos({a.section_id for a in allocations})
    periods = {p: period_info(p) for p in {x.academic_period_id for x in found.values()}}
    is_open = {p for p, info in periods.items() if info and info.status != diary.CLOSED}
    return [x for x in found.values() if x.academic_period_id in is_open], allocations


class TodayView(AcademicView):
    """Turmas do professor hoje, aulas do dia e aulas passadas sem chamada (T-301)."""

    required_permission = EDIT

    @extend_schema(tags=TAG, responses={200: s.TodaySerializer}, operation_id="academic_today")
    def get(self, request: Request) -> Response:
        today = timezone.localdate()
        sections, _ = _taught(request, today)
        mine, allocations = _taught(request)
        pending = Lesson.objects.filter(
            section_id__in=[x.id for x in mine], date__lt=today, attendance_taken_at__isnull=True
        ).order_by("date")
        covered = [
            row
            for row in _lesson_rows(pending)
            if any(a.section_id == row["section_id"] and a.covers(row["date"]) for a in allocations)
        ]
        lessons = Lesson.objects.filter(section_id__in=[x.id for x in sections], date=today)
        # Turmas de onde o professor saiu entram só para identificar as aulas pendentes.
        wanted = {x.id for x in sections} | {row["section_id"] for row in covered}
        body = {
            "date": today,
            "sections": _section_rows(x for x in mine if x.id in wanted),
            "lessons": _lesson_rows(lessons.order_by("created_at")),
            "pending": covered[:PENDING_LIMIT],
        }
        return Response(s.TodaySerializer(body).data, headers=NO_STORE)


class MySectionsView(AcademicView):
    required_permission = EDIT

    @extend_schema(
        tags=TAG, responses={200: s.DiarySectionSerializer(many=True)}, operation_id="academic_my_sections"
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        return Response(s.DiarySectionSerializer(_section_rows(_taught(request)[0]), many=True).data)


class SectionListView(AcademicView):
    """Acompanhamento dos diários pela Coordenação (T-140). Sem período, traz os que estão em andamento."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", uuid.UUID, required=False),
            OpenApiParameter("academic_period_id", uuid.UUID, required=False),
            OpenApiParameter("class_group_id", uuid.UUID, required=False),
            *PAGE_PARAMS,
        ],
        responses={200: paginated_schema("DiarySectionPage", s.DiarySectionSerializer)},
        operation_id="academic_sections",
    )
    def get(self, request: Request) -> Response:
        units = [u for u, _ in active_units() if can_access_unit(request, VIEW, u)]
        if unit_id := _uuid_param(request, "unit_id"):
            units = [u for u in units if u == unit_id]
        chosen = _uuid_param(request, "academic_period_id")
        periods = [chosen] if chosen else [p.id for p in running_periods()]
        found = sections_in(units, periods, _uuid_param(request, "class_group_id"))
        return paged(self, request, found, lambda page: s.DiarySectionSerializer(_section_rows(page), many=True).data)


def _frequency_rows(section_id: uuid.UUID) -> list[dict[str, Any]]:
    members = section_members([section_id])
    counted = frequency.tallies(members)
    students = student_infos({m.student_id for m in members})
    rows = []
    for m in members:
        student = students.get(m.student_id)
        tally = counted.get(m.id, frequency.Tally())
        rows.append(
            {
                "section_enrollment_id": m.id,
                "student_name": student.name if student else "",
                "registration_number": student.registration_number if student else "",
                "is_current": m.end_date is None,
                "given_hours": tally.given,
                "absent_hours": tally.absent,
                "justified_hours": tally.justified,
                "attendance_pct": tally.attendance_pct,
            }
        )
    return sorted(rows, key=lambda r: str(r["student_name"]).casefold())


class DiaryView(DiaryBaseView):
    """Diário da turma-disciplina: aulas, etapas e frequência dos alunos (T-303)."""

    @extend_schema(tags=TAG, responses={200: s.DiarySerializer}, operation_id="academic_diary")
    def get(self, request: Request, section_id: uuid.UUID) -> Response:
        section, author = _scope(request, section_id)
        body = {
            "section": _section_rows([section])[0],
            "stages": period_stages(section.academic_period_id),
            "lessons": _lesson_rows(Lesson.objects.filter(section_id=section_id).order_by("-date", "-created_at")),
            "students": _frequency_rows(section_id),
            "can_edit": diary.is_allocated(author.teacher_id, section_id, timezone.localdate()),
            "can_override": author.can_override,
        }
        return Response(s.DiarySerializer(body).data, headers=NO_STORE)


def _lesson_detail(request: Request, lesson: Lesson) -> dict[str, Any]:
    section, author = _scope(request, lesson.section_id)
    can_edit, needs_reason, locked = diary.write_condition(section, lesson.date, author)
    members = diary.roster(section.id, lesson.date)
    students = student_infos({m.student_id for m in members})
    notes = (
        classroom_accommodations(m.student_id for m in members)
        if can_access_unit(request, ACCOMMODATION, section.unit_id)
        else {}
    )
    current = {a.section_enrollment_id: a for a in lesson.attendances.all()}
    # O motivo da falta pode citar saúde: só para quem escreve no diário.
    is_writer = author.can_override or diary.is_allocated(author.teacher_id, section.id, lesson.date)
    roster = []
    for m in members:
        student, row = students.get(m.student_id), current.get(m.id)
        roster.append(
            {
                "section_enrollment_id": m.id,
                "student_name": student.name if student else "",
                "registration_number": student.registration_number if student else "",
                "accommodations": notes.get(m.student_id, []),
                "status": row.status if row else Attendance.Status.PRESENT,
                "justification": row.justification if row and is_writer else "",
            }
        )
    body = {
        "lesson": _lesson_rows(Lesson.objects.filter(id=lesson.id))[0],
        "section": _section_rows([section])[0],
        "roster": sorted(roster, key=lambda r: str(r["student_name"]).casefold()),
        "can_edit": can_edit,
        "needs_reason": needs_reason,
        "locked_reason": locked,
    }
    return dict(s.LessonDetailSerializer(body).data)


def _lesson_input(data: dict[str, Any]) -> diary.LessonInput:
    return diary.LessonInput(data["date"], data["class_hours"], data["plan"], data["content"])


class LessonCreateView(DiaryBaseView):
    @extend_schema(
        tags=TAG, request=s.LessonWriteSerializer, responses={201: s.LessonDetailSerializer},
        operation_id="academic_lessons_create",
    )  # fmt: skip
    def post(self, request: Request, section_id: uuid.UUID) -> Response:
        section, _ = _scope(request, section_id)
        data = _valid(s.LessonWriteSerializer, request)
        lesson = diary.create_lesson(section_id, _lesson_input(data), _author(request, section, data["reason"]))
        return Response(_lesson_detail(request, lesson), status=status.HTTP_201_CREATED, headers=NO_STORE)


class LessonView(DiaryBaseView):
    @extend_schema(tags=TAG, responses={200: s.LessonDetailSerializer}, operation_id="academic_lessons_retrieve")
    def get(self, request: Request, lesson_id: uuid.UUID) -> Response:
        return Response(_lesson_detail(request, diary.get_lesson(lesson_id)), headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=s.LessonWriteSerializer, responses={200: s.LessonDetailSerializer},
        operation_id="academic_lessons_update",
    )  # fmt: skip
    def put(self, request: Request, lesson_id: uuid.UUID) -> Response:
        section, _ = _scope(request, diary.get_lesson(lesson_id).section_id)
        data = _valid(s.LessonWriteSerializer, request)
        lesson = diary.update_lesson(lesson_id, _lesson_input(data), _author(request, section, data["reason"]))
        return Response(_lesson_detail(request, lesson), headers=NO_STORE)

    @extend_schema(
        tags=TAG, parameters=[OpenApiParameter("reason", str, required=False, description="Justificativa da Direção")],
        responses={204: None}, operation_id="academic_lessons_destroy",
    )  # fmt: skip
    def delete(self, request: Request, lesson_id: uuid.UUID) -> Response:
        section, _ = _scope(request, diary.get_lesson(lesson_id).section_id)
        diary.delete_lesson(lesson_id, _author(request, section, request.query_params.get("reason", "")))
        return Response(status=status.HTTP_204_NO_CONTENT)


class AttendanceView(DiaryBaseView):
    """Chamada da aula inteira, em uma gravação (T-302)."""

    @extend_schema(
        tags=TAG, request=s.AttendanceWriteSerializer, responses={200: s.LessonDetailSerializer},
        operation_id="academic_attendance_update",
    )  # fmt: skip
    def put(self, request: Request, lesson_id: uuid.UUID) -> Response:
        section, _ = _scope(request, diary.get_lesson(lesson_id).section_id)
        data = _valid(s.AttendanceWriteSerializer, request)
        entries = [diary.AttendanceEntry(**e) for e in data["entries"]]
        lesson = diary.take_attendance(lesson_id, entries, _author(request, section, data["reason"]))
        return Response(_lesson_detail(request, lesson), headers=NO_STORE)


class AttendanceAlertListView(AcademicView):
    """Alunos que atingiram um percentual do limite de faltas (HU-ACA-006)."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("unit_id", uuid.UUID, required=False), *PAGE_PARAMS],
        responses={200: paginated_schema("AttendanceAlertPage", s.AttendanceAlertSerializer)},
        operation_id="academic_attendance_alerts",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, AttendanceAlert.objects.all(), VIEW)
        if unit_id := _uuid_param(request, "unit_id"):
            qs = qs.filter(unit_id=unit_id)
        return paged(self, request, qs.order_by("-created_at", "-threshold_pct", "id"), self._rows)

    @staticmethod
    def _rows(items: list[AttendanceAlert]) -> Any:
        students = student_infos({a.student_id for a in items})
        units = unit_names({a.unit_id for a in items})
        periods = period_names({a.academic_period_id for a in items})
        groups = class_group_names({a.class_group_id for a in items if a.class_group_id})
        rows = []
        for a in items:
            student = students.get(a.student_id)
            rows.append(
                {
                    "id": a.id,
                    "enrollment_id": a.enrollment_id,
                    "student_name": student.name if student else "",
                    "registration_number": student.registration_number if student else "",
                    "unit_name": units.get(a.unit_id, ""),
                    "class_group_name": groups.get(a.class_group_id, "") if a.class_group_id else "",
                    "period_name": periods.get(a.academic_period_id, ""),
                    "threshold_pct": a.threshold_pct,
                    "absent_hours": a.absent_hours,
                    "limit_hours": a.limit_hours,
                    "created_at": a.created_at,
                }
            )
        return s.AttendanceAlertSerializer(rows, many=True).data


class OverviewView(AcademicView):
    """Pendências acadêmicas dos períodos em andamento, para o painel de início."""

    required_permission = VIEW

    @extend_schema(tags=TAG, responses={200: s.AcademicOverviewSerializer}, operation_id="academic_overview")
    def get(self, request: Request) -> Response:
        units = {u for u, _ in active_units() if can_access_unit(request, VIEW, u)}
        return Response(s.AcademicOverviewSerializer(overview(units)).data)


class ChartsView(AcademicView):
    """Desempenho e frequência dos períodos em andamento, para os gráficos do painel de início."""

    required_permission = VIEW

    @extend_schema(tags=TAG, responses={200: s.AcademicChartsSerializer}, operation_id="academic_charts")
    def get(self, request: Request) -> Response:
        units = {u for u, _ in active_units() if can_access_unit(request, VIEW, u)}
        return Response(s.AcademicChartsSerializer(charts(units)).data)


class PortalFrequencyView(DiaryBaseView):
    """Frequência do aluno para ele e para os responsáveis sem restrição (RF-POR-002, RN-CAD-005)."""

    @extend_schema(
        tags=TAG, responses={200: s.PortalFrequencySerializer(many=True)}, operation_id="portal_frequency"
    )  # fmt: skip
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        if student_id not in {st.student_id for st in portal_students(actor_id(request), timezone.localdate())}:
            raise NotFoundError("Aluno não encontrado.", code="student_not_found")
        items = frequency.student_frequency(student_id)
        periods = period_names({i.enrollment.academic_period_id for i in items})
        groups = class_group_names({i.enrollment.class_group_id for i in items if i.enrollment.class_group_id})
        rows = [
            {
                "enrollment_id": i.enrollment.id,
                "period_name": periods.get(i.enrollment.academic_period_id, ""),
                "class_group_name": groups.get(i.enrollment.class_group_id, ""),  # type: ignore[arg-type]
                "given_hours": i.total.given,
                "absent_hours": i.total.absent,
                "attendance_pct": i.total.attendance_pct,
                "limit_hours": i.limit_hours,
                "min_attendance_pct": i.min_pct,
                "subjects": [
                    {
                        "subject_name": name,
                        "given_hours": t.given,
                        "absent_hours": t.absent,
                        "justified_hours": t.justified,
                        "attendance_pct": t.attendance_pct,
                    }
                    for name, t in i.subjects.items()
                ],
            }
            for i in items
        ]
        return Response(s.PortalFrequencySerializer(rows, many=True).data, headers=NO_STORE)
