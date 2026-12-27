"""Serializers da API de importação."""

from __future__ import annotations

from rest_framework import serializers

from apps.imports.models import ImportJob, ImportRow


class JobUploadSerializer(serializers.Serializer):  # type: ignore[type-arg]
    file = serializers.FileField()
    source_system = serializers.CharField(max_length=60)
    kind = serializers.ChoiceField(ImportJob.Kind.choices, default=ImportJob.Kind.STUDENTS.value)


class ImportJobSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = ImportJob
        fields = [
            "id", "kind", "source_system", "file_name", "status", "total_rows", "valid_rows", "warning_rows",
            "invalid_rows", "imported_rows", "failed_rows", "created_at", "confirmed_at", "completed_at",
            "purged_at",
        ]  # fmt: skip
        read_only_fields = fields


class IssueSerializer(serializers.Serializer):  # type: ignore[type-arg]
    field = serializers.CharField()
    severity = serializers.ChoiceField(choices=["error", "warning"])
    message = serializers.CharField()


class RowPreviewSerializer(serializers.Serializer):  # type: ignore[type-arg]
    student_name = serializers.CharField()
    birth_date = serializers.CharField(allow_null=True)
    unit_code = serializers.CharField()
    guardians = serializers.ListField(child=serializers.CharField())
    description = serializers.CharField(
        allow_blank=True, help_text="Dívida, nos saldos; turma, nas matrículas em vigor"
    )
    due_date = serializers.DateField(allow_null=True)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)


class ImportRowSerializer(serializers.Serializer):  # type: ignore[type-arg]
    row_number = serializers.IntegerField()
    status = serializers.ChoiceField(choices=ImportRow.Status.choices)
    issues = IssueSerializer(many=True)
    preview = RowPreviewSerializer(allow_null=True)


class ImportRowPageSerializer(serializers.Serializer):  # type: ignore[type-arg]
    count = serializers.IntegerField()
    results = ImportRowSerializer(many=True)
