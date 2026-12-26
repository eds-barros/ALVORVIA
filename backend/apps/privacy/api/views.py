"""API de privacidade: ``/api/v1/privacy/`` (RF-POR-011, HU-POR-004, HU-CAD-008).

No backoffice, as permissões exigem escopo de todas as unidades. No portal não há permissão de perfil:
só o titular e o responsável legal do menor chegam aos dados (``titulars_for_user``); fora disso, 404.
"""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Count, Min, Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, ModuleEnabled, can_access_unit
from apps.core import personal_data
from apps.core.api.pagination import StandardPagination, paginated_schema
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, PermissionDeniedError
from apps.documents.interfaces import Download
from apps.identity.interfaces import user_display
from apps.institution.interfaces import resolve_parameter
from apps.people.interfaces import data_subject, person_names, titulars_for_user
from apps.privacy import services
from apps.privacy.api import serializers as s
from apps.privacy.models import Consent, ConsentTerm, DataSubjectRequest

TAG = ["privacy"]
MANAGE = "privacy.request.manage"
CONSENT = "privacy.consent.manage"
NO_STORE = {"Cache-Control": "no-store"}
FILTERS = ("running", "overdue", "closed")
PORTAL_LIMIT = 50


class PrivacyView(APIView):
    permission_classes = [IsAuthenticated, HasPermission]
    required_permission = MANAGE

    def check_permissions(self, request: Request) -> None:
        super().check_permissions(request)
        if not can_access_unit(request, self.required_permission, None):
            raise PermissionDeniedError(
                "O atendimento de titulares exige o perfil em todas as unidades.", code="unit_out_of_scope"
            )


class PortalPrivacyBase(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "portal"


def _valid(serializer_class: type, request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


def _file_response(download: Download) -> Response:
    return Response(s.FileSerializer(download).data, headers=NO_STORE)


def _is_overdue(item: DataSubjectRequest) -> bool:
    return item.status in services.RUNNING and item.due_date < timezone.localdate()


def _row(item: DataSubjectRequest, names: dict[uuid.UUID, str]) -> dict[str, Any]:
    fields = ("id", "protocol", "kind", "status", "channel", "created_at", "due_date", "closed_at")
    return {
        **{f: getattr(item, f) for f in fields},
        "subject_name": names.get(item.subject_person_id, ""),
        "is_overdue": _is_overdue(item),
    }


def _detail(item: DataSubjectRequest) -> Response:
    names = person_names([item.subject_person_id, item.requester_person_id])
    running = item.status in services.RUNNING
    subject = data_subject(item.subject_person_id)
    erasing = subject is not None and running and item.kind == DataSubjectRequest.Kind.ERASURE
    steps = list(item.events.all())
    actors = user_display([e.actor_user_id for e in steps if e.actor_user_id])
    payload = {
        **_row(item, names),
        "subject_person_id": item.subject_person_id,
        "subject_exists": subject is not None,
        "requester_name": names.get(item.requester_person_id, "") if item.requester_person_id else "",
        "requester_is_entitled": services.requester_is_entitled(item),
        "details": item.details,
        "resolution": item.resolution,
        "has_report": item.result_document_id is not None,
        "result_expires_at": item.result_expires_at,
        "erased_at": item.erased_at,
        "erasure": item.erasure_summary if item.erased_at else None,
        "review_notes": personal_data.review_notes(subject) if subject and running else [],
        "blockers": personal_data.blockers(subject) if subject and erasing else [],
        "retentions": personal_data.retentions(subject) if subject and erasing else [],
        "events": [
            {
                "kind": e.kind,
                "title": e.get_kind_display(),
                "note": e.note,
                "actor_name": actors.get(e.actor_user_id, "") if e.actor_user_id else "",
                "created_at": e.created_at,
            }
            for e in steps
        ],
    }
    return Response(s.RequestDetailSerializer(payload).data, headers=NO_STORE)


# ------------------------------------------------------------------ pedidos (backoffice)


class RequestListView(PrivacyView):
    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("status", str, enum=FILTERS)],
        responses={200: paginated_schema("PrivacyRequestPage", s.RequestRowSerializer)},
        operation_id="privacy_requests",
    )
    def get(self, request: Request) -> Response:
        wanted = request.query_params.get("status") or "running"
        if wanted not in FILTERS:
            raise DomainError("Parâmetro inválido.", code="validation_error", errors={"status": ["Valor inválido."]})
        qs = DataSubjectRequest.objects.all()
        if wanted == "closed":
            qs = qs.exclude(status__in=services.RUNNING).order_by("-closed_at")
        else:
            qs = qs.filter(status__in=services.RUNNING)
        if wanted == "overdue":
            qs = qs.filter(due_date__lt=timezone.localdate())
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self) or []
        names = person_names([r.subject_person_id for r in page])
        response = paginator.get_paginated_response(
            s.RequestRowSerializer([_row(r, names) for r in page], many=True).data
        )
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(
        tags=TAG, request=s.RequestCreateSerializer, responses={201: s.RequestDetailSerializer},
        operation_id="privacy_request_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        data = _valid(s.RequestCreateSerializer, request)
        response = _detail(services.open_in_person(data["person_id"], data["kind"], data["details"]))
        response.status_code = status.HTTP_201_CREATED
        return response


class RequestSummaryView(PrivacyView):
    @extend_schema(tags=TAG, responses={200: s.RequestSummarySerializer}, operation_id="privacy_requests_summary")
    def get(self, request: Request) -> Response:
        running = DataSubjectRequest.objects.filter(status__in=services.RUNNING)
        totals = running.aggregate(
            running=Count("id"),
            overdue=Count("id", filter=Q(due_date__lt=timezone.localdate())),
            next_due_date=Min("due_date"),
        )
        return Response(s.RequestSummarySerializer(totals).data, headers=NO_STORE)


class RequestDetailView(PrivacyView):
    @extend_schema(tags=TAG, responses={200: s.RequestDetailSerializer}, operation_id="privacy_request")
    def get(self, request: Request, request_id: uuid.UUID) -> Response:
        return _detail(services.get_request(request_id))


class RequestStartView(PrivacyView):
    @extend_schema(
        tags=TAG, request=None, responses={200: s.RequestDetailSerializer}, operation_id="privacy_request_start"
    )
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        return _detail(services.start(request_id))


class RequestReportView(PrivacyView):
    @extend_schema(
        tags=TAG, request=None, responses={200: s.RequestDetailSerializer}, operation_id="privacy_request_report"
    )
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        return _detail(services.generate_report(request_id))


class RequestFileView(PrivacyView):
    @extend_schema(
        tags=TAG, request=None, responses={200: s.FileSerializer}, operation_id="privacy_request_download"
    )  # fmt: skip
    def post(self, request: Request, request_id: uuid.UUID, extension: str) -> Response:
        return _file_response(services.staff_download(request_id, extension))


class RequestEraseView(PrivacyView):
    @extend_schema(
        tags=TAG, request=s.ReasonSerializer, responses={200: s.RequestDetailSerializer},
        operation_id="privacy_request_erase",
    )  # fmt: skip
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        return _detail(services.erase(request_id, reason=_valid(s.ReasonSerializer, request)["reason"]))


class RequestAnswerView(PrivacyView):
    @extend_schema(
        tags=TAG, request=s.ResolutionSerializer, responses={200: s.RequestDetailSerializer},
        operation_id="privacy_request_answer",
    )  # fmt: skip
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        data = _valid(s.ResolutionSerializer, request)
        return _detail(services.answer(request_id, **data, actor_id=actor_id(request)))


class RequestRejectView(PrivacyView):
    @extend_schema(
        tags=TAG, request=s.ResolutionSerializer, responses={200: s.RequestDetailSerializer},
        operation_id="privacy_request_reject",
    )  # fmt: skip
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        data = _valid(s.ResolutionSerializer, request)
        return _detail(services.reject(request_id, **data, actor_id=actor_id(request)))


# ------------------------------------------------------------------ termos e consentimentos (backoffice)


def _terms(**filters: Any) -> Any:
    return ConsentTerm.objects.filter(**filters).annotate(
        active_consents=Count("consents", filter=Q(consents__revoked_at__isnull=True)),
        revoked_consents=Count("consents", filter=Q(consents__revoked_at__isnull=False)),
    )


class TermListView(PrivacyView):
    required_permission = CONSENT

    @extend_schema(tags=TAG, responses={200: s.TermSerializer(many=True)}, operation_id="privacy_terms")
    def get(self, request: Request) -> Response:
        return Response(s.TermSerializer(_terms(), many=True).data, headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=s.TermWriteSerializer, responses={201: s.TermSerializer}, operation_id="privacy_term_publish"
    )
    def post(self, request: Request) -> Response:
        term = services.publish_term(**_valid(s.TermWriteSerializer, request), actor_id=actor_id(request))
        return Response(s.TermSerializer(_terms(id=term.id).get()).data, status=status.HTTP_201_CREATED)


class TermRetireView(PrivacyView):
    required_permission = CONSENT

    @extend_schema(tags=TAG, request=None, responses={200: s.TermSerializer}, operation_id="privacy_term_retire")
    def post(self, request: Request, term_id: uuid.UUID) -> Response:
        services.retire_term(term_id)
        return Response(s.TermSerializer(_terms(id=term_id).get()).data)


class TermConsentsView(PrivacyView):
    required_permission = CONSENT

    @extend_schema(
        tags=TAG, responses={200: paginated_schema("ConsentPage", s.ConsentRowSerializer)},
        operation_id="privacy_term_consents",
    )  # fmt: skip
    def get(self, request: Request, term_id: uuid.UUID) -> Response:
        paginator = StandardPagination()
        qs = services.get_term(term_id).consents.order_by("-granted_at", "id")
        page = paginator.paginate_queryset(qs, request, view=self) or []
        names = person_names({p for c in page for p in (c.subject_person_id, c.granted_by_person_id)})
        rows = [
            {
                "id": c.id,
                "subject_name": names.get(c.subject_person_id, ""),
                "granted_by_name": names.get(c.granted_by_person_id, ""),
                "granted_at": c.granted_at,
                "revoked_at": c.revoked_at,
            }
            for c in page
        ]
        response = paginator.get_paginated_response(s.ConsentRowSerializer(rows, many=True).data)
        response["Cache-Control"] = "no-store"
        return response


class ConsentRevokeView(PrivacyView):
    required_permission = CONSENT

    @extend_schema(tags=TAG, request=s.ReasonSerializer, responses={204: None}, operation_id="privacy_consent_revoke")
    def post(self, request: Request, consent_id: uuid.UUID) -> Response:
        services.revoke_by_school(consent_id, reason=_valid(s.ReasonSerializer, request)["reason"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ portal


def _portal_request(item: DataSubjectRequest, names: dict[uuid.UUID, str]) -> dict[str, Any]:
    fields = (
        "id", "protocol", "kind", "status", "created_at", "due_date", "closed_at", "resolution", "result_expires_at",
    )  # fmt: skip
    return {
        **{f: getattr(item, f) for f in fields},
        "subject_name": names.get(item.subject_person_id, ""),
        "can_download": services.is_downloadable(item),
    }


def _portal_consents(names: dict[uuid.UUID, str]) -> list[dict[str, Any]]:
    """Termos em uso para cada titular e, dos que saíram de uso, os aceites que ainda valem."""
    active = list(ConsentTerm.objects.filter(is_active=True))
    given = Consent.objects.filter(subject_person_id__in=list(names), revoked_at__isnull=True).select_related("term")
    by_key = {(c.term_id, c.subject_person_id): c for c in given}
    keys = [(t, p) for p in names for t in active]
    keys += [(c.term, c.subject_person_id) for c in given if not c.term.is_active]
    rows = []
    for term, person_id in keys:
        consent = by_key.get((term.id, person_id))
        rows.append(
            {
                "term_id": term.id, "purpose": term.purpose, "version": term.version, "body": term.body,
                "is_active": term.is_active, "person_id": person_id, "subject_name": names[person_id],
                "consent_id": consent.id if consent else None, "granted_at": consent.granted_at if consent else None,
            }
        )  # fmt: skip
    return rows


class PortalPrivacyView(PortalPrivacyBase):
    @extend_schema(tags=TAG, responses={200: s.PortalPrivacySerializer}, operation_id="privacy_portal")
    def get(self, request: Request) -> Response:
        user = actor_id(request)
        titulars = titulars_for_user(user, timezone.localdate())
        items = list(DataSubjectRequest.objects.filter(requester_user_id=user).order_by("-created_at")[:PORTAL_LIMIT])
        names = person_names([r.subject_person_id for r in items])
        payload = {
            "subjects": titulars,
            "request_days": resolve_parameter("privacy.request_days"),
            "requests": [_portal_request(r, names) for r in items],
            "consents": _portal_consents({t.person_id: t.name for t in titulars}),
        }
        return Response(s.PortalPrivacySerializer(payload).data, headers=NO_STORE)


class PortalRequestView(PortalPrivacyBase):
    @extend_schema(
        tags=TAG, request=s.RequestCreateSerializer, responses={201: s.PortalRequestSerializer},
        operation_id="privacy_portal_request_create",
    )  # fmt: skip
    def post(self, request: Request) -> Response:
        item = services.open_from_portal(actor_id(request), **_valid(s.RequestCreateSerializer, request))
        body = _portal_request(item, person_names([item.subject_person_id]))
        return Response(s.PortalRequestSerializer(body).data, status=status.HTTP_201_CREATED)


class PortalFileView(PortalPrivacyBase):
    @extend_schema(tags=TAG, request=None, responses={200: s.FileSerializer}, operation_id="privacy_portal_download")
    def post(self, request: Request, request_id: uuid.UUID, extension: str) -> Response:
        return _file_response(services.portal_download(actor_id(request), request_id, extension))


class PortalConsentView(PortalPrivacyBase):
    @extend_schema(tags=TAG, request=s.GrantSerializer, responses={204: None}, operation_id="privacy_portal_grant")
    def post(self, request: Request) -> Response:
        services.grant_consent(actor_id(request), **_valid(s.GrantSerializer, request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PortalConsentRevokeView(PortalPrivacyBase):
    @extend_schema(tags=TAG, request=None, responses={204: None}, operation_id="privacy_portal_revoke")
    def post(self, request: Request, consent_id: uuid.UUID) -> Response:
        services.revoke_from_portal(actor_id(request), consent_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
