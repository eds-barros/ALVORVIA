"""API da matrícula online: pré-matrícula pública, fila da Secretaria, campanha e portal.

- ``public/…``: sem login, com limite por IP. O protocolo e o código de acesso vão sempre no corpo,
  nunca na URL, para não ficarem em logs nem no histórico do navegador.
- ``portal/…``: exige sessão. A autorização é o vínculo de responsável financeiro com o aluno.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.access.interfaces import ModuleEnabled, can_access_unit, request_access, scope_queryset
from apps.core.api.pagination import PAGE_PARAMS, paged, paginated_schema
from apps.core.api.request import actor_id, tenant_of
from apps.core.exceptions import DomainError, NotFoundError
from apps.core.ports import payment_plans
from apps.curriculum.interfaces import class_group_names, level_steps
from apps.documents.interfaces import UploadedFile, download_url
from apps.enrollment import pre_enrollments, re_enrollments, requirements, services
from apps.enrollment.api import serializers as s
from apps.enrollment.api.views import MANAGE, OVERRIDE, TAG, VIEW, EnrollmentView, _require_unit, _uuid_param, _valid
from apps.enrollment.models import Enrollment, PreEnrollment, ReEnrollmentCampaign
from apps.institution.interfaces import period_names, unit_names
from apps.people.interfaces import mask_document, student_infos

NO_STORE = {"Cache-Control": "no-store"}
IDENTITY = "people.identity.view"


def _upload(file: Any) -> UploadedFile:
    return UploadedFile(filename=str(file.name), data=file.read())


# ------------------------------------------------------------------ formulário público


class PublicPreEnrollmentView(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [ModuleEnabled]
    required_module = "enrollment"
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public_form"


def _public_payload(item: PreEnrollment) -> dict[str, Any]:
    is_draft = item.status == PreEnrollment.Status.DRAFT
    return {
        "protocol": item.protocol,
        "status": item.status,
        "student_first_name": item.student_name.split()[0],
        "level_name": level_steps([item.level_id]).get(item.level_id, (0, ""))[1],
        "submitted_at": item.submitted_at,
        "documents": pre_enrollments.required_documents(item) if is_draft else [],
    }


class PreEnrollmentOfferView(PublicPreEnrollmentView):
    @extend_schema(
        tags=TAG, auth=[], responses={200: s.PreEnrollmentOfferSerializer}, operation_id="pre_enrollment_offer"
    )
    def get(self, request: Request) -> Response:
        body = {"institution_name": tenant_of(request).display_name, "units": pre_enrollments.offer()}
        return Response(s.PreEnrollmentOfferSerializer(body).data)


class PreEnrollmentStartView(PublicPreEnrollmentView):
    @extend_schema(
        tags=TAG, auth=[], request=s.PreEnrollmentStartSerializer,
        responses={201: s.PreEnrollmentCreatedSerializer}, operation_id="pre_enrollment_start",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = pre_enrollments.PreEnrollmentInput(**_valid(s.PreEnrollmentStartSerializer, request))
        item, code = pre_enrollments.start(data)
        body = s.PreEnrollmentCreatedSerializer({**_public_payload(item), "access_code": code}).data
        return Response(body, status=status.HTTP_201_CREATED, headers=NO_STORE)


class PreEnrollmentLookupView(PublicPreEnrollmentView):
    @extend_schema(
        tags=TAG, auth=[], request=s.PreEnrollmentAccessSerializer,
        responses={200: s.PreEnrollmentPublicSerializer}, operation_id="pre_enrollment_lookup",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.PreEnrollmentAccessSerializer, request)
        item = pre_enrollments.authenticate(data["protocol"], data["access_code"])
        return Response(s.PreEnrollmentPublicSerializer(_public_payload(item)).data, headers=NO_STORE)


class PreEnrollmentUploadView(PublicPreEnrollmentView):
    @extend_schema(
        tags=TAG, auth=[], request={"multipart/form-data": s.PreEnrollmentUploadSerializer},
        responses={200: s.PreEnrollmentPublicSerializer}, operation_id="pre_enrollment_upload",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.PreEnrollmentUploadSerializer, request)
        item = pre_enrollments.attach(
            data["protocol"], data["access_code"], data["kind"], data["holder"], _upload(data["file"])
        )
        return Response(s.PreEnrollmentPublicSerializer(_public_payload(item)).data, headers=NO_STORE)


class PreEnrollmentSubmitView(PublicPreEnrollmentView):
    @extend_schema(
        tags=TAG, auth=[], request=s.PreEnrollmentAccessSerializer,
        responses={200: s.PreEnrollmentPublicSerializer}, operation_id="pre_enrollment_submit",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.PreEnrollmentAccessSerializer, request)
        item = pre_enrollments.submit(data["protocol"], data["access_code"])
        return Response(s.PreEnrollmentPublicSerializer(_public_payload(item)).data, headers=NO_STORE)


# ------------------------------------------------------------------ fila da Secretaria


def _pre_rows(items: Iterable[PreEnrollment]) -> list[dict[str, Any]]:
    items = list(items)
    units = unit_names({i.unit_id for i in items})
    periods = period_names({i.academic_period_id for i in items})
    levels = level_steps({i.level_id for i in items})
    return [
        {
            "id": i.id, "protocol": i.protocol, "status": i.status, "student_name": i.student_name,
            "guardian_name": i.guardian_name, "unit_id": i.unit_id, "unit_name": units.get(i.unit_id, ""),
            "academic_period_id": i.academic_period_id, "period_name": periods.get(i.academic_period_id, ""),
            "level_name": levels.get(i.level_id, (0, ""))[1], "submitted_at": i.submitted_at,
        }
        for i in items
    ]  # fmt: skip


def _pre_scoped(request: Request, item_id: uuid.UUID) -> PreEnrollment:
    """Rascunho não aparece para a Secretaria: o responsável ainda não o enviou."""
    qs = scope_queryset(request, PreEnrollment.objects.exclude(status=PreEnrollment.Status.DRAFT), MANAGE)
    item: PreEnrollment | None = qs.filter(id=item_id).first()
    if item is None:
        raise NotFoundError("Pré-matrícula não encontrada.", code="pre_enrollment_not_found")
    return item


def _pre_detail(request: Request, item: PreEnrollment) -> dict[str, Any]:
    """CPF mascarado sem ``people.identity.view``, como no cadastro de pessoas."""
    found: tuple[list[Any], list[Any]] = ([], [])
    if item.status == PreEnrollment.Status.SUBMITTED:
        found = pre_enrollments.matches(item)
    fields = (
        "level_id", "preferred_shift", "student_birth_date", "student_cpf", "guardian_cpf", "guardian_email",
        "guardian_phone", "relationship", "decided_at", "rejection_reason", "enrollment_id",
    )  # fmt: skip
    masked = {name: mask_document(getattr(item, name)) for name in ("student_cpf", "guardian_cpf")}
    body = {
        **_pre_rows([item])[0],
        **{name: getattr(item, name) for name in fields},
        "documents": [
            {"id": d.id, "kind_label": requirements.KIND_LABELS.get(d.kind, d.kind), "holder": d.holder}
            for d in item.documents.order_by("-holder", "kind")
        ],
        **({} if request_access(request).has(IDENTITY) else masked),
        "student_matches": found[0],
        "guardian_matches": found[1],
    }
    return dict(s.PreEnrollmentDetailSerializer(body).data)


class PreEnrollmentListView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("status", str, required=False, enum=["submitted", "rejected", "converted"]),
            OpenApiParameter("unit_id", uuid.UUID, required=False),
            *PAGE_PARAMS,
        ],
        responses={200: paginated_schema("PreEnrollmentPage", s.PreEnrollmentRowSerializer)},
        operation_id="pre_enrollments_list",
    )
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, PreEnrollment.objects.exclude(status=PreEnrollment.Status.DRAFT), MANAGE)
        if state := request.query_params.get("status"):
            if state not in PreEnrollment.Status.values:
                raise DomainError(
                    "Situação inválida.", code="validation_error", errors={"status": ["Situação inválida."]}
                )
            qs = qs.filter(status=state)
        if unit_id := _uuid_param(request, "unit_id"):
            qs = qs.filter(unit_id=unit_id)
        qs = qs.order_by("submitted_at", "id")
        return paged(self, request, qs, lambda page: s.PreEnrollmentRowSerializer(_pre_rows(page), many=True).data)


class PreEnrollmentDetailView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(tags=TAG, responses={200: s.PreEnrollmentDetailSerializer}, operation_id="pre_enrollments_retrieve")
    def get(self, request: Request, item_id: uuid.UUID) -> Response:
        return Response(_pre_detail(request, _pre_scoped(request, item_id)))


class PreEnrollmentRejectView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.CancelSerializer, responses={200: s.PreEnrollmentDetailSerializer},
        operation_id="pre_enrollments_reject",
    )  # fmt: skip
    def post(self, request: Request, item_id: uuid.UUID) -> Response:
        _pre_scoped(request, item_id)
        reason = _valid(s.CancelSerializer, request)["reason"]
        return Response(_pre_detail(request, pre_enrollments.reject(item_id, reason, actor_id(request))))


class PreEnrollmentConvertView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.PreEnrollmentConvertSerializer, responses={200: s.PreEnrollmentDetailSerializer},
        operation_id="pre_enrollments_convert",
    )  # fmt: skip
    def post(self, request: Request, item_id: uuid.UUID) -> Response:
        item = _pre_scoped(request, item_id)
        pre_enrollments.convert(
            item_id,
            pre_enrollments.ConversionInput(**_valid(s.PreEnrollmentConvertSerializer, request)),
            actor=actor_id(request),
            can_access=lambda unit_id: can_access_unit(request, MANAGE, unit_id),
            can_override_capacity=can_access_unit(request, OVERRIDE, item.unit_id),
        )
        return Response(_pre_detail(request, _pre_scoped(request, item_id)))


class PreEnrollmentDocumentView(EnrollmentView):
    """Link temporário do arquivo enviado; a consulta é auditada."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=None, responses={200: s.ContractDownloadSerializer},
        operation_id="pre_enrollments_document_download",
    )  # fmt: skip
    def post(self, request: Request, item_id: uuid.UUID, document_id: uuid.UUID) -> Response:
        document = _pre_scoped(request, item_id).documents.filter(id=document_id).first()
        if document is None:
            raise NotFoundError("Documento não encontrado.", code="document_not_found")
        return Response(s.ContractDownloadSerializer(download_url(document.document_id)).data)


# ------------------------------------------------------------------ campanha de rematrícula


def _campaign_row(campaign: ReEnrollmentCampaign, rows: list[re_enrollments.Candidate]) -> dict[str, Any]:
    names = period_names([campaign.from_period_id, campaign.to_period_id])
    return {
        "id": campaign.id,
        "unit_id": campaign.unit_id,
        "unit_name": unit_names([campaign.unit_id]).get(campaign.unit_id, ""),
        "from_period_name": names.get(campaign.from_period_id, ""),
        "to_period_name": names.get(campaign.to_period_id, ""),
        "opens_on": campaign.opens_on,
        "closes_on": campaign.closes_on,
        "state": re_enrollments.campaign_state(campaign),
        "summary": re_enrollments.summary(rows),
    }


def _campaign_detail(campaign: ReEnrollmentCampaign) -> dict[str, Any]:
    rows = re_enrollments.candidates(campaign)
    infos = student_infos({r.origin.student_id for r in rows})
    students = [
        {
            "student_id": r.origin.student_id,
            "student_name": infos[r.origin.student_id].name,
            "registration_number": infos[r.origin.student_id].registration_number,
            "level_name": r.level_name,
            "situation": r.situation,
            "enrollment_id": r.renewal.id if r.renewal else None,
        }
        for r in rows
        if r.origin.student_id in infos
    ]
    students.sort(key=lambda row: str(row["student_name"]).casefold())
    return dict(s.CampaignDetailSerializer({**_campaign_row(campaign, rows), "students": students}).data)


def _campaign_scoped(request: Request, campaign_id: uuid.UUID, permission: str) -> ReEnrollmentCampaign:
    campaign: ReEnrollmentCampaign | None = (
        scope_queryset(request, ReEnrollmentCampaign.objects.all(), permission).filter(id=campaign_id).first()
    )
    if campaign is None:
        raise NotFoundError("Campanha não encontrada.", code="campaign_not_found")
    return campaign


class CampaignListView(EnrollmentView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(tags=TAG, responses={200: s.CampaignSerializer(many=True)}, operation_id="re_enrollment_campaigns")
    def get(self, request: Request) -> Response:
        qs = scope_queryset(request, ReEnrollmentCampaign.objects.all(), VIEW).order_by("-opens_on")[:50]
        rows = [_campaign_row(c, re_enrollments.candidates(c)) for c in qs]
        return Response(s.CampaignSerializer(rows, many=True).data)

    @extend_schema(
        tags=TAG, request=s.CampaignWriteSerializer, responses={201: s.CampaignDetailSerializer},
        operation_id="re_enrollment_campaigns_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = re_enrollments.CampaignInput(**_valid(s.CampaignWriteSerializer, request))
        _require_unit(request, MANAGE, data.unit_id)
        campaign = re_enrollments.create_campaign(data)
        return Response(_campaign_detail(campaign), status=status.HTTP_201_CREATED)


class CampaignDetailView(EnrollmentView):
    permission_map = {"GET": VIEW, "PUT": MANAGE}

    @extend_schema(
        tags=TAG, responses={200: s.CampaignDetailSerializer}, operation_id="re_enrollment_campaigns_retrieve"
    )
    def get(self, request: Request, campaign_id: uuid.UUID) -> Response:
        return Response(_campaign_detail(_campaign_scoped(request, campaign_id, VIEW)))

    @extend_schema(
        tags=TAG, request=s.CampaignWindowSerializer, responses={200: s.CampaignDetailSerializer},
        operation_id="re_enrollment_campaigns_update",
    )  # fmt: skip
    def put(self, request: Request, campaign_id: uuid.UUID) -> Response:
        _campaign_scoped(request, campaign_id, MANAGE)
        data = _valid(s.CampaignWindowSerializer, request)
        return Response(_campaign_detail(re_enrollments.update_window(campaign_id, **data)))


class CampaignCloseView(EnrollmentView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=None, responses={200: s.CampaignDetailSerializer},
        operation_id="re_enrollment_campaigns_close",
    )  # fmt: skip
    def post(self, request: Request, campaign_id: uuid.UUID) -> Response:
        _campaign_scoped(request, campaign_id, MANAGE)
        return Response(_campaign_detail(re_enrollments.close_campaign(campaign_id)))


# ------------------------------------------------------------------ portal


class PortalReEnrollmentBase(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "enrollment"


def _renewal(enrollment: Enrollment) -> dict[str, Any]:
    current = requirements.situation(enrollment)
    is_pending = enrollment.status == Enrollment.Status.PENDING
    contract = enrollment.contracts.order_by("-created_at").first()
    port = payment_plans()
    return {
        "id": enrollment.id,
        "class_group_name": class_group_names([enrollment.class_group_id]).get(enrollment.class_group_id, ""),  # type: ignore[arg-type]
        "status": enrollment.status,
        "payment_plan": port.offer(enrollment.payment_plan_id) if port and enrollment.payment_plan_id else None,
        "documents": [
            {
                "requirement_id": d.requirement_id,
                "kind_label": d.kind_label,
                "person_name": d.person_name,
                "status": d.status,
                "can_send": is_pending and d.status in re_enrollments.RESUBMITTABLE,
            }
            for d in current.documents
        ]
        if current.documents_required
        else [],
        "contract_required": current.contract_required,
        "contract_status": contract.status if contract else None,
    }


def _portal_payload(request: Request) -> list[dict[str, Any]]:
    offers = re_enrollments.portal_offers(actor_id(request))
    groups = {g.id: g for o in offers for g in o.candidate.groups}
    taken = services.seats_taken(list(groups))
    plans = re_enrollments.plan_offers(groups.values())
    rows = []
    for offer in offers:
        row = offer.candidate
        rows.append(
            {
                "student_id": row.origin.student_id,
                "student_name": offer.student_name,
                "period_name": offer.period_name,
                "current_level_name": row.level_name,
                "closes_on": offer.campaign.closes_on,
                "situation": row.situation,
                "class_groups": [
                    {
                        "id": g.id,
                        "name": g.name,
                        "level_name": g.level_name,
                        "shift_label": g.shift_label,
                        "has_seats": taken.get(g.id, 0) < g.capacity,
                        "payment_plans": plans.get(g.id, []),
                    }
                    for g in row.groups
                ]
                if row.situation == "not_started"
                else [],
                "enrollment": _renewal(row.renewal) if row.renewal else None,
            }
        )
    return [dict(item) for item in s.PortalReEnrollmentSerializer(rows, many=True).data]


class PortalReEnrollmentView(PortalReEnrollmentBase):
    @extend_schema(
        tags=TAG, responses={200: s.PortalReEnrollmentSerializer(many=True)}, operation_id="portal_re_enrollments"
    )
    def get(self, request: Request) -> Response:
        return Response(_portal_payload(request), headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=s.RenewalRequestSerializer, responses={201: s.PortalReEnrollmentSerializer(many=True)},
        operation_id="portal_re_enrollments_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.RenewalRequestSerializer, request)
        plan_id = data["payment_plan_id"]
        choice = re_enrollments.PlanChoice(plan_id, data["payment_plan_version"]) if plan_id else None
        re_enrollments.request_renewal(actor_id(request), data["student_id"], data["class_group_id"], choice)
        return Response(_portal_payload(request), status=status.HTTP_201_CREATED, headers=NO_STORE)


class PortalRenewalDocumentView(PortalReEnrollmentBase):
    @extend_schema(
        tags=TAG, request={"multipart/form-data": s.SignedFileSerializer},
        responses={200: s.PortalReEnrollmentSerializer(many=True)}, operation_id="portal_re_enrollments_document",
    )  # fmt: skip
    def post(self, request: Request, enrollment_id: uuid.UUID, requirement_id: uuid.UUID) -> Response:
        upload = _upload(_valid(s.SignedFileSerializer, request)["file"])
        re_enrollments.send_document(actor_id(request), enrollment_id, requirement_id, upload)
        return Response(_portal_payload(request), headers=NO_STORE)


class PortalRenewalContractView(PortalReEnrollmentBase):
    @extend_schema(
        tags=TAG, request=None, responses={200: s.ContractDownloadSerializer},
        operation_id="portal_re_enrollments_contract",
    )  # fmt: skip
    def post(self, request: Request, enrollment_id: uuid.UUID) -> Response:
        link = re_enrollments.contract_link(actor_id(request), enrollment_id)
        return Response(s.ContractDownloadSerializer(link).data, headers=NO_STORE)
