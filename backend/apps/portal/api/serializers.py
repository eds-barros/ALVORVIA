"""Serializers do portal (``/api/v1/portal/``)."""

from __future__ import annotations

from rest_framework import serializers


class PortalStudentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()
    registration_number = serializers.CharField()
    unit_name = serializers.CharField()
    status = serializers.CharField()
    relationship = serializers.CharField()
    is_financial = serializers.BooleanField()
    is_payer = serializers.BooleanField(help_text="Tem parcelas deste aluno em nome do usuário (HU-POR-002)")


class PortalInstitutionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField()
    domain = serializers.CharField()
    current = serializers.BooleanField()


class PortalContextSerializer(serializers.Serializer):  # type: ignore[type-arg]
    display_name = serializers.CharField()
    students = PortalStudentSerializer(many=True)
    institutions = PortalInstitutionSerializer(many=True)
