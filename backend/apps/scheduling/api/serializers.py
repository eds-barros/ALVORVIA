"""Serializers do quadro de horários."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.scheduling.models import Timetable
from apps.scheduling.services import SLOTS_MAX, SPLIT_MAX

HM = "%H:%M"


class BellSlotSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    start_time = serializers.TimeField(format=HM)
    end_time = serializers.TimeField(format=HM)


class BellScheduleSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    name = serializers.CharField()
    has_saturday = serializers.BooleanField()
    slots = BellSlotSerializer(many=True)
    is_locked = serializers.BooleanField(help_text="Usado em quadro publicado: os horários não mudam")
    timetable_count = serializers.IntegerField()


class BellSlotWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField(allow_null=True, default=None)
    start_time = serializers.TimeField(format=HM)
    end_time = serializers.TimeField(format=HM)


class BellScheduleWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=60)
    has_saturday = serializers.BooleanField(default=False)
    slots = BellSlotWriteSerializer(many=True, allow_empty=False)

    def validate_slots(self, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len(value) > SLOTS_MAX:
            raise serializers.ValidationError(f"Informe até {SLOTS_MAX} horários.")
        return value


class BellScheduleCreateSerializer(BellScheduleWriteSerializer):
    unit_id = serializers.UUIDField()


class TimetableClassSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Turma (ou oferta sem turma) com a situação do quadro."""

    id = serializers.UUIDField()
    name = serializers.CharField()
    is_class_group = serializers.BooleanField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    period_name = serializers.CharField()
    shift_label = serializers.CharField()
    current_from = serializers.DateField(allow_null=True, help_text="Início do quadro em vigor")
    next_from = serializers.DateField(allow_null=True, help_text="Início do próximo quadro já publicado")
    has_draft = serializers.BooleanField()
    conflicts = serializers.IntegerField(help_text="Conflitos nos quadros publicados")
    can_manage = serializers.BooleanField()


class TimetableVersionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=Timetable.Status.choices)
    valid_from = serializers.DateField()
    valid_until = serializers.DateField(allow_null=True)
    is_current = serializers.BooleanField()


class NamedSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()


class TimetableSectionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    subject_name = serializers.CharField()
    teacher_names = serializers.ListField(child=serializers.CharField())
    default_room_name = serializers.CharField(allow_blank=True)


class TimetableClassDetailSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()
    unit_name = serializers.CharField()
    period_name = serializers.CharField()
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    shift_label = serializers.CharField()
    can_manage = serializers.BooleanField()
    sections = TimetableSectionSerializer(many=True)
    rooms = NamedSerializer(many=True)
    bell_schedules = NamedSerializer(many=True)
    versions = TimetableVersionSerializer(many=True)


class TimetableEntrySerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    weekday = serializers.IntegerField()
    slot_id = serializers.UUIDField()
    section_id = serializers.UUIDField()
    room_id = serializers.UUIDField(allow_null=True)


class TimetableConflictSerializer(serializers.Serializer):  # type: ignore[type-arg]
    kind = serializers.ChoiceField(choices=[("teacher", "Professor"), ("room", "Sala")])
    entry_ids = serializers.ListField(child=serializers.UUIDField())
    weekday = serializers.IntegerField()
    start_time = serializers.TimeField(format=HM)
    resource_name = serializers.CharField()
    other_class = serializers.CharField(help_text="Outra turma; sem o nome quando é de unidade fora do perfil")
    other_start_time = serializers.TimeField(format=HM)
    other_end_time = serializers.TimeField(format=HM)


class TimetableDetailSerializer(TimetableVersionSerializer):
    owner_id = serializers.UUIDField()
    bell_schedule = BellScheduleSerializer()
    entries = TimetableEntrySerializer(many=True)
    conflicts = TimetableConflictSerializer(many=True)


class TimetableCreateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    owner_id = serializers.UUIDField(help_text="Turma ou oferta sem turma")
    bell_schedule_id = serializers.UUIDField()
    valid_from = serializers.DateField(allow_null=True, default=None)


class TimetableStartSerializer(serializers.Serializer):  # type: ignore[type-arg]
    valid_from = serializers.DateField()


class CellLessonSerializer(serializers.Serializer):  # type: ignore[type-arg]
    section_id = serializers.UUIDField()
    room_id = serializers.UUIDField(allow_null=True, default=None)


class TimetableCellSerializer(serializers.Serializer):  # type: ignore[type-arg]
    weekday = serializers.IntegerField(min_value=1, max_value=6)
    slot_id = serializers.UUIDField()
    lessons = CellLessonSerializer(many=True, allow_empty=True)

    def validate_lessons(self, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len(value) > SPLIT_MAX:
            raise serializers.ValidationError(f"Informe até {SPLIT_MAX} disciplinas no mesmo horário.")
        return value


class PortalWeekLessonSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Aula da semana para o aluno e a família: sem o nome do professor (A VALIDAR)."""

    id = serializers.UUIDField()
    weekday = serializers.IntegerField()
    start_time = serializers.TimeField(format=HM)
    end_time = serializers.TimeField(format=HM)
    subject_name = serializers.CharField()
    room_name = serializers.CharField(allow_blank=True)
    starts_on = serializers.DateField(allow_null=True, help_text="Só quando o quadro ainda não começou")


class WeekLessonSerializer(PortalWeekLessonSerializer):
    class_group_name = serializers.CharField()
    teacher_names = serializers.ListField(child=serializers.CharField())
    section_id = serializers.UUIDField()
    is_today = serializers.BooleanField(help_text="Acontece hoje: quadro em vigor e dia letivo")


class WeekSerializer(serializers.Serializer):  # type: ignore[type-arg]
    teachers = NamedSerializer(many=True)
    rooms = NamedSerializer(many=True)
    lessons = WeekLessonSerializer(many=True)
