"""Serializers da API de matrícula."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.enrollment.models import Enrollment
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
