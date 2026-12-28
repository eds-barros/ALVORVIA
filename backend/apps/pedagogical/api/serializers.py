"""Serializers das ocorrências."""

from __future__ import annotations

from rest_framework import serializers

from apps.pedagogical.models import Occurrence, OccurrenceAcknowledgement, OccurrenceType

TEXT_MAX = 4000
REASON_MAX = 500


class OccurrenceTypeInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=80)
    severity = serializers.ChoiceField(OccurrenceType.Severity.choices)
    is_active = serializers.BooleanField(default=True)


class OccurrenceTypeSerializer(OccurrenceTypeInputSerializer):
    id = serializers.UUIDField()


class OccurrenceStudentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()
    registration_number = serializers.CharField()
    class_group_name = serializers.CharField(allow_blank=True)


class OccurrenceUpdateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    type_id = serializers.UUIDField()
    occurred_on = serializers.DateField()
    occurred_at_time = serializers.TimeField(required=False, allow_null=True, format="%H:%M")
    description = serializers.CharField(max_length=TEXT_MAX)


class OccurrenceInputSerializer(OccurrenceUpdateSerializer):
    student_id = serializers.UUIDField()


class OccurrencePublishSerializer(serializers.Serializer):  # type: ignore[type-arg]
    measure = serializers.ChoiceField(Occurrence.Measure.choices)
    family_message = serializers.CharField(max_length=TEXT_MAX)
    requires_acknowledgement = serializers.BooleanField(default=True)
    suspension_start = serializers.DateField(required=False, allow_null=True)
    suspension_end = serializers.DateField(required=False, allow_null=True)


class OccurrenceReasonSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=REASON_MAX)


class OccurrenceInPersonSerializer(serializers.Serializer):  # type: ignore[type-arg]
    person_name = serializers.CharField(max_length=150)
    note = serializers.CharField(max_length=REASON_MAX)


class OccurrenceSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    student_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField(allow_blank=True)
    unit_name = serializers.CharField()
    class_group_name = serializers.CharField(allow_blank=True)
    type_id = serializers.UUIDField()
    type_name = serializers.CharField()
    severity = serializers.ChoiceField(OccurrenceType.Severity.choices)
    occurred_on = serializers.DateField()
    status = serializers.ChoiceField(Occurrence.Status.choices)
    measure = serializers.ChoiceField(Occurrence.Measure.choices, allow_blank=True)
    requires_acknowledgement = serializers.BooleanField()
    acknowledged = serializers.BooleanField()
    is_late = serializers.BooleanField(help_text="Passou do prazo de ciência")
    published_at = serializers.DateTimeField(allow_null=True)
    recorded_by_name = serializers.CharField(allow_blank=True)


class OccurrenceAckSerializer(serializers.Serializer):  # type: ignore[type-arg]
    channel = serializers.ChoiceField(OccurrenceAcknowledgement.Channel.choices)
    person_name = serializers.CharField()
    note = serializers.CharField(allow_blank=True)
    created_at = serializers.DateTimeField()


class OccurrenceDetailSerializer(OccurrenceSerializer):
    occurred_at_time = serializers.TimeField(allow_null=True, format="%H:%M")
    description = serializers.CharField()
    suspension_start = serializers.DateField(allow_null=True)
    suspension_end = serializers.DateField(allow_null=True)
    family_message = serializers.CharField(allow_blank=True)
    closed_reason = serializers.CharField(allow_blank=True)
    decided_by_name = serializers.CharField(allow_blank=True)
    cancelled_by_name = serializers.CharField(allow_blank=True)
    created_at = serializers.DateTimeField()
    acknowledgements = OccurrenceAckSerializer(many=True)
    can_edit = serializers.BooleanField()
    can_manage = serializers.BooleanField()


class OccurrenceSummarySerializer(serializers.Serializer):  # type: ignore[type-arg]
    open = serializers.IntegerField(help_text="Em análise")
    awaiting = serializers.IntegerField(help_text="Comunicadas, sem ciência")
    late = serializers.IntegerField(help_text="Sem ciência e fora do prazo")


class PortalOccurrenceSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    occurred_on = serializers.DateField()
    type_name = serializers.CharField()
    status = serializers.ChoiceField(Occurrence.Status.choices)
    measure = serializers.ChoiceField(Occurrence.Measure.choices)
    suspension_start = serializers.DateField(allow_null=True)
    suspension_end = serializers.DateField(allow_null=True)
    family_message = serializers.CharField()
    published_at = serializers.DateTimeField()
    requires_acknowledgement = serializers.BooleanField()
    acknowledged_at = serializers.DateTimeField(allow_null=True, help_text="Ciência desta pessoa")
    can_acknowledge = serializers.BooleanField()
