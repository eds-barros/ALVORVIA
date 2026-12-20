"""Serializers da API da estrutura acadêmica (``/api/v1/curriculum/``)."""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.curriculum.models import (
    ComponentRequisite,
    Curriculum,
    CurriculumComponent,
    CurriculumLevel,
    EducationLevel,
    Program,
    Room,
    Subject,
)

_READ_ONLY = {"id", "created_at", "updated_at"}


def _all_required(fields: list[str], declared: tuple[str, ...] = ()) -> dict[str, dict[str, bool]]:
    """Respostas: todos os campos presentes (o OpenAPI os marca como obrigatórios)."""
    return {name: {"required": True} for name in fields if name not in _READ_ONLY and name not in declared}


# ------------------------------------------------------------------ cursos


class ProgramSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    unit_ids = serializers.SerializerMethodField()
    curricula_count = serializers.SerializerMethodField()

    class Meta:
        model = Program
        fields = [
            "id", "code", "name", "education_level", "stage", "degree_type", "modality", "emec_course_code",
            "is_active", "unit_ids", "curricula_count", "created_at", "updated_at",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("unit_ids", "curricula_count"))

    @extend_schema_field(serializers.ListField(child=serializers.UUIDField()))
    def get_unit_ids(self, obj: Program) -> list[str]:
        return [str(pu.unit_id) for pu in obj.units.all()]

    def get_curricula_count(self, obj: Program) -> int:
        return int(getattr(obj, "curricula_total", obj.curricula.count()))


class ProgramWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.CharField(max_length=20)
    name = serializers.CharField(max_length=150)
    education_level = serializers.ChoiceField(choices=EducationLevel.choices)
    stage = serializers.ChoiceField(choices=Program.Stage.choices, required=False, allow_blank=True, default="")
    degree_type = serializers.ChoiceField(
        choices=Program.DegreeType.choices, required=False, allow_blank=True, default=""
    )
    modality = serializers.ChoiceField(choices=Program.Modality.choices, default=Program.Modality.IN_PERSON)
    emec_course_code = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(default=True)


class ProgramUnitsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_ids = serializers.ListField(child=serializers.UUIDField(), max_length=200)


# ------------------------------------------------------------------ disciplinas


class SubjectSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = Subject
        fields = ["id", "code", "name", "knowledge_area", "syllabus", "is_active", "created_at", "updated_at"]
        extra_kwargs = _all_required(fields)


class SubjectWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.CharField(max_length=20)
    name = serializers.CharField(max_length=150)
    knowledge_area = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    syllabus = serializers.CharField(max_length=20000, required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(default=True)


# ------------------------------------------------------------------ matrizes


class CurriculumSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    program_id = serializers.UUIDField()

    class Meta:
        model = Curriculum
        fields = [
            "id", "program_id", "code", "version", "status", "valid_from_year", "total_hours",
            "min_credits_per_period", "max_credits_per_period", "lesson_duration_minutes", "activated_at",
            "created_at", "updated_at",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("program_id",))


class LevelSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = CurriculumLevel
        fields = ["id", "sequence", "name", "reference_age"]
        extra_kwargs = _all_required(fields)


class SubjectRefSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = Subject
        fields = ["id", "code", "name"]
        extra_kwargs = _all_required(fields)


class RequisiteSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    required_id = serializers.UUIDField()

    class Meta:
        model = ComponentRequisite
        fields = ["id", "required_id", "kind"]
        extra_kwargs = _all_required(fields, ("required_id",))


class ComponentSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    level_id = serializers.UUIDField(allow_null=True)
    subject = SubjectRefSerializer()
    requisites = RequisiteSerializer(many=True)

    class Meta:
        model = CurriculumComponent
        fields = [
            "id", "level_id", "subject", "workload_hours", "credits", "kind", "assessment_type",
            "counts_for_attendance", "requisites",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("level_id", "subject", "requisites"))


class CurriculumDetailSerializer(CurriculumSerializer):
    program = serializers.SerializerMethodField()
    levels = LevelSerializer(many=True)
    components = ComponentSerializer(many=True)
    activation_issues = serializers.SerializerMethodField()

    class Meta(CurriculumSerializer.Meta):
        fields = [*CurriculumSerializer.Meta.fields, "program", "levels", "components", "activation_issues"]
        extra_kwargs = _all_required(fields, ("program_id", "program", "levels", "components", "activation_issues"))

    @extend_schema_field(SubjectRefSerializer)
    def get_program(self, obj: Curriculum) -> dict[str, Any]:
        return {"id": str(obj.program.id), "code": obj.program.code, "name": obj.program.name}

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_activation_issues(self, obj: Curriculum) -> list[str]:
        from apps.curriculum.services import activation_issues

        return activation_issues(obj) if obj.status == Curriculum.Status.DRAFT else []


class CurriculumWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.CharField(max_length=30)
    valid_from_year = serializers.IntegerField()
    lesson_duration_minutes = serializers.IntegerField(default=50)
    min_credits_per_period = serializers.IntegerField(required=False, allow_null=True, default=None)
    max_credits_per_period = serializers.IntegerField(required=False, allow_null=True, default=None)


class CurriculumCreateSerializer(CurriculumWriteSerializer):
    program_id = serializers.UUIDField()


class LevelWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    sequence = serializers.IntegerField()
    name = serializers.CharField(max_length=60)
    reference_age = serializers.IntegerField(required=False, allow_null=True, default=None)


class ComponentWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    subject_id = serializers.UUIDField()
    level_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    workload_hours = serializers.DecimalField(max_digits=7, decimal_places=2)
    credits = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True, default=None)
    kind = serializers.ChoiceField(choices=CurriculumComponent.Kind.choices, default=CurriculumComponent.Kind.MANDATORY)
    assessment_type = serializers.ChoiceField(
        choices=CurriculumComponent.AssessmentType.choices, default=CurriculumComponent.AssessmentType.NUMERIC
    )
    counts_for_attendance = serializers.BooleanField(default=True)


class RequisiteWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    required_id = serializers.UUIDField()
    kind = serializers.ChoiceField(
        choices=ComponentRequisite.Kind.choices, default=ComponentRequisite.Kind.PREREQUISITE
    )


# ------------------------------------------------------------------ salas


class RoomSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    resources = serializers.ListField(child=serializers.CharField())

    class Meta:
        model = Room
        fields = [
            "id", "unit_id", "code", "name", "kind", "capacity", "resources", "is_accessible", "is_active",
            "created_at", "updated_at",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("unit_id", "resources"))


class RoomWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    code = serializers.CharField(max_length=20)
    name = serializers.CharField(max_length=80)
    kind = serializers.ChoiceField(choices=Room.Kind.choices, default=Room.Kind.CLASSROOM)
    capacity = serializers.IntegerField()
    resources = serializers.ListField(child=serializers.CharField(max_length=40), max_length=20, default=list)
    is_accessible = serializers.BooleanField(default=False)
    is_active = serializers.BooleanField(default=True)
