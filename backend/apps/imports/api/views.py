"""API da importação: ``/api/v1/imports/`` (HU-IMP-001; ADR-0031).

Autorização: ``imports.job.manage`` (Administrador e Secretaria, A VALIDAR) e o módulo ``imports``
contratado (RF-PLT-004). Lotes são do tenant, sem escopo por unidade: a planilha pode trazer
alunos de várias unidades.
"""

from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import quote

from django.http import HttpResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, ModuleEnabled
from apps.audit.interfaces import AuditAction, record
from apps.core.api.request import actor_id
from apps.imports import services
from apps.imports.api import serializers as s
from apps.imports.models import ImportJob, ImportRow
from apps.imports.spreadsheet import COLUMN_NAMES, build_csv, build_xlsx, template

TAG = ["imports"]
MANAGE = "imports.job.manage"
PAGE_SIZE = 100
LIST_LIMIT = 100
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FORMAT = OpenApiParameter("file_format", str, enum=["xlsx", "csv"], required=False, description="Padrão: xlsx")


class ImportsView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
    required_module = "imports"
    required_permission = MANAGE


def _file(data: bytes, name: str, fmt: str) -> HttpResponse:
    content_type = "text/csv; charset=utf-8" if fmt == "csv" else XLSX
    response = HttpResponse(data, content_type=content_type)
    response["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(name)}"
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _format(request: Request) -> str:
    return "csv" if request.query_params.get("file_format") == "csv" else "xlsx"


def _job(job: ImportJob) -> dict[str, Any]:
    return dict(s.ImportJobSerializer(job).data)


def _preview(row: ImportRow) -> dict[str, Any] | None:
    student = (row.normalized or {}).get("student")
    if not student:
        return None
    return {
        "student_name": student.get("full_name", ""),
        "birth_date": student.get("birth_date"),
        "unit_code": (row.raw or {}).get("unidade_codigo", ""),
        "guardians": [g.get("full_name", "") for g in row.normalized.get("guardians", [])],
    }


class TemplateView(ImportsView):
    @extend_schema(tags=TAG, parameters=[FORMAT], responses={200: bytes}, operation_id="imports_template")
    def get(self, request: Request) -> HttpResponse:
        fmt = _format(request)
        return _file(template(fmt), f"modelo_importacao_alunos.{fmt}", fmt)


class JobListView(ImportsView):
    @extend_schema(tags=TAG, responses={200: s.ImportJobSerializer(many=True)}, operation_id="imports_jobs_list")
    def get(self, request: Request) -> Response:
        return Response([_job(j) for j in ImportJob.objects.all()[:LIST_LIMIT]])

    @extend_schema(
        tags=TAG,
        request={"multipart/form-data": s.JobUploadSerializer},
        responses={201: s.ImportJobSerializer},
        operation_id="imports_jobs_create",
    )
    def post(self, request: Request) -> Response:
        data = s.JobUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        upload = data.validated_data["file"]
        job = services.create_job(
            services.Upload(name=upload.name or "planilha", data=upload.read()),
            data.validated_data["source_system"],
        )
        return Response(_job(job), status=status.HTTP_201_CREATED)


class JobDetailView(ImportsView):
    @extend_schema(tags=TAG, responses={200: s.ImportJobSerializer}, operation_id="imports_jobs_retrieve")
    def get(self, request: Request, job_id: uuid.UUID) -> Response:
        return Response(_job(services.get_job(job_id)))


class JobRowsView(ImportsView):
    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("status", str, enum=list(ImportRow.Status.values), required=False),
            OpenApiParameter("page", int, required=False),
        ],
        responses={200: s.ImportRowPageSerializer},
        operation_id="imports_jobs_rows",
    )
    def get(self, request: Request, job_id: uuid.UUID) -> Response:
        job = services.get_job(job_id)
        rows = ImportRow.objects.filter(job=job)
        wanted = request.query_params.get("status")
        if wanted in ImportRow.Status.values:
            rows = rows.filter(status=wanted)
        try:
            page = max(1, int(request.query_params.get("page", "1")))
        except ValueError:
            page = 1
        chunk = rows.order_by("row_number")[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]
        results = [
            {"row_number": r.row_number, "status": r.status, "issues": r.issues, "preview": _preview(r)} for r in chunk
        ]
        return Response({"count": rows.count(), "results": results})


class JobRejectionsView(ImportsView):
    @extend_schema(tags=TAG, parameters=[FORMAT], responses={200: bytes}, operation_id="imports_jobs_rejections")
    def get(self, request: Request, job_id: uuid.UUID) -> HttpResponse:
        job = services.get_job(job_id)
        fmt = _format(request)
        rows = ImportRow.objects.filter(
            job=job, status__in=[ImportRow.Status.INVALID, ImportRow.Status.FAILED]
        ).order_by("row_number")
        header = ["linha", "problemas", *COLUMN_NAMES]
        body = [
            [
                str(r.row_number),
                " | ".join(f"{i['field'] or 'linha'}: {i['message']}" for i in r.issues if i["severity"] == "error"),
                *[(r.raw or {}).get(name, "") for name in COLUMN_NAMES],
            ]
            for r in rows
        ]
        record(AuditAction.EXPORT, entity_type=ImportJob._meta.label, entity_id=job.id, reason="import_rejections")
        data = build_csv(header, body) if fmt == "csv" else build_xlsx(header, body)
        return _file(data, f"rejeitadas_{job.file_name.rsplit('.', 1)[0]}.{fmt}", fmt)


class JobConfirmView(ImportsView):
    @extend_schema(tags=TAG, request=None, responses={202: s.ImportJobSerializer}, operation_id="imports_jobs_confirm")
    def post(self, request: Request, job_id: uuid.UUID) -> Response:
        services.confirm(job_id, actor_id(request))
        return Response(_job(services.get_job(job_id)), status=status.HTTP_202_ACCEPTED)


class JobCancelView(ImportsView):
    @extend_schema(tags=TAG, request=None, responses={200: s.ImportJobSerializer}, operation_id="imports_jobs_cancel")
    def post(self, request: Request, job_id: uuid.UUID) -> Response:
        return Response(_job(services.cancel(job_id)))
