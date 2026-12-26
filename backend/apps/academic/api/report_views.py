"""Relatórios de turma em Excel e PDF (RF-BI-002, ADR-0045)."""

from __future__ import annotations

import uuid

from django.http import HttpResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from apps.academic import reports
from apps.academic.api.result_views import STAGE_PARAM, _group
from apps.academic.api.views import TAG, VIEW, AcademicView, _uuid_param
from apps.access.interfaces import common_units
from apps.audit.interfaces import export_report
from apps.core.api.reports import FILE_FORMAT, REPORT_FILE, ReportPeriodSerializer
from apps.core.tabular import parse_format
from apps.curriculum.interfaces import ClassGroupInfo, report_periods
from apps.institution.interfaces import active_units

EXPORT = "academic.report.export"
STAGE = OpenApiParameter(
    STAGE_PARAM.name, uuid.UUID, required=False, description="Notas desta etapa; padrão: resultado final"
)


def _exportable(request: Request, class_group_id: uuid.UUID) -> ClassGroupInfo:
    _group(request, class_group_id, VIEW)
    return _group(request, class_group_id, EXPORT)


class ReportOptionsView(AcademicView):
    """Períodos, turmas e etapas que o ator pode exportar."""

    required_permission = EXPORT

    @extend_schema(
        tags=TAG, responses={200: ReportPeriodSerializer(many=True)}, operation_id="academic_reports_options"
    )
    def get(self, request: Request) -> Response:
        allowed = common_units(request, EXPORT, VIEW)
        periods = report_periods(u for u, _ in active_units() if allowed is None or u in allowed)
        return Response(ReportPeriodSerializer(periods, many=True).data)


class FrequencyReportView(AcademicView):
    required_permission = EXPORT

    @extend_schema(tags=TAG, parameters=[FILE_FORMAT], responses=REPORT_FILE, operation_id="academic_reports_frequency")
    def get(self, request: Request, class_group_id: uuid.UUID) -> HttpResponse:
        fmt = parse_format(request.query_params.get("file_format"))
        group = _exportable(request, class_group_id)
        return export_report(
            request, reports.frequency_report(group), fmt, entity_type="academic.Attendance", unit_id=group.unit_id,
            filters={"class_group_id": group.id},
        )  # fmt: skip


class GradesReportView(AcademicView):
    """Ata de notas da etapa ou, sem etapa, ata de resultados finais."""

    required_permission = EXPORT

    @extend_schema(
        tags=TAG, parameters=[STAGE, FILE_FORMAT], responses=REPORT_FILE, operation_id="academic_reports_grades"
    )
    def get(self, request: Request, class_group_id: uuid.UUID) -> HttpResponse:
        fmt = parse_format(request.query_params.get("file_format"))
        group = _exportable(request, class_group_id)
        stage_id = _uuid_param(request, "stage_id")
        report = reports.stage_grades_report(group, stage_id) if stage_id else reports.final_results_report(group)
        return export_report(
            request, report, fmt, entity_type="academic.ClassResult", unit_id=group.unit_id,
            filters={"class_group_id": group.id, "stage_id": stage_id},
        )  # fmt: skip
