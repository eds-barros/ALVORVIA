"""Documentos pendentes das matrículas em vigor (C10.3, ADR-0055)."""

from __future__ import annotations

import uuid
from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access.interfaces import scope_queryset
from apps.core.api.pagination import PAGE_PARAMS, paged
from apps.core.exceptions import DomainError
from apps.curriculum.interfaces import class_group_names
from apps.enrollment.api.views import TAG, VIEW, EnrollmentView, _uuid_param
from apps.enrollment.models import Enrollment, Holder
from apps.enrollment.pending_documents import OPEN_SITUATIONS, PendingRow, pending_documents
from apps.enrollment.requirements import KIND_LABELS
from apps.institution.interfaces import resolve_parameter, unit_names
from apps.people.interfaces import matching_students, person_names, student_infos

SITUATIONS = [s.value for s in OPEN_SITUATIONS]


class PendingDocumentSerializer(serializers.Serializer[Any]):
    kind = serializers.CharField()
    kind_label = serializers.CharField()
    holder = serializers.ChoiceField(choices=Holder.choices)
    person_id = serializers.UUIDField()
    person_name = serializers.CharField()
    status = serializers.ChoiceField(choices=[(s, s) for s in SITUATIONS])


class PendingDocumentsRowSerializer(serializers.Serializer[Any]):
    enrollment_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    unit_name = serializers.CharField()
    class_group_name = serializers.CharField()
    enrollment_status = serializers.ChoiceField(choices=Enrollment.Status.choices)
    blocks_confirmation = serializers.BooleanField(help_text="A pendência impede efetivar a matrícula (RN-MAT-006)")
    documents = PendingDocumentSerializer(many=True)


class PendingTotalsSerializer(serializers.Serializer[Any]):
    missing = serializers.IntegerField()
    pending = serializers.IntegerField(help_text="Entregues, à espera da conferência da Secretaria")
    rejected = serializers.IntegerField()
    expired = serializers.IntegerField()


PAGE = inline_serializer(
    name="PendingDocumentsPage",
    fields={
        "count": serializers.IntegerField(),
        "next": serializers.URLField(allow_null=True),
        "previous": serializers.URLField(allow_null=True),
        "results": PendingDocumentsRowSerializer(many=True),
        "totals": PendingTotalsSerializer(),
        "kinds": inline_serializer(
            name="PendingDocumentKind",
            fields={"value": serializers.CharField(), "label": serializers.CharField()},
            many=True,
        ),
    },
)


def _choice(request: Request, name: str, allowed: Any) -> str:
    value: str = request.query_params.get(name, "")
    if value and value not in allowed:
        raise DomainError("Parâmetro inválido.", code="validation_error", errors={name: ["Opção inválida."]})
    return value


def _body(rows: list[PendingRow]) -> Any:
    enrollments = {str(e.id): e for e in Enrollment.objects.filter(id__in=[r.enrollment_id for r in rows])}
    students = student_infos({e.student_id for e in enrollments.values()})
    persons = person_names({uuid.UUID(person) for r in rows for _, person, _ in r.documents})
    unit_ids = {e.unit_id for e in enrollments.values()}
    units = unit_names(unit_ids)
    required = {u: bool(resolve_parameter("enrollment.require_documents", u)) for u in unit_ids}
    groups = class_group_names({e.class_group_id for e in enrollments.values() if e.class_group_id})
    body = []
    for row in rows:
        e = enrollments[row.enrollment_id]
        body.append(
            {
                "enrollment_id": e.id,
                "student_name": row.student_name,
                "registration_number": students[e.student_id].registration_number,
                "unit_name": units.get(e.unit_id, ""),
                "class_group_name": groups.get(e.class_group_id, "") if e.class_group_id else "",
                "enrollment_status": e.status,
                "blocks_confirmation": row.is_waiting and required[e.unit_id],
                "documents": [
                    {
                        "kind": req.kind,
                        "kind_label": KIND_LABELS.get(req.kind, req.kind),
                        "holder": req.holder,
                        "person_id": person,
                        "person_name": persons.get(uuid.UUID(person), ""),
                        "status": situation,
                    }
                    for req, person, situation in row.documents
                ],
            }
        )
    return PendingDocumentsRowSerializer(body, many=True).data


class PendingDocumentsView(EnrollmentView):
    """O que falta entregar, conferir, reenviar ou renovar, nas unidades do perfil."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", uuid.UUID, required=False),
            OpenApiParameter("q", str, required=False, description="Nome ou RA do aluno"),
            OpenApiParameter("kind", str, required=False, enum=list(KIND_LABELS)),
            OpenApiParameter("situation", str, required=False, enum=SITUATIONS),
            OpenApiParameter(
                "status", str, required=False, enum=["pending", "active"], description="Situação da matrícula"
            ),
            *PAGE_PARAMS,
        ],
        responses={200: PAGE},
        operation_id="enrollment_pending_documents_list",
    )
    def get(self, request: Request) -> Response:
        kind = _choice(request, "kind", KIND_LABELS)
        situation = _choice(request, "situation", SITUATIONS)
        status = _choice(request, "status", (Enrollment.Status.PENDING, Enrollment.Status.ACTIVE))
        qs = scope_queryset(request, Enrollment.objects.all(), VIEW)
        if unit_id := _uuid_param(request, "unit_id"):
            qs = qs.filter(unit_id=unit_id)
        if status:
            qs = qs.filter(status=status)
        if term := request.query_params.get("q", "").strip():
            qs = qs.filter(student_id__in=matching_students(term))
        found = pending_documents(qs, kind=kind, situation=situation)
        kinds = [{"value": value, "label": label} for value, label in KIND_LABELS.items()]
        return paged(self, request, found.rows, _body, totals=found.totals, kinds=kinds)
