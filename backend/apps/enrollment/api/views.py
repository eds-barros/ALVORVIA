"""API de matrícula: ``/api/v1/enrollment/`` (HU-MAT-002, HU-MAT-003).

Autorização: módulo ``enrollment`` contratado e permissões ``enrollment.enrollment.view`` /
``manage`` com escopo por unidade (ABAC). A vaga excedente exige ``enrollment.capacity.override``
na unidade da turma (RN-MAT-001).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from django.db.models import Count
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, ModuleEnabled, can_access_unit, request_access, scope_queryset
from apps.core.api.pagination import PAGE_PARAMS, paged, paginated_schema
from apps.core.api.request import actor_id
from apps.core.exceptions import AuthenticationFailedError, DomainError, NotFoundError, PermissionDeniedError
from apps.core.models import IntegrationConfig
from apps.core.ports import payment_plans
from apps.curriculum.interfaces import class_group_names, class_groups_for, program_names
from apps.documents.interfaces import UploadedFile, active_template, publish_template
from apps.enrollment import contracts, requirements, services
from apps.enrollment.adapters.registry import FAKE, active_config, is_supported
from apps.enrollment.adapters.signature import SignatureError
from apps.enrollment.api import serializers as s
from apps.enrollment.contract_text import FIELDS, validate_template
from apps.enrollment.models import Contract, DocumentRequirement, Enrollment, SectionEnrollment
from apps.institution.interfaces import period_info, period_names, running_periods, unit_names
from apps.people.interfaces import (
    financial_guardian_options,
    matching_students,
    person_names,
    search_students,
    student_info,
    student_infos,
)

TAG = ["enrollment"]
VIEW = "enrollment.enrollment.view"
MANAGE = "enrollment.enrollment.manage"
OVERRIDE = "enrollment.capacity.override"
WAIVE = "enrollment.document.waive"
SETTINGS = "enrollment.settings.manage"


def _uuid_param(request: Request, name: str) -> uuid.UUID | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise DomainError("Parâmetro inválido.", code="validation_error", errors={name: ["UUID inválido."]}) from None


def _require_unit(request: Request, permission: str, unit_id: uuid.UUID | None) -> None:
    if not can_access_unit(request, permission, unit_id):
        raise PermissionDeniedError("Você não tem permissão nesta unidade.", code="unit_out_of_scope")


def _valid(serializer_class: type, request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


def _rows(enrollments: Iterable[Enrollment]) -> list[dict[str, Any]]:
    items = list(enrollments)
    students = student_infos({e.student_id for e in items})
    units = unit_names({e.unit_id for e in items})
    periods = period_names({e.academic_period_id for e in items})
    groups = class_group_names({e.class_group_id for e in items if e.class_group_id})
    guardians = person_names({e.financial_guardian_id for e in items})
    port, chosen = payment_plans(), {e.payment_plan_id for e in items if e.payment_plan_id}
    plan_names = port.names(chosen) if port and chosen else {}
    sections = dict(
        SectionEnrollment.objects.filter(enrollment__in=items, status=SectionEnrollment.Status.ACTIVE)
        .values("enrollment_id")
        .annotate(total=Count("id"))
        .values_list("enrollment_id", "total")
    )
    contract_statuses = dict(
        Contract.objects.filter(enrollment__in=items).order_by("created_at").values_list("enrollment_id", "status")
    )
    rows = []
    for e in items:
        student = students.get(e.student_id)
        rows.append(
            {
                "id": e.id,
                "student_id": e.student_id,
                "student_name": student.name if student else "",
                "registration_number": student.registration_number if student else "",
                "unit_id": e.unit_id,
                "unit_name": units.get(e.unit_id, ""),
                "academic_period_id": e.academic_period_id,
                "period_name": periods.get(e.academic_period_id, ""),
                "class_group_id": e.class_group_id,
                "class_group_name": groups.get(e.class_group_id, "") if e.class_group_id else "",
                "financial_guardian_id": e.financial_guardian_id,
                "financial_guardian_name": guardians.get(e.financial_guardian_id, ""),
                "payment_plan_name": plan_names.get(e.payment_plan_id, "") if e.payment_plan_id else "",
                "kind": e.kind,
                "status": e.status,
                "over_capacity": e.over_capacity,
                "over_capacity_reason": e.over_capacity_reason,
                "notes": e.notes,
                "sections_total": sections.get(e.id, 0),
                "created_at": e.created_at,
                "confirmed_at": e.confirmed_at,
                "cancelled_at": e.cancelled_at,
                "cancel_reason": e.cancel_reason,
                "contract_status": contract_statuses.get(e.id),
            }
        )
    return [dict(s.EnrollmentSerializer(r).data) for r in rows]


def _scoped(request: Request, enrollment_id: uuid.UUID, permission: str) -> Enrollment:
    enrollment: Enrollment | None = (
        scope_queryset(request, Enrollment.objects.all(), permission).filter(id=enrollment_id).first()
    )
    if enrollment is None:
        raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
    return enrollment


class EnrollmentView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
    required_module = "enrollment"


LIST_PARAMS = [
    OpenApiParameter("unit_id", uuid.UUID, required=False),
    OpenApiParameter("academic_period_id", uuid.UUID, required=False),
    OpenApiParameter("class_group_id", uuid.UUID, required=False),
    OpenApiParameter("status", str, required=False, enum=Enrollment.Status.values),
    OpenApiParameter("q", str, required=False, description="Nome ou RA do aluno"),
]


class EnrollmentListView(EnrollmentView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG,
        parameters=[*LIST_PARAMS, *PAGE_PARAMS],
        responses={200: paginated_schema("EnrollmentPage", s.EnrollmentSerializer)},
        operation_id="enrollment_enrollments_list",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, Enrollment.objects.all(), VIEW)
        for name in ("unit_id", "academic_period_id", "class_group_id"):
            value = _uuid_param(request, name)
            if value:
                qs = qs.filter(**{name: value})
        if state := request.query_params.get("status"):
            if state not in Enrollment.Status.values:
                raise DomainError(
                    "Situação inválida.", code="validation_error", errors={"status": ["Situação inválida."]}
                )
            qs = qs.filter(status=state)
        if term := request.query_params.get("q", "").strip():
            qs = qs.filter(student_id__in=matching_students(term))
        return paged(self, request, qs.order_by("-created_at", "-id"), _rows)

    @extend_schema(
        tags=TAG,
        request=s.EnrollmentWriteSerializer,
        responses={201: s.EnrollmentSerializer},
        operation_id="enrollment_enrollments_create",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.EnrollmentWriteSerializer, request)
        group = services.target_class_group(data["class_group_id"])
        _require_unit(request, MANAGE, group.unit_id)
        student = student_info(data["student_id"])
        if student is None or not can_access_unit(request, MANAGE, student.unit_id):
            # Mesma resposta para inexistente e fora do escopo: não revela alunos de outras unidades.
            raise DomainError(
                "Aluno não encontrado.", code="validation_error", errors={"student_id": ["Aluno não encontrado."]}
            )
        enrollment = services.create_enrollment(
            services.EnrollmentInput(**data),
            can_override_capacity=can_access_unit(request, OVERRIDE, group.unit_id),
        )
        return Response(_rows([enrollment])[0], status=status.HTTP_201_CREATED)


class EnrollmentSummaryView(EnrollmentView):
    """Pendências de matrícula para o painel de início."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG, responses={200: s.EnrollmentSummarySerializer}, operation_id="enrollment_enrollments_summary"
    )
    def get(self, request: Request) -> Response:
        waiting = scope_queryset(request, Enrollment.objects.filter(status=Enrollment.Status.PENDING), VIEW)
        failed = list(waiting.filter(contracts__status=Contract.Status.FAILED).values_list("id", flat=True).distinct())
        active = scope_queryset(
            request,
            Enrollment.objects.filter(
                status=Enrollment.Status.ACTIVE, academic_period_id__in=[p.id for p in running_periods()]
            ),
            VIEW,
        ).aggregate(
            active_students=Count("student_id", distinct=True),
            active_class_groups=Count("class_group_id", distinct=True),
        )
        body = {
            **active, "pending": waiting.count(), "contracts_failed": len(failed),
            "failed_enrollment_id": failed[0] if len(failed) == 1 else None,
        }  # fmt: skip
        return Response(s.EnrollmentSummarySerializer(body).data)


class EnrollmentDetailView(EnrollmentView):
    required_permission = VIEW

    @extend_schema(tags=TAG, responses={200: s.EnrollmentSerializer}, operation_id="enrollment_enrollments_retrieve")
    def get(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        return Response(_rows([_scoped(request, enrollment_id, VIEW)])[0])


class EnrollmentConfirmView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=None, responses={200: s.EnrollmentSerializer}, operation_id="enrollment_enrollments_confirm"
    )
    def post(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        _scoped(request, enrollment_id, MANAGE)
        enrollment = services.confirm_enrollment(enrollment_id, actor_id(request))
        return Response(_rows([enrollment])[0])


class EnrollmentCancelView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.CancelSerializer,
        responses={200: s.EnrollmentSerializer},
        operation_id="enrollment_enrollments_cancel",
    )
    def post(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        _scoped(request, enrollment_id, MANAGE)
        data = _valid(s.CancelSerializer, request)
        return Response(_rows([services.cancel_enrollment(enrollment_id, data["reason"])])[0])


class ClassGroupOccupancyView(EnrollmentView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("unit_id", uuid.UUID, required=True),
            OpenApiParameter("academic_period_id", uuid.UUID, required=True),
        ],
        responses={200: s.ClassGroupOccupancySerializer(many=True)},
        operation_id="enrollment_class_groups_list",
    )
    def get(self, request: Request) -> Response:
        unit_id = _uuid_param(request, "unit_id")
        period_id = _uuid_param(request, "academic_period_id")
        if unit_id is None or period_id is None:
            raise DomainError(
                "Informe a unidade e o período.",
                code="validation_error",
                errors={"unit_id": ["Obrigatório."], "academic_period_id": ["Obrigatório."]},
            )
        _require_unit(request, VIEW, unit_id)
        groups = class_groups_for(unit_id, period_id)
        taken = services.seats_taken([g.id for g in groups])
        rows = [
            {
                "id": g.id,
                "name": g.name,
                "level_name": g.level_name,
                "program_name": g.program_name,
                "education_level": g.education_level,
                "status": g.status,
                "capacity": g.capacity,
                "taken": taken.get(g.id, 0),
                "available": max(g.capacity - taken.get(g.id, 0), 0),
            }
            for g in groups
        ]
        return Response(s.ClassGroupOccupancySerializer(rows, many=True).data)


class StudentOptionsView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("q", str, required=False, description="Nome ou RA")],
        responses={200: s.StudentOptionSerializer(many=True)},
        operation_id="enrollment_students_list",
    )
    def get(self, request: Request) -> Response:
        units = request_access(request).units_for(MANAGE)
        found = search_students(request.query_params.get("q", ""), None if units is None else list(units))
        return Response(s.StudentOptionSerializer(found, many=True).data)


class GuardianOptionsView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("academic_period_id", uuid.UUID, required=False)],
        responses={200: s.GuardianOptionSerializer(many=True)},
        operation_id="enrollment_student_guardians",
    )
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        student = student_info(student_id)
        if student is None or not can_access_unit(request, MANAGE, student.unit_id):
            raise NotFoundError("Aluno não encontrado.", code="student_not_found")
        on = timezone.localdate()
        period_id = _uuid_param(request, "academic_period_id")
        period = period_info(period_id) if period_id else None
        if period is not None:
            on = max(on, period.start_date)
        return Response(s.GuardianOptionSerializer(financial_guardian_options(student_id, on), many=True).data)


# ------------------------------------------------------------------ exigências (RN-MAT-006)


def _requirements_payload(enrollment: Enrollment) -> dict[str, Any]:
    current = requirements.situation(enrollment)
    config = active_config()
    pending = current.pending if enrollment.status == Enrollment.Status.PENDING else []
    return dict(
        s.RequirementsSerializer(
            {
                "documents_required": current.documents_required,
                "contract_required": current.contract_required,
                "pending": pending,
                "documents": current.documents,
                "contracts": [
                    {
                        "id": c.id,
                        "status": c.status,
                        "is_electronic": c.provider != Contract.MANUAL,
                        "template_version": c.template_version,
                        "created_at": c.created_at,
                        "sent_at": c.sent_at,
                        "expires_at": c.expires_at,
                        "signed_at": c.signed_at,
                        "cancel_reason": c.cancel_reason,
                    }
                    for c in enrollment.contracts.order_by("-created_at")
                ],
                "has_template": active_template(contracts.TEMPLATE_CODE) is not None,
                "electronic_available": config is not None,
                "signer": contracts.electronic_signer(enrollment) if config is not None else None,
                "can_simulate": config is not None and config.provider == FAKE,
            }
        ).data
    )


class RequirementsView(EnrollmentView):
    required_permission = VIEW

    @extend_schema(tags=TAG, responses={200: s.RequirementsSerializer}, operation_id="enrollment_requirements_retrieve")
    def get(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        return Response(_requirements_payload(_scoped(request, enrollment_id, VIEW)))


class WaiverView(EnrollmentView):
    """Dispensa de documento, com justificativa."""

    required_permission = WAIVE

    @extend_schema(
        tags=TAG,
        request=s.CancelSerializer,
        responses={200: s.RequirementsSerializer},
        operation_id="enrollment_waiver_create",
    )
    def post(self, request: Request, enrollment_id: uuid.UUID, requirement_id: uuid.UUID) -> Response:
        enrollment = _scoped(request, enrollment_id, WAIVE)
        reason = _valid(s.CancelSerializer, request)["reason"]
        requirements.waive_document(enrollment_id, requirement_id, reason, actor_id(request))
        return Response(_requirements_payload(enrollment))

    @extend_schema(tags=TAG, responses={204: None}, operation_id="enrollment_waiver_delete")
    def delete(self, request: Request, enrollment_id: uuid.UUID, requirement_id: uuid.UUID) -> Response:
        _scoped(request, enrollment_id, WAIVE)
        requirements.undo_waiver(enrollment_id, requirement_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ contrato (RF-MAT-006)


def _scoped_contract(request: Request, contract_id: uuid.UUID) -> Contract:
    contract = contracts.get_contract(contract_id)
    if not can_access_unit(request, MANAGE, contract.enrollment.unit_id):
        raise NotFoundError("Contrato não encontrado.", code="contract_not_found")
    return contract


def _contract_response(contract: Contract, code: int = status.HTTP_200_OK) -> Response:
    return Response(_requirements_payload(contract.enrollment), status=code)


class ContractCreateView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.ContractCreateSerializer,
        responses={201: s.RequirementsSerializer},
        operation_id="enrollment_contract_create",
    )
    def post(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        _scoped(request, enrollment_id, MANAGE)
        data = _valid(s.ContractCreateSerializer, request)
        contract = contracts.create_contract(enrollment_id, electronic=data["electronic"])
        return _contract_response(contract, status.HTTP_201_CREATED)


class ContractPaperView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request={"multipart/form-data": s.SignedFileSerializer},
        responses={200: s.RequirementsSerializer},
        operation_id="enrollment_contract_sign_on_paper",
    )
    def post(self, request: Request, contract_id: uuid.UUID) -> Response:
        _scoped_contract(request, contract_id)
        file = _valid(s.SignedFileSerializer, request)["file"]
        upload = UploadedFile(filename=str(file.name), data=file.read())
        return _contract_response(contracts.sign_on_paper(contract_id, upload))


class ContractResendView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=None, responses={200: s.RequirementsSerializer}, operation_id="enrollment_contract_resend"
    )
    def post(self, request: Request, contract_id: uuid.UUID) -> Response:
        _scoped_contract(request, contract_id)
        return _contract_response(contracts.resend(contract_id))


class ContractCancelView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.CancelSerializer,
        responses={200: s.RequirementsSerializer},
        operation_id="enrollment_contract_cancel",
    )
    def post(self, request: Request, contract_id: uuid.UUID) -> Response:
        _scoped_contract(request, contract_id)
        return _contract_response(contracts.cancel_contract(contract_id, _valid(s.CancelSerializer, request)["reason"]))


class ContractDownloadView(EnrollmentView):
    """Link temporário do PDF vigente (gerado ou assinado); a consulta é auditada."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=None,
        responses={200: s.ContractDownloadSerializer},
        operation_id="enrollment_contract_download",
    )
    def post(self, request: Request, contract_id: uuid.UUID) -> Response:
        _scoped_contract(request, contract_id)
        return Response(s.ContractDownloadSerializer(contracts.contract_download(contract_id)).data)


class ContractSimulateView(EnrollmentView):
    """Simula o signatário no adaptador falso. Responde 404 fora de desenvolvimento e testes."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.SimulateSerializer,
        responses={200: s.RequirementsSerializer},
        operation_id="enrollment_contract_simulate",
    )
    def post(self, request: Request, contract_id: uuid.UUID) -> Response:
        contract = _scoped_contract(request, contract_id)
        if contract.provider != FAKE or not is_supported(FAKE):
            raise NotFoundError("Recurso não encontrado.")
        contracts.simulate(contract_id, refuse=_valid(s.SimulateSerializer, request)["refuse"])
        return _contract_response(contracts.get_contract(contract_id))


# ------------------------------------------------------------------ configuração


def _requirement_rows(items: Iterable[DocumentRequirement]) -> list[dict[str, Any]]:
    items = list(items)
    programs = program_names({r.program_id for r in items if r.program_id})
    return [
        {
            "id": r.id,
            "kind": r.kind,
            "kind_label": requirements.KIND_LABELS.get(r.kind, r.kind),
            "holder": r.holder,
            "program_id": r.program_id,
            "program_name": programs.get(r.program_id, "") if r.program_id else "",
        }
        for r in items
    ]


class DocumentRequirementsView(EnrollmentView):
    required_permission = SETTINGS

    @extend_schema(
        tags=TAG, responses={200: s.RequirementSettingsSerializer}, operation_id="enrollment_document_requirements"
    )
    def get(self, request: Request) -> Response:
        rows = _requirement_rows(DocumentRequirement.objects.filter(is_active=True).order_by("-holder", "kind"))
        kinds = [{"value": value, "label": label} for value, label in requirements.KIND_LABELS.items()]
        return Response(s.RequirementSettingsSerializer({"requirements": rows, "kinds": kinds}).data)

    @extend_schema(
        tags=TAG,
        request=s.DocumentRequirementSerializer,
        responses={201: s.DocumentRequirementSerializer},
        operation_id="enrollment_document_requirements_create",
    )
    def post(self, request: Request) -> Response:
        requirement = requirements.add_requirement(**_valid(s.DocumentRequirementSerializer, request))
        row = _requirement_rows([requirement])[0]
        return Response(s.DocumentRequirementSerializer(row).data, status=status.HTTP_201_CREATED)


class DocumentRequirementDetailView(EnrollmentView):
    required_permission = SETTINGS

    @extend_schema(tags=TAG, responses={204: None}, operation_id="enrollment_document_requirements_delete")
    def delete(self, request: Request, requirement_id: uuid.UUID) -> Response:
        requirements.remove_requirement(requirement_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ContractTemplateView(EnrollmentView):
    """Modelo do contrato: consulta e publicação de nova versão."""

    required_permission = SETTINGS

    @staticmethod
    def _payload() -> dict[str, Any]:
        template = active_template(contracts.TEMPLATE_CODE)
        return dict(
            s.ContractTemplateSerializer(
                {
                    "version": template.version if template else 0,
                    "title": template.title if template else "",
                    "body": template.body if template else "",
                    "published_at": template.created_at if template else None,
                    "fields_available": [{"value": value, "label": label} for value, label in FIELDS.items()],
                }
            ).data
        )

    @extend_schema(
        tags=TAG, responses={200: s.ContractTemplateSerializer}, operation_id="enrollment_contract_template_retrieve"
    )
    def get(self, request: Request) -> Response:
        return Response(self._payload())

    @extend_schema(
        tags=TAG,
        request=s.ContractTemplateSerializer,
        responses={201: s.ContractTemplateSerializer},
        operation_id="enrollment_contract_template_publish",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.ContractTemplateSerializer, request)
        validate_template(data["body"])
        publish_template(contracts.TEMPLATE_CODE, title=data["title"], body=data["body"], actor_id=actor_id(request))
        return Response(self._payload(), status=status.HTTP_201_CREATED)


class SignatureWebhookView(APIView):
    """Aviso do provedor de assinatura: autentica, agenda a consulta e responde na hora."""

    authentication_classes = []
    permission_classes = []

    @extend_schema(
        tags=["webhooks"],
        request=OpenApiTypes.OBJECT,
        responses={200: None, 401: None, 404: None},
        auth=[],
        operation_id="signature_webhook",
    )
    def post(self, request: Request, provider: str, token: str) -> Response:
        known = IntegrationConfig.objects.filter(
            kind=IntegrationConfig.Kind.SIGNATURE, provider=provider, webhook_token=token, is_active=True
        ).exists()
        if not known or not is_supported(provider):
            raise NotFoundError("Recurso não encontrado.")
        try:
            contracts.receive_webhook(provider, request._request.body, request.headers)
        except SignatureError:
            raise AuthenticationFailedError("Assinatura do aviso inválida.", code="webhook_invalid") from None
        return Response(status=status.HTTP_200_OK)  # a ZapSign reenvia o aviso se não for 200
