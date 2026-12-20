"""Serializers de turmas, turmas-disciplina e alocação docente (``/api/v1/curriculum/``).

As respostas recebem, via ``context``, os nomes de períodos (``period_names``) e de professores
(``teacher_names``), obtidos pelas interfaces públicas dos módulos ``institution`` e ``people``.
"""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.curriculum.models import ClassGroup, Section, Shift, TeachingAssignment


def _name(context: dict[str, Any], key: str, obj_id: Any) -> str:
    names: dict[Any, str] = context.get(key, {})
    return names.get(obj_id, "")


class TeachingAssignmentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    section_id = serializers.UUIDField()
    teacher_id = serializers.UUIDField()
    teacher_name = serializers.SerializerMethodField()
    role = serializers.ChoiceField(choices=TeachingAssignment.Role.choices)
    valid_from = serializers.DateField()
    valid_until = serializers.DateField(allow_null=True)
    weekly_hours = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)

    def get_teacher_name(self, obj: TeachingAssignment) -> str:
        return _name(self.context, "teacher_names", obj.teacher_id)


class SectionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    unit_id = serializers.UUIDField()
    academic_period_id = serializers.UUIDField()
    period_name = serializers.SerializerMethodField()
    component_id = serializers.UUIDField()
    subject_code = serializers.CharField(source="component.subject.code")
    subject_name = serializers.CharField(source="component.subject.name")
    class_group_id = serializers.UUIDField(allow_null=True)
    class_group_name = serializers.SerializerMethodField()
    code = serializers.CharField()
    capacity = serializers.IntegerField(allow_null=True)
    effective_capacity = serializers.SerializerMethodField()
    shift = serializers.ChoiceField(choices=Shift.choices)
    room_id = serializers.UUIDField(allow_null=True)
    room_code = serializers.SerializerMethodField()
    status = serializers.ChoiceField(choices=Section.Status.choices)
    assignments = serializers.SerializerMethodField()

    def get_period_name(self, obj: Section) -> str:
        return _name(self.context, "period_names", obj.academic_period_id)

    def get_class_group_name(self, obj: Section) -> str | None:
        return obj.class_group.name if obj.class_group_id and obj.class_group else None

    def get_effective_capacity(self, obj: Section) -> int:
        if obj.capacity is not None:
            return obj.capacity
        return obj.class_group.capacity if obj.class_group else 0

    def get_room_code(self, obj: Section) -> str | None:
        room = obj.room or (obj.class_group.default_room if obj.class_group else None)
        return room.code if room else None

    @extend_schema_field(TeachingAssignmentSerializer(many=True))
    def get_assignments(self, obj: Section) -> list[dict[str, Any]]:
        rows = sorted(obj.teaching_assignments.all(), key=lambda a: (a.valid_from, a.role))
        data: list[dict[str, Any]] = list(TeachingAssignmentSerializer(rows, many=True, context=self.context).data)
        return data


class ClassGroupSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    unit_id = serializers.UUIDField()
    academic_period_id = serializers.UUIDField()
    period_name = serializers.SerializerMethodField()
    level_id = serializers.UUIDField()
    level_name = serializers.CharField(source="level.name")
    curriculum_id = serializers.UUIDField(source="level.curriculum_id")
    program_name = serializers.CharField(source="level.curriculum.program.name")
    name = serializers.CharField()
    shift = serializers.ChoiceField(choices=Shift.choices)
    capacity = serializers.IntegerField()
    default_room_id = serializers.UUIDField(allow_null=True)
    status = serializers.ChoiceField(choices=ClassGroup.Status.choices)
    sections_total = serializers.IntegerField()

    def get_period_name(self, obj: ClassGroup) -> str:
        return _name(self.context, "period_names", obj.academic_period_id)


class ClassGroupDetailSerializer(ClassGroupSerializer):
    sections = serializers.SerializerMethodField()

    @extend_schema_field(SectionSerializer(many=True))
    def get_sections(self, obj: ClassGroup) -> list[dict[str, Any]]:
        data: list[dict[str, Any]] = list(SectionSerializer(obj.sections.all(), many=True, context=self.context).data)
        return data


# ------------------------------------------------------------------ escrita


class ClassGroupWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    academic_period_id = serializers.UUIDField()
    level_id = serializers.UUIDField()
    name = serializers.CharField(max_length=40)
    shift = serializers.ChoiceField(choices=Shift.choices)
    capacity = serializers.IntegerField()
    default_room_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class ClassGroupUpdateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=40)
    shift = serializers.ChoiceField(choices=Shift.choices)
    capacity = serializers.IntegerField()
    default_room_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class ClassGroupStatusSerializer(serializers.Serializer):  # type: ignore[type-arg]
    status = serializers.ChoiceField(choices=ClassGroup.Status.choices)


class SectionWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    academic_period_id = serializers.UUIDField()
    component_id = serializers.UUIDField()
    code = serializers.CharField(max_length=30)
    capacity = serializers.IntegerField()
    shift = serializers.ChoiceField(choices=Shift.choices)
    room_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class SectionUpdateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.CharField(max_length=30)
    shift = serializers.ChoiceField(choices=Shift.choices)
    capacity = serializers.IntegerField(required=False, allow_null=True, default=None)
    room_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class SectionStatusSerializer(serializers.Serializer):  # type: ignore[type-arg]
    status = serializers.ChoiceField(choices=Section.Status.choices)


class TeachingAssignmentWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    teacher_id = serializers.UUIDField()
    role = serializers.ChoiceField(choices=TeachingAssignment.Role.choices, default=TeachingAssignment.Role.LEAD)
    valid_from = serializers.DateField(required=False, allow_null=True, default=None)
    valid_until = serializers.DateField(required=False, allow_null=True, default=None)
    weekly_hours = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True, default=None
    )


# ------------------------------------------------------------------ opções dos formulários


class OptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()


class PeriodOptionSerializer(OptionSerializer):
    education_level = serializers.CharField()
    status = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()


class OfferOptionsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    periods = PeriodOptionSerializer(many=True)
    levels = OptionSerializer(many=True)
    components = OptionSerializer(many=True)
    rooms = OptionSerializer(many=True)
    teachers = OptionSerializer(many=True)
