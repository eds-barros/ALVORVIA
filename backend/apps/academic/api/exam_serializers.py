"""Serializers do calendário de provas."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.academic.exams import BATCH_MAX, CONTENT_MAX, NAME_MAX


class ExamSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    section_id = serializers.UUIDField()
    class_group_id = serializers.UUIDField(allow_null=True)
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    class_group_name = serializers.CharField(allow_blank=True)
    subject_name = serializers.CharField()
    name = serializers.CharField()
    date = serializers.DateField()
    start_time = serializers.TimeField(allow_null=True, format="%H:%M")
    content = serializers.CharField(allow_blank=True)
    is_published = serializers.BooleanField()


class ExamItemWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    section_id = serializers.UUIDField()
    date = serializers.DateField()
    start_time = serializers.TimeField(allow_null=True, default=None, format="%H:%M")
    content = serializers.CharField(max_length=CONTENT_MAX, allow_blank=True, default="")


class ExamBatchWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Provas de uma turma: mesmo nome, uma linha por disciplina."""

    name = serializers.CharField(max_length=NAME_MAX)
    is_published = serializers.BooleanField(default=False)
    items = ExamItemWriteSerializer(many=True, allow_empty=False)

    def validate_items(self, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len(value) > BATCH_MAX:
            raise serializers.ValidationError(f"Cadastre até {BATCH_MAX} provas por vez.")
        return value


class ScheduledExamWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=NAME_MAX)
    date = serializers.DateField()
    start_time = serializers.TimeField(allow_null=True, default=None, format="%H:%M")
    content = serializers.CharField(max_length=CONTENT_MAX, allow_blank=True, default="")
    is_published = serializers.BooleanField(default=False)


class ExamPublishSerializer(serializers.Serializer):  # type: ignore[type-arg]
    ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=1000)


class ExamPublishedSerializer(serializers.Serializer):  # type: ignore[type-arg]
    published = serializers.IntegerField()


class ExamSectionOptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    subject_name = serializers.CharField()


class ExamClassOptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Turma (ou disciplina ofertada fora de turma) com as disciplinas que podem ter prova."""

    id = serializers.UUIDField()
    name = serializers.CharField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    period_name = serializers.CharField()
    is_class_group = serializers.BooleanField()
    sections = ExamSectionOptionSerializer(many=True)


class PortalExamSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    subject_name = serializers.CharField()
    class_group_name = serializers.CharField(allow_blank=True)
    name = serializers.CharField()
    date = serializers.DateField()
    start_time = serializers.TimeField(allow_null=True, format="%H:%M")
    content = serializers.CharField(allow_blank=True)
