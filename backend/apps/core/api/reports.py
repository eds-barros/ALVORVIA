"""Peças comuns às rotas de relatório dos módulos (RF-BI-002)."""

from __future__ import annotations

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter
from rest_framework import serializers

from apps.core.tabular import CONTENT_TYPES, FORMATS

FILE_FORMAT = OpenApiParameter("file_format", str, required=False, enum=FORMATS, description="Padrão: xlsx")
REPORT_FILE = {(200, content_type): OpenApiTypes.BINARY for content_type in CONTENT_TYPES.values()}


class ReportOptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()


class ReportPeriodSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Período letivo de uma unidade, com o que serve de filtro nos relatórios de turma."""

    id = serializers.UUIDField()
    name = serializers.CharField()
    unit_name = serializers.CharField()
    class_groups = ReportOptionSerializer(many=True)
    stages = ReportOptionSerializer(many=True)
