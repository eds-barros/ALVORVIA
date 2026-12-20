"""Serializers da comunicação (``/api/v1/communication/``)."""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.communication.models import Announcement, AnnouncementRecipient, Category, Channel


class AnnouncementSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    title = serializers.CharField()
    body = serializers.CharField()
    status = serializers.ChoiceField(choices=Announcement.Status.choices)
    unit_ids = serializers.ListField(child=serializers.UUIDField())
    unit_names = serializers.SerializerMethodField()
    role_codes = serializers.ListField(child=serializers.CharField())
    class_group_ids = serializers.ListField(child=serializers.UUIDField())
    requires_ack = serializers.BooleanField()
    send_email = serializers.BooleanField()
    expires_on = serializers.DateField(allow_null=True)
    published_at = serializers.DateTimeField(allow_null=True)
    recipients_total = serializers.IntegerField()
    read_total = serializers.SerializerMethodField()
    ack_total = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_unit_names(self, obj: Announcement) -> list[str]:
        names: dict[Any, str] = self.context.get("unit_names", {})
        return [names.get(u, "") for u in obj.unit_ids]

    def get_read_total(self, obj: Announcement) -> int:
        return int(getattr(obj, "read_total", 0) or 0)

    def get_ack_total(self, obj: Announcement) -> int:
        return int(getattr(obj, "ack_total", 0) or 0)


class AnnouncementWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    title = serializers.CharField(max_length=160)
    body = serializers.CharField(max_length=20_000)
    unit_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    role_codes = serializers.ListField(child=serializers.CharField(max_length=40), required=False, default=list)
    class_group_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    requires_ack = serializers.BooleanField(required=False, default=False)
    send_email = serializers.BooleanField(required=False, default=True)
    expires_on = serializers.DateField(required=False, allow_null=True, default=None)


class AudiencePreviewSerializer(serializers.Serializer):  # type: ignore[type-arg]
    recipients = serializers.IntegerField()


class RecipientStatusSerializer(serializers.Serializer):  # type: ignore[type-arg]
    user_id = serializers.UUIDField()
    display_name = serializers.SerializerMethodField()
    read_at = serializers.DateTimeField(allow_null=True)
    acknowledged_at = serializers.DateTimeField(allow_null=True)

    def get_display_name(self, obj: AnnouncementRecipient) -> str:
        names: dict[Any, str] = self.context.get("user_names", {})
        return names.get(obj.user_id, "")


class InboxItemSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField(source="announcement.id")
    title = serializers.CharField(source="announcement.title")
    body = serializers.CharField(source="announcement.body")
    published_at = serializers.DateTimeField(source="announcement.published_at")
    requires_ack = serializers.BooleanField(source="announcement.requires_ack")
    read_at = serializers.DateTimeField(allow_null=True)
    acknowledged_at = serializers.DateTimeField(allow_null=True)


class InboxSummarySerializer(serializers.Serializer):  # type: ignore[type-arg]
    unread = serializers.IntegerField()
    pending_ack = serializers.IntegerField()


class PreferenceSerializer(serializers.Serializer):  # type: ignore[type-arg]
    category = serializers.ChoiceField(choices=Category.choices)
    channel = serializers.ChoiceField(choices=Channel.choices)
    enabled = serializers.BooleanField()


class MessageTemplateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()
    channel = serializers.ChoiceField(choices=Channel.choices)
    subject = serializers.CharField(allow_blank=True)
    body = serializers.CharField()
    is_active = serializers.BooleanField()


class MessageTemplateWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.RegexField(r"^[a-z0-9][a-z0-9._-]*$", max_length=60)
    name = serializers.CharField(max_length=120)
    channel = serializers.ChoiceField(choices=Channel.choices)
    subject = serializers.CharField(max_length=200, allow_blank=True, required=False, default="")
    body = serializers.CharField(max_length=20_000)
    is_active = serializers.BooleanField(required=False, default=True)


class AudienceOptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.CharField()
    name = serializers.CharField()


class AudienceClassGroupSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    unit_id = serializers.UUIDField()
    name = serializers.CharField()


class AudienceOptionsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    units = AudienceOptionSerializer(many=True)
    roles = AudienceOptionSerializer(many=True)
    class_groups = AudienceClassGroupSerializer(many=True)


class PushConfigSerializer(serializers.Serializer):  # type: ignore[type-arg]
    enabled = serializers.BooleanField()
    public_key = serializers.CharField(allow_blank=True)


class PushKeysSerializer(serializers.Serializer):  # type: ignore[type-arg]
    p256dh = serializers.CharField(max_length=200)
    auth = serializers.CharField(max_length=60)


class PushSubscriptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    endpoint = serializers.URLField(max_length=1000)
    keys = PushKeysSerializer()


class PushUnsubscribeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    endpoint = serializers.URLField(max_length=1000)
