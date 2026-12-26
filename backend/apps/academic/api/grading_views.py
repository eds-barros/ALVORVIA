"""API de avaliação: sistemas, notas, fechamento e reabertura (HU-ACA-002, HU-ACA-003, RF-ACA-002)."""

from __future__ import annotations

import uuid
from typing import Any

from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from apps.academic import calc, diary, grading, schemes
from apps.academic.api import grading_serializers as s
from apps.academic.api.views import (
    NO_STORE,
    TAG,
    VIEW,
    AcademicView,
    DiaryBaseView,
    _author,
    _scope,
    _section_rows,
    _uuid_param,
    _valid,
)
from apps.academic.models import DiaryClosure, GradingScheme
from apps.access.interfaces import can_access_unit
from apps.core.api.pagination import PAGE_PARAMS, paged
from apps.core.exceptions import NotFoundError
from apps.curriculum.interfaces import SectionInfo, curriculum_options, sections_in
from apps.institution.interfaces import StageInfo, active_units, period_stages, running_periods
from apps.people.interfaces import student_infos

MANAGE = "academic.grading.manage"
CLOSED = DiaryClosure.Status.CLOSED


# --------------------------------------------------------------------------- sistemas de avaliação


def _scheme_row(x: GradingScheme) -> dict[str, Any]:
    row = {f: getattr(x, f) for f in ("id", *schemes.FIELDS)}
    return {
        **row, "weights": x.weights.all(), "concepts": x.concepts.all(), "assignments": x.assignments.all(),
        "is_used": schemes.is_used(x), "is_final_locked": x.final_results.exists(),
    }  # fmt: skip


class GradingAdminView(AcademicView):
    required_permission = MANAGE


class SchemeListView(GradingAdminView):
    @extend_schema(tags=TAG, responses={200: s.SchemeSerializer(many=True)}, operation_id="grading_schemes_list")
    def get(self, request: Request) -> Response:
        rows = GradingScheme.objects.prefetch_related("weights", "concepts", "assignments").order_by("name")
        return Response(s.SchemeSerializer([_scheme_row(x) for x in rows], many=True).data)

    @extend_schema(
        tags=TAG, request=s.SchemeWriteSerializer, responses={201: s.SchemeSerializer},
        operation_id="grading_schemes_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        scheme = schemes.save_scheme(schemes.SchemeInput(**_valid(s.SchemeWriteSerializer, request)))
        return Response(s.SchemeSerializer(_scheme_row(scheme)).data, status=status.HTTP_201_CREATED)


class SchemeView(GradingAdminView):
    @extend_schema(tags=TAG, responses={200: s.SchemeSerializer}, operation_id="grading_schemes_retrieve")
    def get(self, request: Request, scheme_id: uuid.UUID) -> Response:
        return Response(s.SchemeSerializer(_scheme_row(schemes.get_scheme(scheme_id))).data)

    @extend_schema(
        tags=TAG, request=s.SchemeWriteSerializer, responses={200: s.SchemeSerializer},
        operation_id="grading_schemes_update",
    )  # fmt: skip
    def put(self, request: Request, scheme_id: uuid.UUID) -> Response:
        scheme = schemes.save_scheme(schemes.SchemeInput(**_valid(s.SchemeWriteSerializer, request)), scheme_id)
        return Response(s.SchemeSerializer(_scheme_row(scheme)).data)

    @extend_schema(tags=TAG, responses={204: None}, operation_id="grading_schemes_destroy")
    def delete(self, request: Request, scheme_id: uuid.UUID) -> Response:
        schemes.delete_scheme(scheme_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SchemeOptionsView(GradingAdminView):
    @extend_schema(
        tags=TAG, responses={200: s.CurriculumOptionSerializer(many=True)}, operation_id="grading_scheme_options"
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        rows = [
            {"id": c.id, "label": c.label, "levels": [{"id": i, "name": n} for i, n in c.levels]}
            for c in curriculum_options()
        ]
        return Response(s.CurriculumOptionSerializer(rows, many=True).data)


class SchemeSimulationView(GradingAdminView):
    """Testa as regras com notas fictícias, sem gravar (T-171)."""

    @extend_schema(
        tags=TAG, request=s.SimulationRequestSerializer, responses={200: s.SimulationSerializer},
        operation_id="grading_schemes_simulate",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.SimulationRequestSerializer, request)
        scheme = schemes.SchemeInput(**data["scheme"])
        schemes.validate(scheme)
        rules = schemes.input_rules(scheme)
        results = {}
        for seq, x in enumerate(data["stages"], start=1):
            value = calc.with_recovery(rules, calc.round_grade(x["average"], rules), x["recovery"])
            if value is not None:
                results[seq] = value
        year = calc.year_average(rules, results)
        body = {
            "stages": [{"result": v, "is_passing": v >= scheme.passing_grade} for v in results.values()],
            "year_average": year,
            "is_passing": year is not None and year >= scheme.final_passing_grade,
        }
        return Response(s.SimulationSerializer(body).data)


# --------------------------------------------------------------------------- notas e fechamento


def _stage(request: Request, section: SectionInfo) -> StageInfo:
    if stage_id := _uuid_param(request, "stage_id"):
        return grading.get_stage(section, stage_id)
    stages = [x for x in period_stages(section.academic_period_id) if not x.is_final_assessment]
    found = grading.default_stages([section]).get(section.id) or next(iter(stages), None)
    today = timezone.localdate()
    if found and found.entry_deadline < today:
        # Etapa vencida não aceita lançamento do professor: abre a que está em andamento, se houver.
        found = next((x for x in stages if x.start_date <= today <= x.entry_deadline), found)
    if found is None:
        raise NotFoundError("O período letivo ainda não tem etapas.", code="stage_not_found")
    return found


def _sheet_body(request: Request, section: SectionInfo, stage: StageInfo) -> dict[str, Any]:
    _, author = _scope(request, section.id)
    data = grading.sheet(section, stage)
    can_edit, needs_reason, locked = diary.stage_condition(section, stage, author)
    # O parecer pode citar saúde: só para quem escreve no diário.
    is_writer = author.can_override or diary.is_allocated(author.teacher_id, section.id, diary.stage_reference(stage))
    students = student_infos({r.member.student_id for r in data.rows})
    hours = grading.hours_of([r.member.id for r in data.rows], stage)
    rows = []
    for r in data.rows:
        student = students.get(r.member.student_id)
        rows.append(
            {
                "section_enrollment_id": r.member.id,
                "student_name": student.name if student else "",
                "registration_number": student.registration_number if student else "",
                "is_current": r.is_required,
                "scores": [
                    {"assessment_id": a.id, "value": x.value, "is_exempt": x.is_exempt}
                    for a in data.assessments
                    if (x := r.scores.get(a.id))
                ],
                "absent_hours": hours.get(r.member.id, (0, 0))[1],
                "average": r.average,
                "final_average": r.final_average,
                "is_below": r.is_below,
                "concept": r.concept,
                "report": r.report if is_writer else "",
                "has_report": bool(r.report),
            }
        )
    scheme = data.scheme
    body = {
        "section": _section_rows([section])[0],
        "stages": [x for x in period_stages(section.academic_period_id) if not x.is_final_assessment],
        "stage": stage,
        "status": data.status,
        "scheme": scheme
        and {
            "name": scheme.name, "kind": scheme.kind, "max_value": scheme.max_value,
            "passing_grade": scheme.passing_grade, "stage_formula": scheme.stage_formula,
            "recovery_policy": scheme.recovery_policy, "concepts": scheme.concepts.all(),
        },
        "is_graded": section.assessment_type != "none",
        "has_final_recovery": scheme is not None
        and scheme.final_recovery_policy != "none"
        and any(x.is_final_assessment for x in period_stages(section.academic_period_id)),
        "assessments": data.assessments,
        "rows": sorted(rows, key=lambda x: str(x["student_name"]).casefold()),
        "pending": data.pending,
        "can_edit": can_edit,
        "needs_reason": needs_reason,
        "can_reopen": author.can_override and data.status == CLOSED and not stage.is_closed,
        "locked_reason": locked,
    }  # fmt: skip
    return dict(s.GradeSheetSerializer(body).data)


class GradeSheetView(DiaryBaseView):
    """Grade de notas da etapa, com as médias calculadas (T-304)."""

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("stage_id", uuid.UUID, required=False, description="Padrão: etapa em aberto")],
        responses={200: s.GradeSheetSerializer}, operation_id="academic_grades_retrieve",
    )  # fmt: skip
    def get(self, request: Request, section_id: uuid.UUID) -> Response:
        section, _ = _scope(request, section_id)
        return Response(_sheet_body(request, section, _stage(request, section)), headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=s.GradesWriteSerializer, responses={200: s.GradeSheetSerializer},
        operation_id="academic_grades_update",
    )  # fmt: skip
    def put(self, request: Request, section_id: uuid.UUID) -> Response:
        section, _ = _scope(request, section_id)
        data = _valid(s.GradesWriteSerializer, request)
        stage = grading.get_stage(section, data["stage_id"])
        grading.save_grades(
            section, stage, [grading.ScoreEntry(**x) for x in data["scores"]],
            [grading.RecordEntry(**x) for x in data["records"]], _author(request, section, data["reason"]),
        )  # fmt: skip
        return Response(_sheet_body(request, section, stage), headers=NO_STORE)


def _assessment_input(data: dict[str, Any]) -> grading.AssessmentInput:
    return grading.AssessmentInput(data["name"], data["weight"], data["max_score"], data["date"], data["kind"])


class AssessmentCreateView(DiaryBaseView):
    @extend_schema(
        tags=TAG, request=s.AssessmentWriteSerializer, responses={201: s.GradeSheetSerializer},
        operation_id="academic_assessments_create",
    )  # fmt: skip
    def post(self, request: Request, section_id: uuid.UUID) -> Response:
        section, _ = _scope(request, section_id)
        data = _valid(s.AssessmentWriteSerializer, request)
        stage = grading.get_stage(section, data["stage_id"])
        grading.save_assessment(section, stage, _assessment_input(data), _author(request, section, data["reason"]))
        return Response(_sheet_body(request, section, stage), status=status.HTTP_201_CREATED, headers=NO_STORE)


class AssessmentView(DiaryBaseView):
    @extend_schema(
        tags=TAG, request=s.AssessmentWriteSerializer, responses={200: s.GradeSheetSerializer},
        operation_id="academic_assessments_update",
    )  # fmt: skip
    def put(self, request: Request, assessment_id: uuid.UUID) -> Response:
        item = grading.get_assessment(assessment_id)
        section, _ = _scope(request, item.section_id)
        data = _valid(s.AssessmentWriteSerializer, request)
        stage = grading.get_stage(section, item.grading_period_id)
        author = _author(request, section, data["reason"])
        grading.save_assessment(section, stage, _assessment_input(data), author, item)
        return Response(_sheet_body(request, section, stage), headers=NO_STORE)

    @extend_schema(
        tags=TAG, parameters=[OpenApiParameter("reason", str, required=False, description="Justificativa da Direção")],
        responses={204: None}, operation_id="academic_assessments_destroy",
    )  # fmt: skip
    def delete(self, request: Request, assessment_id: uuid.UUID) -> Response:
        item = grading.get_assessment(assessment_id)
        section, _ = _scope(request, item.section_id)
        stage = grading.get_stage(section, item.grading_period_id)
        author = _author(request, section, request.query_params.get("reason", ""))
        grading.delete_assessment(section, stage, item, author)
        return Response(status=status.HTTP_204_NO_CONTENT)


class StageClosingView(DiaryBaseView):
    """Fecha o diário da etapa (T-305)."""

    @extend_schema(
        tags=TAG, request=s.StageActionSerializer, responses={200: s.GradeSheetSerializer},
        operation_id="academic_stage_close",
    )  # fmt: skip
    def post(self, request: Request, section_id: uuid.UUID) -> Response:
        section, _ = _scope(request, section_id)
        data = _valid(s.StageActionSerializer, request)
        stage = grading.get_stage(section, data["stage_id"])
        grading.close_stage(section, stage, _author(request, section, data["reason"]))
        return Response(_sheet_body(request, section, stage), headers=NO_STORE)


class StageReopeningView(DiaryBaseView):
    """Reabre o diário da etapa, com justificativa (RF-ACA-002)."""

    @extend_schema(
        tags=TAG, request=s.StageActionSerializer, responses={200: s.GradeSheetSerializer},
        operation_id="academic_stage_reopen",
    )  # fmt: skip
    def post(self, request: Request, section_id: uuid.UUID) -> Response:
        section, _ = _scope(request, section_id)
        data = _valid(s.StageActionSerializer, request)
        stage = grading.get_stage(section, data["stage_id"])
        grading.reopen_stage(section, stage, _author(request, section, data["reason"]))
        return Response(_sheet_body(request, section, stage), headers=NO_STORE)


class ClosingListView(AcademicView):
    """Acompanhamento do fechamento por turma (T-140), nos períodos em andamento."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", uuid.UUID, required=False),
            OpenApiParameter("sequence", int, required=False, description="Ordem da etapa; padrão: a em aberto"),
            OpenApiParameter("only_open", bool, required=False, description="Só os diários não fechados"),
            *PAGE_PARAMS,
        ],
        responses={200: s.ClosingPageSerializer},
        operation_id="academic_closings",
    )
    def get(self, request: Request) -> Response:
        units = [u for u, _ in active_units() if can_access_unit(request, VIEW, u)]
        if unit_id := _uuid_param(request, "unit_id"):
            units = [u for u in units if u == unit_id]
        sections = sections_in(units, [p.id for p in running_periods()])
        raw = request.query_params.get("sequence", "")
        if raw.isdigit():
            by_period = {
                p: next((x for x in period_stages(p) if x.sequence == int(raw) and not x.is_final_assessment), None)
                for p in {x.academic_period_id for x in sections}
            }
            stages = {x.id: st for x in sections if (st := by_period[x.academic_period_id])}
        else:
            stages = grading.default_stages(sections)
        sections = [x for x in sections if x.id in stages]
        closed = grading.closed_sections(stages)
        listed = sections
        if request.query_params.get("only_open") in {"true", "1"}:
            listed = [x for x in sections if x.id not in closed]
        return paged(
            self, request, listed, lambda page: self._rows(page, stages),
            closed_total=len(closed), sections_total=len(sections),
        )  # fmt: skip

    @staticmethod
    def _rows(sections: list[SectionInfo], stages: dict[uuid.UUID, StageInfo]) -> Any:
        found = grading.sheets(sections, stages)
        rows = {r["id"]: r for r in _section_rows([x.section for x in found])}
        today = timezone.localdate()
        body = [
            {
                "section": rows[x.section.id], "stage": x.stage, "status": x.status, "pending": x.pending,
                "is_overdue": x.status != CLOSED and today > x.stage.entry_deadline,
            }
            for x in found
        ]  # fmt: skip
        return s.ClosingRowSerializer(body, many=True).data
