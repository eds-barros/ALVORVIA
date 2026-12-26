"""Contratos da API de privacidade."""

from __future__ import annotations

from rest_framework import serializers

from apps.privacy.models import DataSubjectRequest, DataSubjectRequestEvent

KIND = DataSubjectRequest.Kind.choices
STATUS = DataSubjectRequest.Status.choices


class RequestRowSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    protocol = serializers.CharField()
    kind = serializers.ChoiceField(choices=KIND)
    status = serializers.ChoiceField(choices=STATUS)
    channel = serializers.ChoiceField(choices=DataSubjectRequest.Channel.choices)
    subject_name = serializers.CharField()
    created_at = serializers.DateTimeField()
    due_date = serializers.DateField()
    is_overdue = serializers.BooleanField()
    closed_at = serializers.DateTimeField(allow_null=True)


class RequestStepSerializer(serializers.Serializer):  # type: ignore[type-arg]
    kind = serializers.ChoiceField(choices=DataSubjectRequestEvent.Kind.choices)
    title = serializers.CharField()
    note = serializers.CharField(allow_blank=True)
    actor_name = serializers.CharField(allow_blank=True, help_text="Vazio quando foi o sistema")
    created_at = serializers.DateTimeField()


class ErasureSummarySerializer(serializers.Serializer):  # type: ignore[type-arg]
    removed = serializers.ListField(child=serializers.CharField())
    kept = serializers.ListField(child=serializers.CharField())


class RequestDetailSerializer(RequestRowSerializer):
    subject_person_id = serializers.UUIDField()
    subject_exists = serializers.BooleanField(help_text="Falso depois da eliminação")
    requester_name = serializers.CharField(allow_blank=True, help_text="Vazio nos pedidos recebidos pela escola")
    requester_is_entitled = serializers.BooleanField(help_text="Falso se o vínculo com o titular deixou de valer")
    details = serializers.CharField(allow_blank=True)
    resolution = serializers.CharField(allow_blank=True)
    has_report = serializers.BooleanField()
    result_expires_at = serializers.DateTimeField(allow_null=True)
    erased_at = serializers.DateTimeField(allow_null=True)
    erasure = ErasureSummarySerializer(allow_null=True)
    review_notes = serializers.ListField(child=serializers.CharField(), help_text="Avisos para quem atende")
    blockers = serializers.ListField(child=serializers.CharField(), help_text="O que impede a eliminação")
    retentions = serializers.ListField(child=serializers.CharField(), help_text="O que será mantido (AV-09)")
    events = RequestStepSerializer(many=True)


class RequestCreateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    person_id = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=KIND)
    details = serializers.CharField(max_length=2000, allow_blank=True, default="")


class ReasonSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=300)


class ResolutionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    resolution = serializers.CharField(max_length=4000)


class RequestSummarySerializer(serializers.Serializer):  # type: ignore[type-arg]
    running = serializers.IntegerField()
    overdue = serializers.IntegerField()
    next_due_date = serializers.DateField(allow_null=True)


class FileSerializer(serializers.Serializer):  # type: ignore[type-arg]
    url = serializers.CharField()
    expires_in = serializers.IntegerField()
    filename = serializers.CharField()


class TermWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    purpose = serializers.CharField(max_length=80)
    body = serializers.CharField(max_length=10_000)


class TermSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    purpose = serializers.CharField()
    version = serializers.IntegerField()
    body = serializers.CharField()
    published_at = serializers.DateTimeField()
    is_active = serializers.BooleanField()
    active_consents = serializers.IntegerField()
    revoked_consents = serializers.IntegerField()


class ConsentRowSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    subject_name = serializers.CharField()
    granted_by_name = serializers.CharField()
    granted_at = serializers.DateTimeField()
    revoked_at = serializers.DateTimeField(allow_null=True)


class PortalSubjectSerializer(serializers.Serializer):  # type: ignore[type-arg]
    person_id = serializers.UUIDField()
    name = serializers.CharField()
    is_self = serializers.BooleanField()


class PortalRequestSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    protocol = serializers.CharField()
    kind = serializers.ChoiceField(choices=KIND)
    status = serializers.ChoiceField(choices=STATUS)
    subject_name = serializers.CharField()
    created_at = serializers.DateTimeField()
    due_date = serializers.DateField()
    closed_at = serializers.DateTimeField(allow_null=True)
    resolution = serializers.CharField(allow_blank=True)
    can_download = serializers.BooleanField()
    result_expires_at = serializers.DateTimeField(allow_null=True)


class PortalConsentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    term_id = serializers.UUIDField()
    purpose = serializers.CharField()
    version = serializers.IntegerField()
    body = serializers.CharField()
    is_active = serializers.BooleanField(help_text="Falso: não é mais oferecido, mas pode ser revogado")
    person_id = serializers.UUIDField()
    subject_name = serializers.CharField()
    consent_id = serializers.UUIDField(allow_null=True, help_text="Nulo: ainda não aceitou esta versão")
    granted_at = serializers.DateTimeField(allow_null=True)


class PortalPrivacySerializer(serializers.Serializer):  # type: ignore[type-arg]
    subjects = PortalSubjectSerializer(many=True)
    request_days = serializers.IntegerField()
    requests = PortalRequestSerializer(many=True)
    consents = PortalConsentSerializer(many=True)


class GrantSerializer(serializers.Serializer):  # type: ignore[type-arg]
    term_id = serializers.UUIDField()
    person_id = serializers.UUIDField()
