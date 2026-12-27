"""API da importação: ``/api/v1/imports/`` (HU-IMP-001; ADR-0031).

Autorização: ``imports.job.manage`` para cadastros e ``imports.balance.manage`` para saldos (A VALIDAR),
``imports.enrollment.manage`` para matrículas em vigor, e o módulo ``imports`` contratado
(RF-PLT-004). Lotes de cadastro são do tenant, sem escopo por unidade: a planilha pode trazer alunos
de várias unidades. Nos saldos e nas matrículas, só entram alunos das unidades do ator.
"""

from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import quote

from django.db.models import QuerySet
from django.http import HttpResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, ModuleEnabled, request_access
from apps.audit.interfaces import AuditAction, record
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.imports import services
from apps.imports.api import serializers as s
from apps.imports.models import ImportJob, ImportRow
from apps.imports.spreadsheet import COLUMNS_BY_KIND, build_csv, build_xlsx, template
from apps.platform.interfaces import is_module_enabled

TAG = ["imports"]
MANAGE = "imports.job.manage"
BALANCES = "imports.balance.manage"
ENROLLMENTS = "imports.enrollment.manage"
PERMISSION_BY_KIND = {
    ImportJob.Kind.STUDENTS.value: MANAGE,
    ImportJob.Kind.BALANCES.value: BALANCES,
    ImportJob.Kind.ENROLLMENTS.value: ENROLLMENTS,
}
#: Módulo que recebe o lote, além de ``imports``.
MODULE_BY_KIND = {ImportJob.Kind.BALANCES.value: "finance", ImportJob.Kind.ENROLLMENTS.value: "enrollment"}
FILE_NAMES = {
    ImportJob.Kind.STUDENTS.value: "alunos",
    ImportJob.Kind.BALANCES.value: "saldos",
    ImportJob.Kind.ENROLLMENTS.value: "matriculas",
}
PAGE_SIZE = 100
LIST_LIMIT = 100
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
KIND = OpenApiParameter("kind", str, enum=ImportJob.Kind.values, required=False, description="Padrão: alunos")
FORMAT = OpenApiParameter("file_format", str, enum=["xlsx", "csv"], required=False, description="Padrão: xlsx")


class ImportsView(APIView):
    """A permissão depende do tipo do lote."""

    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "imports"

    def check_kind(self, request: Request, kind: str) -> str:
        """Nega (e audita) quem não pode importar este tipo de lote."""
        if kind not in PERMISSION_BY_KIND:
            raise DomainError("Tipo inválido.", code="validation_error", errors={"kind": ["Tipo inválido."]})
        self.required_permission = PERMISSION_BY_KIND[kind]
        HasPermission().has_permission(request, self)
        module = MODULE_BY_KIND.get(kind)
        if module and not is_module_enabled(request.tenant, module):  # type: ignore[attr-defined]
            raise PermissionDeniedError("Módulo não habilitado para esta instituição.", code="module_not_enabled")
        return kind

    def kind_param(self, request: Request) -> str:
        return self.check_kind(request, request.query_params.get("kind") or ImportJob.Kind.STUDENTS.value)

    def job(self, request: Request, job_id: uuid.UUID) -> ImportJob:
        job = services.get_job(job_id)
        self.check_kind(request, job.kind)
        if not _jobs(request, job.kind).filter(id=job.id).exists():
            raise NotFoundError("Lote de importação não encontrado.", code="import_job_not_found")
        return job


def _jobs(request: Request, kind: str) -> QuerySet[ImportJob]:
    """Quem tem a permissão só em algumas unidades vê apenas os lotes de saldos ou matrículas que enviou."""
    qs: QuerySet[ImportJob] = ImportJob.objects.filter(kind=kind)
    if _unit_ids(request, kind) is not None:
        qs = qs.filter(created_by=actor_id(request))
    return qs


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


def _balance_preview(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "student_name": data.get("student_name", ""), "birth_date": None, "unit_code": data.get("unit_name", ""),
        "guardians": [data["payer_name"]] if data.get("payer_name") else [],
        "description": data.get("description", ""), "due_date": data.get("due_date"), "amount": data.get("amount"),
    }  # fmt: skip


def _enrollment_preview(data: dict[str, Any]) -> dict[str, Any]:
    return {**_balance_preview(data), "description": data.get("class_group_name", "")}


def _preview(row: ImportRow, kind: str) -> dict[str, Any] | None:
    if kind == ImportJob.Kind.ENROLLMENTS:
        return _enrollment_preview(row.normalized) if row.normalized else None
    if kind == ImportJob.Kind.BALANCES:
        return _balance_preview(row.normalized) if row.normalized else None
    student = (row.normalized or {}).get("student")
    if not student:
        return None
    return {
        "student_name": student.get("full_name", ""),
        "birth_date": student.get("birth_date"),
        "unit_code": (row.raw or {}).get("unidade_codigo", ""),
        "guardians": [g.get("full_name", "") for g in row.normalized.get("guardians", [])],
        "description": "",
        "due_date": None,
        "amount": None,
    }


def _unit_ids(request: Request, kind: str) -> set[uuid.UUID] | None:
    """Unidades que o ator alcança no lote. ``None``: todas (cadastros são do tenant)."""
    if kind == ImportJob.Kind.STUDENTS:
        return None
    units = request_access(request).units_for(PERMISSION_BY_KIND[kind])
    return None if units is None else set(units)


class TemplateView(ImportsView):
    @extend_schema(tags=TAG, parameters=[FORMAT, KIND], responses={200: bytes}, operation_id="imports_template")
    def get(self, request: Request) -> HttpResponse:
        kind, fmt = self.kind_param(request), _format(request)
        return _file(template(fmt, COLUMNS_BY_KIND[kind]), f"modelo_importacao_{FILE_NAMES[kind]}.{fmt}", fmt)


class JobListView(ImportsView):
    @extend_schema(
        tags=TAG, parameters=[KIND], responses={200: s.ImportJobSerializer(many=True)},
        operation_id="imports_jobs_list",
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        return Response([_job(j) for j in _jobs(request, self.kind_param(request))[:LIST_LIMIT]])

    @extend_schema(
        tags=TAG,
        request={"multipart/form-data": s.JobUploadSerializer},
        responses={201: s.ImportJobSerializer},
        operation_id="imports_jobs_create",
    )
    def post(self, request: Request) -> Response:
        data = s.JobUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        kind = self.check_kind(request, data.validated_data["kind"])
        upload = data.validated_data["file"]
        job = services.create_job(
            services.Upload(name=upload.name or "planilha", data=upload.read()),
            data.validated_data["source_system"],
            kind=kind,
            unit_ids=_unit_ids(request, kind),
            actor_id=actor_id(request),
        )
        return Response(_job(job), status=status.HTTP_201_CREATED)


class JobDetailView(ImportsView):
    @extend_schema(tags=TAG, responses={200: s.ImportJobSerializer}, operation_id="imports_jobs_retrieve")
    def get(self, request: Request, job_id: uuid.UUID) -> Response:
        return Response(_job(self.job(request, job_id)))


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
        job = self.job(request, job_id)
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
            {"row_number": r.row_number, "status": r.status, "issues": r.issues, "preview": _preview(r, job.kind)}
            for r in chunk
        ]
        return Response({"count": rows.count(), "results": results})


class JobRejectionsView(ImportsView):
    @extend_schema(tags=TAG, parameters=[FORMAT], responses={200: bytes}, operation_id="imports_jobs_rejections")
    def get(self, request: Request, job_id: uuid.UUID) -> HttpResponse:
        job = self.job(request, job_id)
        names = [c.name for c in COLUMNS_BY_KIND[job.kind]]
        fmt = _format(request)
        rows = ImportRow.objects.filter(
            job=job, status__in=[ImportRow.Status.INVALID, ImportRow.Status.FAILED]
        ).order_by("row_number")
        header = ["linha", "problemas", *names]
        body = [
            [
                str(r.row_number),
                " | ".join(f"{i['field'] or 'linha'}: {i['message']}" for i in r.issues if i["severity"] == "error"),
                *[(r.raw or {}).get(name, "") for name in names],
            ]
            for r in rows
        ]
        record(AuditAction.EXPORT, entity_type=ImportJob._meta.label, entity_id=job.id, reason="import_rejections")
        data = build_csv(header, body) if fmt == "csv" else build_xlsx(header, body)
        return _file(data, f"rejeitadas_{job.file_name.rsplit('.', 1)[0]}.{fmt}", fmt)


class JobConfirmView(ImportsView):
    @extend_schema(tags=TAG, request=None, responses={202: s.ImportJobSerializer}, operation_id="imports_jobs_confirm")
    def post(self, request: Request, job_id: uuid.UUID) -> Response:
        self.job(request, job_id)
        services.confirm(job_id, actor_id(request))
        return Response(_job(services.get_job(job_id)), status=status.HTTP_202_ACCEPTED)


class JobCancelView(ImportsView):
    @extend_schema(tags=TAG, request=None, responses={200: s.ImportJobSerializer}, operation_id="imports_jobs_cancel")
    def post(self, request: Request, job_id: uuid.UUID) -> Response:
        self.job(request, job_id)
        return Response(_job(services.cancel(job_id)))
