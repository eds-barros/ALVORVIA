"""API do calendário de provas: gestão em ``/exams/`` e leitura no portal (RF-ACA-019, RF-POR-002)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from apps.academic import diary, exams
from apps.academic.api import exam_serializers as s
from apps.academic.api.views import (
    EDIT,
    NO_STORE,
    TAG,
    VIEW,
    AcademicView,
    DiaryBaseView,
    _uuid_param,
    _valid,
)
from apps.academic.models import Exam
from apps.access.interfaces import can_access_unit, request_access, scope_queryset
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import SectionInfo, section_infos, sections_in
from apps.institution.interfaces import period_info, period_names, unit_names
from apps.people.interfaces import portal_students

MANAGE = "academic.exam.manage"
READERS = (MANAGE, VIEW, EDIT)
MAX_EXAMS = 2000


def _date_param(request: Request, name: str) -> date | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise DomainError("Parâmetro inválido.", code="validation_error", errors={name: ["Data inválida."]}) from None


def _visible(request: Request) -> QuerySet[Exam]:
    """Equipe da escola, nas unidades do perfil; rascunho só para quem monta o calendário."""
    access = request_access(request)
    if not any(access.has(p) for p in READERS):
        raise PermissionDeniedError("Você não tem permissão para esta operação.", code="permission_denied")
    everything = scope_queryset(request, Exam.objects.all(), MANAGE)
    published = Exam.objects.filter(is_published=True)
    for permission in (VIEW, EDIT):
        everything = everything | scope_queryset(request, published, permission)
    return everything


def _rows(items: Iterable[Exam]) -> list[dict[str, Any]]:
    found = list(items)
    sections = section_infos({x.section_id for x in found})
    units = unit_names({x.unit_id for x in found})
    return [
        {
            "id": x.id, "section_id": x.section_id, "class_group_id": x.class_group_id, "unit_id": x.unit_id,
            "unit_name": units.get(x.unit_id, ""), "class_group_name": sections[x.section_id].class_group_name,
            "subject_name": sections[x.section_id].subject_name, "name": x.name, "date": x.date,
            "start_time": x.start_time, "content": x.content, "is_published": x.is_published,
        }
        for x in found
        if x.section_id in sections  # turma-disciplina cancelada sai do calendário
    ]  # fmt: skip


def _manageable(request: Request, unit_id: uuid.UUID) -> None:
    if not can_access_unit(request, MANAGE, unit_id):
        raise PermissionDeniedError("Você não tem acesso a esta turma.", code="class_group_out_of_scope")


class ExamListView(AcademicView):
    permission_map = {"POST": MANAGE}

    def get_permissions(self) -> list[Any]:
        # A leitura aceita qualquer uma das três permissões, conferidas em ``_visible``.
        return [p() for p in (DiaryBaseView if self.request.method == "GET" else AcademicView).permission_classes]

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", uuid.UUID),
            OpenApiParameter("class_group_id", uuid.UUID),
            OpenApiParameter("date_from", date),
            OpenApiParameter("date_to", date),
        ],
        responses={200: s.ExamSerializer(many=True)},
        operation_id="academic_exams_list",
    )
    def get(self, request: Request) -> Response:
        qs = _visible(request)
        for name in ("unit_id", "class_group_id"):
            if value := _uuid_param(request, name):
                qs = qs.filter(**{name: value})
        if start := _date_param(request, "date_from"):
            qs = qs.filter(date__gte=start)
        if end := _date_param(request, "date_to"):
            qs = qs.filter(date__lte=end)
        return Response(s.ExamSerializer(_rows(qs[:MAX_EXAMS]), many=True).data)

    @extend_schema(
        tags=TAG, request=s.ExamBatchWriteSerializer, responses={201: s.ExamSerializer(many=True)},
        operation_id="academic_exams_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.ExamBatchWriteSerializer, request)
        rows = []
        for item in data["items"]:
            section = diary.get_section(item["section_id"])
            _manageable(request, section.unit_id)
            rows.append(
                (section, exams.ExamInput(
                    data["name"], item["date"], item["start_time"], item["content"], data["is_published"]
                ))
            )  # fmt: skip
        created = exams.create_exams(rows)
        return Response(s.ExamSerializer(_rows(created), many=True).data, status=status.HTTP_201_CREATED)


class ExamView(AcademicView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.ScheduledExamWriteSerializer, responses={200: s.ExamSerializer},
        operation_id="academic_exams_update",
    )  # fmt: skip
    def put(self, request: Request, exam_id: uuid.UUID) -> Response:
        _manageable(request, exams.get_exam(exam_id).unit_id)
        item = exams.update_exam(exam_id, exams.ExamInput(**_valid(s.ScheduledExamWriteSerializer, request)))
        return Response(s.ExamSerializer(_rows([item])[0]).data)

    @extend_schema(tags=TAG, responses={204: None}, operation_id="academic_exams_destroy")
    def delete(self, request: Request, exam_id: uuid.UUID) -> Response:
        _manageable(request, exams.get_exam(exam_id).unit_id)
        exams.delete_exam(exam_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ExamPublishView(AcademicView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.ExamPublishSerializer, responses={200: s.ExamPublishedSerializer},
        operation_id="academic_exams_publish",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        ids = _valid(s.ExamPublishSerializer, request)["ids"]
        allowed = scope_queryset(request, Exam.objects.filter(id__in=ids), MANAGE)
        published = exams.publish_exams(list(allowed.values_list("id", flat=True)))
        return Response({"published": published})


class ExamOptionsView(AcademicView):
    """Turmas e disciplinas dos períodos não encerrados, para marcar provas."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG, responses={200: s.ExamClassOptionSerializer(many=True)}, operation_id="academic_exam_options"
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        units = request_access(request).units_for(MANAGE)
        sections = sections_in(None if units is None else list(units))
        periods = {p: period_info(p) for p in {x.academic_period_id for x in sections}}
        groups: dict[uuid.UUID, list[SectionInfo]] = {}
        for x in sections:
            period = periods[x.academic_period_id]
            if period and period.status != diary.CLOSED:
                groups.setdefault(x.class_group_id or x.id, []).append(x)
        unit = unit_names({x.unit_id for x in sections})
        names = period_names(periods)
        rows = [
            {
                "id": key, "name": items[0].class_group_name or f"{items[0].subject_name} ({items[0].code})",
                "unit_id": items[0].unit_id, "unit_name": unit.get(items[0].unit_id, ""),
                "period_name": names.get(items[0].academic_period_id, ""),
                "is_class_group": items[0].class_group_id is not None, "sections": items,
            }
            for key, items in groups.items()
        ]  # fmt: skip
        return Response(s.ExamClassOptionSerializer(sorted(rows, key=lambda r: str(r["name"])), many=True).data)


class PortalExamsView(DiaryBaseView):
    """Provas publicadas do aluno, para ele e para os responsáveis sem restrição (RN-CAD-005)."""

    @extend_schema(tags=TAG, responses={200: s.PortalExamSerializer(many=True)}, operation_id="portal_exams")
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        if student_id not in {x.student_id for x in portal_students(actor_id(request), timezone.localdate())}:
            raise NotFoundError("Aluno não encontrado.", code="student_not_found")
        rows = _rows(exams.student_exams(student_id))
        return Response(s.PortalExamSerializer(rows, many=True).data, headers=NO_STORE)
