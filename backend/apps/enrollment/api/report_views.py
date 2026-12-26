"""Relatório da lista de alunos (RF-BI-002, ADR-0045)."""

from __future__ import annotations

import uuid
from typing import Any

from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access.interfaces import common_units
from apps.audit.interfaces import export_report
from apps.core.api.reports import FILE_FORMAT, REPORT_FILE, ReportPeriodSerializer
from apps.core.exceptions import DomainError, NotFoundError
from apps.core.tabular import Column, TableReport, ensure_exportable, parse_format
from apps.curriculum.interfaces import class_group_infos, report_periods
from apps.enrollment.api.views import TAG, VIEW, EnrollmentView, _uuid_param
from apps.enrollment.models import Enrollment
from apps.institution.interfaces import active_units, period_info, unit_names
from apps.people.interfaces import student_infos

EXPORT = "enrollment.report.export"
ALL = "all"
STATUSES = (*Enrollment.Status.values, ALL)
COLUMNS = (
    Column("Turma", width=2.2), Column("RA", width=2), Column("Aluno", width=6), Column("Nascimento", "date", 2),
    Column("Série", width=2.4), Column("Turno", width=1.8), Column("Matrícula em", "date", 2),
    Column("Situação", width=2),
)  # fmt: skip


class ReportOptionsView(EnrollmentView):
    """Períodos e turmas que o ator pode exportar."""

    required_permission = EXPORT

    @extend_schema(
        tags=TAG, responses={200: ReportPeriodSerializer(many=True)}, operation_id="enrollment_reports_options"
    )
    def get(self, request: Request) -> Response:
        allowed = common_units(request, EXPORT, VIEW)
        periods = report_periods(u for u, _ in active_units() if allowed is None or u in allowed)
        return Response(ReportPeriodSerializer(periods, many=True).data)


class StudentListReportView(EnrollmentView):
    """Alunos matriculados no período, por turma. Não traz documentos, contatos nem dados de saúde."""

    required_permission = EXPORT

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("academic_period_id", uuid.UUID, required=True),
            OpenApiParameter("class_group_id", uuid.UUID, required=False),
            OpenApiParameter("status", str, required=False, enum=STATUSES, description="Padrão: active"),
            FILE_FORMAT,
        ],
        responses=REPORT_FILE,
        operation_id="enrollment_reports_students",
    )
    def get(self, request: Request) -> HttpResponse:
        fmt = parse_format(request.query_params.get("file_format"))
        units = common_units(request, EXPORT, VIEW)
        period_id, group_id = _uuid_param(request, "academic_period_id"), _uuid_param(request, "class_group_id")
        state = request.query_params.get("status") or Enrollment.Status.ACTIVE.value
        if state not in STATUSES:
            raise _invalid("status", "Situação inválida.")
        if period_id is None:
            raise _invalid("academic_period_id", "Informe o período letivo.")
        period = period_info(period_id)
        if period is None or (units is not None and period.unit_id not in units):
            raise NotFoundError("Período letivo não encontrado.", code="period_not_found")
        qs = Enrollment.objects.filter(academic_period_id=period.id, unit_id=period.unit_id)
        if group_id:
            qs = qs.filter(class_group_id=group_id)
        if state != ALL:
            qs = qs.filter(status=state)
        ensure_exportable(qs.count(), fmt)
        items = list(qs)
        groups = class_group_infos({e.class_group_id for e in items if e.class_group_id})
        students = student_infos({e.student_id for e in items})
        rows: list[list[Any]] = []
        for e in items:
            student, group = students.get(e.student_id), groups.get(e.class_group_id) if e.class_group_id else None
            rows.append(
                [
                    group.name if group else None, student.registration_number if student else None,
                    student.name if student else None, student.birth_date if student else None,
                    group.level_name if group else None, group.shift_label if group else None,
                    timezone.localdate(e.confirmed_at) if e.confirmed_at else None, e.get_status_display(),
                ]
            )  # fmt: skip
        rows.sort(key=lambda r: (str(r[0] or "").casefold(), str(r[2] or "").casefold()))
        filters = [("Unidade", unit_names([period.unit_id]).get(period.unit_id, "")), ("Período", period.name)]
        if group_id:
            filters.append(("Turma", str(rows[0][0])))
        filters.append(("Situação", "Todas" if state == ALL else str(Enrollment.Status(state).label)))
        return export_report(
            request,
            TableReport("Lista de alunos", COLUMNS, rows, filters, notes=[f"Total de alunos: {len(rows)}."]),
            fmt,
            entity_type="enrollment.Enrollment",
            unit_id=period.unit_id,
            filters={"academic_period_id": period.id, "class_group_id": group_id, "status": state},
        )


def _invalid(name: str, message: str) -> DomainError:
    return DomainError("Parâmetro inválido.", code="validation_error", errors={name: [message]})
