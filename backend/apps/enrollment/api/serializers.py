"""Serializers da API de matrícula."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.enrollment.models import Contract, Enrollment, Holder
from apps.enrollment.services import REASON_MAX


class EnrollmentSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    student_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    academic_period_id = serializers.UUIDField()
    period_name = serializers.CharField()
    class_group_id = serializers.UUIDField(allow_null=True)
    class_group_name = serializers.CharField()
    financial_guardian_id = serializers.UUIDField()
    financial_guardian_name = serializers.CharField()
    kind = serializers.ChoiceField(choices=Enrollment.Kind.choices)
    status = serializers.ChoiceField(choices=Enrollment.Status.choices)
    over_capacity = serializers.BooleanField()
    over_capacity_reason = serializers.CharField()
    notes = serializers.CharField()
    sections_total = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    confirmed_at = serializers.DateTimeField(allow_null=True)
    cancelled_at = serializers.DateTimeField(allow_null=True)
    cancel_reason = serializers.CharField()
    contract_status = serializers.ChoiceField(choices=Contract.Status.choices, allow_null=True)


class EnrollmentWriteSerializer(serializers.Serializer[Any]):
    student_id = serializers.UUIDField()
    class_group_id = serializers.UUIDField()
    financial_guardian_id = serializers.UUIDField()
    over_capacity_reason = serializers.CharField(required=False, allow_blank=True, max_length=REASON_MAX, default="")
    notes = serializers.CharField(required=False, allow_blank=True, max_length=REASON_MAX, default="")


class CancelSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=REASON_MAX)


class ClassGroupOccupancySerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    level_name = serializers.CharField()
    program_name = serializers.CharField()
    education_level = serializers.CharField()
    status = serializers.CharField()
    capacity = serializers.IntegerField()
    taken = serializers.IntegerField()
    available = serializers.IntegerField()


class StudentOptionSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    registration_number = serializers.CharField()
    unit_id = serializers.UUIDField()
    status = serializers.CharField()
    is_complete = serializers.BooleanField()


class GuardianOptionSerializer(serializers.Serializer[Any]):
    person_id = serializers.UUIDField()
    name = serializers.CharField()
    relationship = serializers.CharField()
    is_default = serializers.BooleanField()


class DocumentStatusSerializer(serializers.Serializer[Any]):
    requirement_id = serializers.UUIDField()
    kind = serializers.CharField()
    kind_label = serializers.CharField()
    holder = serializers.ChoiceField(choices=Holder.choices)
    person_id = serializers.UUIDField()
    person_name = serializers.CharField()
    status = serializers.CharField(help_text="missing, pending, rejected, expired, verified ou waived")
    reason = serializers.CharField()


class ContractSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=Contract.Status.choices)
    is_electronic = serializers.BooleanField()
    template_version = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    sent_at = serializers.DateTimeField(allow_null=True)
    expires_at = serializers.DateTimeField(allow_null=True)
    signed_at = serializers.DateTimeField(allow_null=True)
    cancel_reason = serializers.CharField()


class RequirementsSerializer(serializers.Serializer[Any]):
    documents_required = serializers.BooleanField()
    contract_required = serializers.BooleanField()
    pending = serializers.ListField(child=serializers.CharField())
    documents = DocumentStatusSerializer(many=True)
    contracts = ContractSerializer(many=True)
    has_template = serializers.BooleanField()
    electronic_available = serializers.BooleanField()
    can_simulate = serializers.BooleanField()


class ContractCreateSerializer(serializers.Serializer[Any]):
    electronic = serializers.BooleanField()


class SignedFileSerializer(serializers.Serializer[Any]):
    file = serializers.FileField()


class SimulateSerializer(serializers.Serializer[Any]):
    refuse = serializers.BooleanField(default=False)


class ContractDownloadSerializer(serializers.Serializer[Any]):
    url = serializers.CharField()
    expires_in = serializers.IntegerField()
    filename = serializers.CharField()


class DocumentRequirementSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField(read_only=True)
    kind = serializers.CharField(max_length=20)
    kind_label = serializers.CharField(read_only=True)
    holder = serializers.ChoiceField(choices=Holder.choices)
    program_id = serializers.UUIDField(allow_null=True, default=None)
    program_name = serializers.CharField(read_only=True)


class LabeledOptionSerializer(serializers.Serializer[Any]):
    value = serializers.CharField()
    label = serializers.CharField()  # type: ignore[assignment]


class RequirementSettingsSerializer(serializers.Serializer[Any]):
    requirements = DocumentRequirementSerializer(many=True)
    kinds = LabeledOptionSerializer(many=True)


class ContractTemplateSerializer(serializers.Serializer[Any]):
    version = serializers.IntegerField(read_only=True, help_text="0 enquanto não houver modelo publicado")
    title = serializers.CharField(max_length=150)
    body = serializers.CharField(max_length=100_000)
    published_at = serializers.DateTimeField(read_only=True, allow_null=True)
    fields_available = LabeledOptionSerializer(many=True, read_only=True)
