"""Meus dados no portal e fila de aprovação da Secretaria (RF-POR-006, HU-POR-003).

No portal não há permissão de perfil: vale ser a própria pessoa ou o responsável legal do menor; fora
disso, 404. Na escola, decide quem já pode alterar o cadastro (``people.person.manage``).
"""

from __future__ import annotations

import re
import uuid
from collections import defaultdict
from typing import Any

from django.db.models import Count, Min
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.access.interfaces import ModuleEnabled
from apps.core.api.pagination import StandardPagination, paginated_schema
from apps.core.api.request import actor_id
from apps.core.exceptions import DomainError, NotFoundError
from apps.identity.interfaces import user_display
from apps.people import self_service, services
from apps.people.address_lookup import lookup_address
from apps.people.api import my_data_serializers as m
from apps.people.api.serializers import AddressLookupSerializer
from apps.people.api.views import (
    IDENTITY,
    MANAGE,
    PeopleView,
    _can_see_document,
    _documents_payload,
    _has,
    _upload,
    _valid,
)
from apps.people.interfaces import Titular, titulars_for_user
from apps.people.models import GuardianshipLink, Person, PersonChangeRequest, Student
from apps.people.selectors import mask_document

TAG = ["people"]
NO_STORE = {"Cache-Control": "no-store"}
FILTERS = ("pending", "closed")
MASKED = ("cpf", "rg_number")
Status = PersonChangeRequest.Status


def _text(value: Any) -> str | None:
    return None if value is None else str(value)


# ------------------------------------------------------------------ portal


class MyDataView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "portal"


def _my_data(who: Titular) -> Response:
    person = Person.objects.get(id=who.person_id)
    pending = person.change_requests.filter(status=Status.PENDING).first()
    last = person.change_requests.filter(status__in=[Status.APPROVED, Status.REJECTED]).order_by("-decided_at").first()
    body = {
        "person_id": who.person_id,
        "name": who.name,
        "is_self": who.is_self,
        "is_student": Student.objects.filter(person=person).exists(),
        "identity": person,
        "contacts": self_service.portal_contacts(person),
        "address": self_service.main_address(person),
        "emergency_contacts": person.emergency_contacts.order_by("priority"),
        "pending_change": {
            "id": pending.id,
            "created_at": pending.created_at,
            "values": [{"field": f, "value": _text(pending.changes.get(f))} for f in pending.field_names],
            "has_proof": pending.document_id is not None,
        }
        if pending
        else None,
        "last_decision": {
            "status": last.status,
            "decided_at": last.decided_at,
            "fields_changed": last.field_names,
            "rejection_reason": last.rejection_reason,
        }
        if last
        else None,
    }
    return Response(m.MyDataSerializer(body).data, headers=NO_STORE)


def _mine(request: Request, person_id: uuid.UUID) -> Response:
    return _my_data(self_service.titular(actor_id(request), person_id))


class MyDataListView(MyDataView):
    @extend_schema(tags=TAG, responses={200: m.MyDataPersonSerializer(many=True)}, operation_id="people_my_data_list")
    def get(self, request: Request) -> Response:
        rows = titulars_for_user(actor_id(request), timezone.localdate())
        return Response(m.MyDataPersonSerializer(rows, many=True).data, headers=NO_STORE)


class MyDataDetailView(MyDataView):
    @extend_schema(tags=TAG, responses={200: m.MyDataSerializer}, operation_id="people_my_data")
    def get(self, request: Request, person_id: uuid.UUID) -> Response:
        return _mine(request, person_id)


class MyContactsView(MyDataView):
    @extend_schema(
        tags=TAG, request=m.MyContactsWriteSerializer, responses={200: m.MyDataSerializer},
        operation_id="people_my_contacts_update",
    )  # fmt: skip
    def put(self, request: Request, person_id: uuid.UUID) -> Response:
        rows = _valid(m.MyContactsWriteSerializer, request)["contacts"]
        self_service.save_contacts(actor_id(request), person_id, [services.ContactInput(**r) for r in rows])
        return _mine(request, person_id)


class MyAddressView(MyDataView):
    @extend_schema(
        tags=TAG, request=m.MyAddressWriteSerializer, responses={200: m.MyDataSerializer},
        operation_id="people_my_address_update",
    )  # fmt: skip
    def put(self, request: Request, person_id: uuid.UUID) -> Response:
        data = _valid(m.MyAddressWriteSerializer, request)
        also_for = data.pop("also_for")
        self_service.save_address(actor_id(request), person_id, services.AddressInput(**data), also_for=also_for)
        return _mine(request, person_id)


class MyEmergencyContactsView(MyDataView):
    @extend_schema(
        tags=TAG, request=m.MyEmergencyWriteSerializer, responses={200: m.MyDataSerializer},
        operation_id="people_my_emergency_contacts_update",
    )  # fmt: skip
    def put(self, request: Request, person_id: uuid.UUID) -> Response:
        rows = _valid(m.MyEmergencyWriteSerializer, request)["contacts"]
        self_service.save_emergency_contacts(
            actor_id(request), person_id, [services.EmergencyContactInput(**r) for r in rows]
        )
        return _mine(request, person_id)


class MyChangeView(MyDataView):
    @extend_schema(
        tags=TAG, request={"multipart/form-data": m.ChangeWriteSerializer}, responses={201: m.MyDataSerializer},
        operation_id="people_my_change_create",
    )  # fmt: skip
    def post(self, request: Request, person_id: uuid.UUID) -> Response:
        data = _valid(m.ChangeWriteSerializer, request)
        file = data.pop("file", None)
        kind = data.pop("proof_kind", "")
        self_service.request_change(
            actor_id(request), person_id, data, proof_kind=kind, proof=_upload(file) if file else None
        )
        response = _mine(request, person_id)
        response.status_code = status.HTTP_201_CREATED
        return response


class MyChangeCancelView(MyDataView):
    @extend_schema(tags=TAG, request=None, responses={204: None}, operation_id="people_my_change_cancel")
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        self_service.cancel_change(actor_id(request), request_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyAddressLookupView(MyDataView):
    """Mesma consulta de CEP do cadastro, com limite por usuário: a porta chama um serviço externo."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "address_lookup"

    @extend_schema(
        tags=TAG, responses={200: AddressLookupSerializer, 404: None}, operation_id="people_my_address_lookup"
    )
    def get(self, request: Request, postal_code: str) -> Response:
        info = lookup_address(re.sub(r"\D", "", postal_code)[:8])
        if info is None:
            raise NotFoundError("CEP não encontrado; preencha o endereço manualmente.", code="postal_code_not_found")
        return Response(AddressLookupSerializer(info).data)


# ------------------------------------------------------------------ Secretaria


def _rows(items: list[PersonChangeRequest]) -> list[dict[str, Any]]:
    ids = [i.person_id for i in items]
    numbers = dict(Student.objects.filter(person_id__in=ids).values_list("person_id", "registration_number"))
    wards: dict[uuid.UUID, list[str]] = defaultdict(list)
    for link in GuardianshipLink.objects.select_related("student__person").filter(guardian_id__in=ids):
        wards[link.guardian_id].append(link.student.person.display_name)
    return [
        {
            "id": i.id,
            "person_id": i.person_id,
            "person_name": i.person.display_name,
            "registration_number": numbers.get(i.person_id),
            "wards": sorted(wards[i.person_id]),
            "requester_name": i.requester.display_name,
            "is_self": i.requester_id == i.person_id,
            "field_names": i.field_names,
            "status": i.status,
            "created_at": i.created_at,
            "decided_at": i.decided_at,
        }
        for i in items
    ]


def _detail(request: Request, request_id: uuid.UUID) -> Response:
    item = self_service.get_change_request(request_id)
    show_identity = _has(request, IDENTITY)

    def shown(name: str, value: Any) -> str | None:
        text = _text(value)
        return text if show_identity or name not in MASKED else mask_document(text)

    pending = item.status == Status.PENDING
    document = item.document if item.document and _can_see_document(request, item.document.kind) else None
    body = {
        **_rows([item])[0],
        "values": [
            {"field": f, "current": shown(f, getattr(item.person, f)), "requested": shown(f, item.changes.get(f))}
            for f in item.field_names
        ]
        if pending
        else [],
        "requester_is_entitled": self_service.requester_is_entitled(item),
        "decided_by_name": user_display([item.decided_by]).get(item.decided_by, "") if item.decided_by else "",
        "rejection_reason": item.rejection_reason,
    }
    data = dict(m.ChangeRequestDetailSerializer({**body, "document": None}).data)
    data["document"] = _documents_payload([document])[0] if document else None
    return Response(data, headers=NO_STORE)


class ChangeRequestListView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("status", str, enum=FILTERS)],
        responses={200: paginated_schema("PersonChangePage", m.ChangeRequestRowSerializer)},
        operation_id="people_change_requests",
    )
    def get(self, request: Request) -> Response:
        wanted = request.query_params.get("status") or "pending"
        if wanted not in FILTERS:
            raise DomainError("Parâmetro inválido.", code="validation_error", errors={"status": ["Valor inválido."]})
        qs = PersonChangeRequest.objects.select_related("person", "requester").filter(
            person__anonymized_at__isnull=True
        )
        if wanted == "pending":
            qs = qs.filter(status=Status.PENDING).order_by("created_at")
        else:
            qs = qs.filter(status__in=[Status.APPROVED, Status.REJECTED]).order_by("-decided_at")
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self) or []
        response = paginator.get_paginated_response(m.ChangeRequestRowSerializer(_rows(page), many=True).data)
        response["Cache-Control"] = "no-store"
        return response


class ChangeRequestSummaryView(PeopleView):
    required_permission = MANAGE

    @extend_schema(tags=TAG, responses={200: m.ChangeSummarySerializer}, operation_id="people_change_requests_summary")
    def get(self, request: Request) -> Response:
        waiting = PersonChangeRequest.objects.filter(status=Status.PENDING, person__anonymized_at__isnull=True)
        return Response(
            m.ChangeSummarySerializer(waiting.aggregate(pending=Count("id"), oldest_at=Min("created_at"))).data
        )


class ChangeRequestDetailView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, responses={200: m.ChangeRequestDetailSerializer}, operation_id="people_change_request"
    )  # fmt: skip
    def get(self, request: Request, request_id: uuid.UUID) -> Response:
        return _detail(request, request_id)


class ChangeRequestApproveView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=None, responses={200: m.ChangeRequestDetailSerializer},
        operation_id="people_change_request_approve",
    )  # fmt: skip
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        self_service.approve_change(request_id, actor_id=actor_id(request))
        return _detail(request, request_id)


class ChangeRequestRejectView(PeopleView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=m.ChangeRejectSerializer, responses={200: m.ChangeRequestDetailSerializer},
        operation_id="people_change_request_reject",
    )  # fmt: skip
    def post(self, request: Request, request_id: uuid.UUID) -> Response:
        reason = _valid(m.ChangeRejectSerializer, request)["reason"]
        self_service.reject_change(request_id, reason=reason, actor_id=actor_id(request))
        return _detail(request, request_id)
