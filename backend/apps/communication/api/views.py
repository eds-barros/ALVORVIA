"""API da comunicação: ``/api/v1/communication/`` (RF-COM-001 a 003).

Autorização:
- comunicados: escopo por unidade (ABAC) com ``communication.announcement.view``/``manage``. Um
  comunicado é visível a quem tem a permissão em todas as unidades do público; público sem
  unidade (todas) exige escopo global. Fora do escopo, 404;
- caixa de entrada e preferências: o próprio usuário autenticado, sem permissão adicional;
- modelos de mensagem: ``communication.template.manage``;
- tudo exige o módulo ``communication`` contratado (RF-PLT-004).
"""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Count, F, Q, QuerySet
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import HasPermission, ModuleEnabled, can_access_unit, request_access, visible_roles
from apps.communication import services
from apps.communication.api import serializers as s
from apps.communication.models import Announcement, AnnouncementRecipient, MessageTemplate
from apps.communication.webpush import vapid_keys
from apps.core.api.pagination import PAGE_PARAMS, paged, paginated_schema
from apps.core.api.request import actor_id, tenant_of
from apps.core.exceptions import NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import open_class_groups
from apps.identity.interfaces import user_display
from apps.institution.interfaces import active_units, unit_names

TAG = ["communication"]
VIEW = "communication.announcement.view"
MANAGE = "communication.announcement.manage"
TEMPLATES = "communication.template.manage"
NO_CONTENT = {204: None}
LIST_LIMIT = 500


MODULE = "communication"


class CommunicationView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled, HasPermission]
    required_module = MODULE


# Recursos do próprio usuário: exigem só o módulo contratado.
class OwnView(APIView):
    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = MODULE


def _valid(serializer_class: type, request: Request) -> dict[str, Any]:
    data = serializer_class(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


def _scoped(request: Request, permission: str) -> QuerySet[Announcement]:
    access = request_access(request)
    qs: QuerySet[Announcement] = Announcement.objects.annotate(
        read_total=Count("recipients", filter=Q(recipients__read_at__isnull=False)),
        ack_total=Count("recipients", filter=Q(recipients__acknowledged_at__isnull=False)),
    )
    if not access.has(permission):
        return qs.none()
    units = access.units_for(permission)
    if units is None:
        return qs
    return qs.exclude(unit_ids=[]).filter(unit_ids__contained_by=list(units))


def _in_scope(request: Request, announcement_id: uuid.UUID, permission: str) -> Announcement:
    announcement = _scoped(request, permission).filter(id=announcement_id).first()
    if announcement is None:
        raise NotFoundError("Comunicado não encontrado.", code="announcement_not_found")
    return announcement


def _require_targets(request: Request, data: services.AnnouncementInput) -> None:
    units = services.target_units(data)
    targets: list[uuid.UUID | None] = list(units) or [None]
    for unit_id in targets:
        if not can_access_unit(request, MANAGE, unit_id):
            raise PermissionDeniedError("Você não tem permissão para esse público.", code="unit_out_of_scope")


def _detail(request: Request, announcement_id: uuid.UUID, code: int = status.HTTP_200_OK) -> Response:
    announcement = _in_scope(request, announcement_id, VIEW)
    context = {"unit_names": unit_names(announcement.unit_ids)}
    return Response(s.AnnouncementSerializer(announcement, context=context).data, status=code)


class AnnouncementListView(CommunicationView):
    permission_map = {"GET": VIEW, "POST": MANAGE}

    @extend_schema(
        tags=TAG, responses={200: s.AnnouncementSerializer(many=True)}, operation_id="communication_announcements_list"
    )
    def get(self, request: Request) -> Response:
        qs = _scoped(request, VIEW)
        wanted = request.query_params.get("status")
        if wanted in Announcement.Status.values:
            qs = qs.filter(status=wanted)
        rows = list(qs.order_by("-created_at")[:LIST_LIMIT])
        names = unit_names({u for row in rows for u in row.unit_ids})
        return Response(s.AnnouncementSerializer(rows, many=True, context={"unit_names": names}).data)

    @extend_schema(
        tags=TAG,
        request=s.AnnouncementWriteSerializer,
        responses={201: s.AnnouncementSerializer},
        operation_id="communication_announcements_create",
    )
    def post(self, request: Request) -> Response:
        data = services.AnnouncementInput(**_valid(s.AnnouncementWriteSerializer, request))
        _require_targets(request, data)
        announcement = services.create_announcement(data, actor_id=actor_id(request))
        return _detail(request, announcement.id, status.HTTP_201_CREATED)


class AnnouncementDetailView(CommunicationView):
    permission_map = {"GET": VIEW, "PUT": MANAGE, "DELETE": MANAGE}

    @extend_schema(
        tags=TAG, responses={200: s.AnnouncementSerializer}, operation_id="communication_announcements_retrieve"
    )
    def get(self, request: Request, announcement_id: uuid.UUID) -> Response:
        return _detail(request, announcement_id)

    @extend_schema(
        tags=TAG,
        request=s.AnnouncementWriteSerializer,
        responses={200: s.AnnouncementSerializer},
        operation_id="communication_announcements_update",
    )
    def put(self, request: Request, announcement_id: uuid.UUID) -> Response:
        _in_scope(request, announcement_id, MANAGE)
        data = services.AnnouncementInput(**_valid(s.AnnouncementWriteSerializer, request))
        _require_targets(request, data)
        services.update_announcement(announcement_id, data, actor_id=actor_id(request))
        return _detail(request, announcement_id)

    @extend_schema(tags=TAG, responses=NO_CONTENT, operation_id="communication_announcements_destroy")
    def delete(self, request: Request, announcement_id: uuid.UUID) -> Response:
        _in_scope(request, announcement_id, MANAGE)
        services.delete_announcement(announcement_id, actor_id=actor_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class AnnouncementPublishView(CommunicationView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=None,
        responses={200: s.AnnouncementSerializer},
        operation_id="communication_announcements_publish",
    )
    def post(self, request: Request, announcement_id: uuid.UUID) -> Response:
        _in_scope(request, announcement_id, MANAGE)
        services.publish_announcement(announcement_id, actor_id=actor_id(request))
        return _detail(request, announcement_id)


class AnnouncementArchiveView(CommunicationView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=None,
        responses={200: s.AnnouncementSerializer},
        operation_id="communication_announcements_archive",
    )
    def post(self, request: Request, announcement_id: uuid.UUID) -> Response:
        _in_scope(request, announcement_id, MANAGE)
        services.archive_announcement(announcement_id, actor_id=actor_id(request))
        return _detail(request, announcement_id)


class AnnouncementRecipientsView(CommunicationView):
    """Acompanhamento de leitura e confirmação por destinatário."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG,
        parameters=PAGE_PARAMS,
        responses={200: paginated_schema("RecipientPage", s.RecipientStatusSerializer)},
        operation_id="communication_announcements_recipients",
    )
    def get(self, request: Request, announcement_id: uuid.UUID) -> Response:
        _in_scope(request, announcement_id, VIEW)
        qs = AnnouncementRecipient.objects.filter(announcement_id=announcement_id)

        def rows(page: list[AnnouncementRecipient]) -> Any:
            names = user_display([r.user_id for r in page])
            return s.RecipientStatusSerializer(page, many=True, context={"user_names": names}).data

        # Quem ainda não leu vem primeiro: é quem a escola precisa procurar.
        return paged(self, request, qs.order_by(F("read_at").desc(nulls_first=True), "id"), rows)


class AudiencePreviewView(CommunicationView):
    """Quantos destinatários o público escolhido alcança hoje."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG,
        request=s.AnnouncementWriteSerializer,
        responses={200: s.AudiencePreviewSerializer},
        operation_id="communication_audience_preview",
    )
    def post(self, request: Request) -> Response:
        # Corpo que não é objeto segue adiante, para o serializer recusar.
        payload = {"title": "-", "body": "-", **request.data} if isinstance(request.data, dict) else request.data
        serializer = s.AnnouncementWriteSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        data = services.AnnouncementInput(**serializer.validated_data)
        _require_targets(request, data)
        total = len(services.resolve_audience(data, tenant_of(request).id, timezone.localdate()))
        return Response({"recipients": total})


class AudienceOptionsView(CommunicationView):
    """Unidades, perfis e turmas que o usuário pode usar no público de um comunicado."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG, responses={200: s.AudienceOptionsSerializer}, operation_id="communication_audience_options"
    )
    def get(self, request: Request) -> Response:
        allowed = request_access(request).units_for(MANAGE)
        units = [(u, n) for u, n in active_units() if allowed is None or u in allowed]
        groups = open_class_groups(None if allowed is None else list(allowed))
        roles = [(c, n) for c, n in visible_roles() if c != "support"]
        return Response(
            {
                "units": [{"id": str(u), "name": n} for u, n in units],
                "roles": [{"id": c, "name": n} for c, n in roles],
                "class_groups": [{"id": g, "unit_id": u, "name": n} for g, u, n in groups],
            }
        )


# ------------------------------------------------------------------ caixa de entrada do usuário


class InboxView(OwnView):
    @extend_schema(tags=TAG, responses={200: s.InboxItemSerializer(many=True)}, operation_id="communication_inbox")
    def get(self, request: Request) -> Response:
        rows = list(services.inbox(actor_id(request))[:200])
        return Response(s.InboxItemSerializer(rows, many=True).data)


class InboxSummaryView(OwnView):
    @extend_schema(tags=TAG, responses={200: s.InboxSummarySerializer}, operation_id="communication_inbox_summary")
    def get(self, request: Request) -> Response:
        totals = services.inbox(actor_id(request)).aggregate(
            unread=Count("id", filter=Q(read_at__isnull=True)),
            pending_ack=Count("id", filter=Q(announcement__requires_ack=True, acknowledged_at__isnull=True)),
        )
        return Response(totals)


class InboxReadView(OwnView):
    @extend_schema(
        tags=TAG, request=None, responses={200: s.InboxItemSerializer}, operation_id="communication_inbox_read"
    )
    def post(self, request: Request, announcement_id: uuid.UUID) -> Response:
        row = services.mark_read(announcement_id, actor_id(request))
        return Response(s.InboxItemSerializer(row).data)


class InboxAcknowledgeView(OwnView):
    @extend_schema(
        tags=TAG, request=None, responses={200: s.InboxItemSerializer}, operation_id="communication_inbox_acknowledge"
    )
    def post(self, request: Request, announcement_id: uuid.UUID) -> Response:
        row = services.acknowledge(announcement_id, actor_id(request))
        return Response(s.InboxItemSerializer(row).data)


class PreferencesView(OwnView):
    @extend_schema(
        tags=TAG, responses={200: s.PreferenceSerializer(many=True)}, operation_id="communication_preferences_list"
    )
    def get(self, request: Request) -> Response:
        return Response(s.PreferenceSerializer(services.preferences(actor_id(request)), many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.PreferenceSerializer,
        responses={200: s.PreferenceSerializer(many=True)},
        operation_id="communication_preferences_update",
    )
    def put(self, request: Request) -> Response:
        data = _valid(s.PreferenceSerializer, request)
        user = actor_id(request)
        services.set_preference(user, data["category"], data["channel"], enabled=data["enabled"])
        return Response(s.PreferenceSerializer(services.preferences(user), many=True).data)


# ------------------------------------------------------------------ push (C3.2)


class PushConfigView(OwnView):
    @extend_schema(tags=TAG, responses={200: s.PushConfigSerializer}, operation_id="communication_push_config")
    def get(self, request: Request) -> Response:
        keys = vapid_keys()
        return Response({"enabled": keys is not None, "public_key": keys.public_key if keys else ""})


class PushSubscriptionView(OwnView):
    @extend_schema(
        tags=TAG,
        request=s.PushSubscriptionSerializer,
        responses=NO_CONTENT,
        operation_id="communication_push_subscribe",
    )
    def post(self, request: Request) -> Response:
        data = _valid(s.PushSubscriptionSerializer, request)
        services.subscribe_push(
            actor_id(request),
            data["endpoint"],
            data["keys"]["p256dh"],
            data["keys"]["auth"],
            request.headers.get("User-Agent", ""),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        tags=TAG,
        request=s.PushUnsubscribeSerializer,
        responses=NO_CONTENT,
        operation_id="communication_push_unsubscribe",
    )
    def delete(self, request: Request) -> Response:
        data = _valid(s.PushUnsubscribeSerializer, request)
        services.unsubscribe_push(actor_id(request), data["endpoint"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ modelos de mensagem


class TemplateListView(CommunicationView):
    required_permission = TEMPLATES

    @extend_schema(
        tags=TAG, responses={200: s.MessageTemplateSerializer(many=True)}, operation_id="communication_templates_list"
    )
    def get(self, request: Request) -> Response:
        return Response(s.MessageTemplateSerializer(MessageTemplate.objects.order_by("name"), many=True).data)

    @extend_schema(
        tags=TAG,
        request=s.MessageTemplateWriteSerializer,
        responses={201: s.MessageTemplateSerializer},
        operation_id="communication_templates_create",
    )
    def post(self, request: Request) -> Response:
        data = services.TemplateInput(**_valid(s.MessageTemplateWriteSerializer, request))
        template = services.create_template(data, actor_id=actor_id(request))
        return Response(s.MessageTemplateSerializer(template).data, status=status.HTTP_201_CREATED)


class TemplateDetailView(CommunicationView):
    required_permission = TEMPLATES

    @extend_schema(
        tags=TAG,
        request=s.MessageTemplateWriteSerializer,
        responses={200: s.MessageTemplateSerializer},
        operation_id="communication_templates_update",
    )
    def put(self, request: Request, template_id: uuid.UUID) -> Response:
        data = services.TemplateInput(**_valid(s.MessageTemplateWriteSerializer, request))
        template = services.update_template(template_id, data, actor_id=actor_id(request))
        return Response(s.MessageTemplateSerializer(template).data)
