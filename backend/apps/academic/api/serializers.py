"""Serializers do diário de classe."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.academic.models import Attendance

HOURS: dict[str, Any] = {"max_digits": 9, "decimal_places": 2}


class DiarySectionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    """Turma-disciplina com o andamento do diário."""

    id = serializers.UUIDField()
    code = serializers.CharField()
    subject_name = serializers.CharField()
    class_group_name = serializers.CharField(allow_blank=True)
    shift_label = serializers.CharField()
    unit_name = serializers.CharField()
    period_name = serializers.CharField()
    teacher_names = serializers.ListField(child=serializers.CharField())
    students_total = serializers.IntegerField()
    lessons_total = serializers.IntegerField()
    lessons_pending = serializers.IntegerField()
    last_lesson_date = serializers.DateField(allow_null=True)


class LessonSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    section_id = serializers.UUIDField()
    date = serializers.DateField()
    class_hours = serializers.DecimalField(max_digits=4, decimal_places=2)
    plan = serializers.CharField(allow_blank=True)
    content = serializers.CharField(allow_blank=True)
    attendance_taken_at = serializers.DateTimeField(allow_null=True)
    absent_total = serializers.IntegerField()


class StageSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    sequence = serializers.IntegerField()
    name = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    entry_deadline = serializers.DateField()
    is_closed = serializers.BooleanField()


class StudentFrequencySerializer(serializers.Serializer):  # type: ignore[type-arg]
    section_enrollment_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    is_current = serializers.BooleanField()
    given_hours = serializers.DecimalField(**HOURS)
    absent_hours = serializers.DecimalField(**HOURS)
    justified_hours = serializers.DecimalField(**HOURS)
    attendance_pct = serializers.DecimalField(max_digits=4, decimal_places=1, allow_null=True)


class DiarySerializer(serializers.Serializer):  # type: ignore[type-arg]
    section = DiarySectionSerializer()
    stages = StageSerializer(many=True)
    lessons = LessonSerializer(many=True)
    students = StudentFrequencySerializer(many=True)
    can_edit = serializers.BooleanField(help_text="Professor alocado hoje")
    can_override = serializers.BooleanField(help_text="Direção: corrige com justificativa")


class RosterEntrySerializer(serializers.Serializer):  # type: ignore[type-arg]
    section_enrollment_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    accommodations = serializers.ListField(
        child=serializers.CharField(), help_text="Adaptações em sala, sem diagnóstico; exige people.accommodation.view"
    )
    status = serializers.ChoiceField(choices=Attendance.Status.choices)
    justification = serializers.CharField(allow_blank=True, help_text="Vazio para quem só consulta")


class LessonDetailSerializer(serializers.Serializer):  # type: ignore[type-arg]
    lesson = LessonSerializer()
    section = DiarySectionSerializer()
    roster = RosterEntrySerializer(many=True)
    can_edit = serializers.BooleanField()
    needs_reason = serializers.BooleanField(help_text="A gravação exige justificativa (Direção em exceção)")
    locked_reason = serializers.CharField(allow_blank=True, help_text="Por que a aula não pode ser alterada")


class TodaySerializer(serializers.Serializer):  # type: ignore[type-arg]
    date = serializers.DateField()
    sections = DiarySectionSerializer(many=True)
    lessons = LessonSerializer(many=True)
    pending = LessonSerializer(many=True)


class LessonWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    date = serializers.DateField()
    class_hours = serializers.DecimalField(max_digits=4, decimal_places=2, default=Decimal("1"))
    plan = serializers.CharField(required=False, allow_blank=True, default="")
    content = serializers.CharField(required=False, allow_blank=True, default="")
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class DiaryReasonSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class AttendanceEntrySerializer(serializers.Serializer):  # type: ignore[type-arg]
    section_enrollment_id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=Attendance.Status.choices)
    justification = serializers.CharField(required=False, allow_blank=True, default="", max_length=300)


class AttendanceWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    entries = AttendanceEntrySerializer(many=True)
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class AttendanceAlertSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    enrollment_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    unit_name = serializers.CharField()
    class_group_name = serializers.CharField(allow_blank=True)
    period_name = serializers.CharField()
    threshold_pct = serializers.IntegerField()
    absent_hours = serializers.DecimalField(**HOURS)
    limit_hours = serializers.DecimalField(**HOURS)
    created_at = serializers.DateTimeField()


class PortalSubjectFrequencySerializer(serializers.Serializer):  # type: ignore[type-arg]
    subject_name = serializers.CharField()
    given_hours = serializers.DecimalField(**HOURS)
    absent_hours = serializers.DecimalField(**HOURS)
    justified_hours = serializers.DecimalField(**HOURS)
    attendance_pct = serializers.DecimalField(max_digits=4, decimal_places=1, allow_null=True)


class PortalFrequencySerializer(serializers.Serializer):  # type: ignore[type-arg]
    enrollment_id = serializers.UUIDField()
    period_name = serializers.CharField()
    class_group_name = serializers.CharField(allow_blank=True)
    given_hours = serializers.DecimalField(**HOURS)
    absent_hours = serializers.DecimalField(**HOURS)
    attendance_pct = serializers.DecimalField(max_digits=4, decimal_places=1, allow_null=True)
    limit_hours = serializers.DecimalField(**HOURS)
    min_attendance_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    subjects = PortalSubjectFrequencySerializer(many=True)


class AcademicOverviewSerializer(serializers.Serializer):  # type: ignore[type-arg]
    lessons_pending = serializers.IntegerField(help_text="Aulas até hoje sem chamada")
    students_flagged = serializers.IntegerField(help_text="Alunos com alerta de faltas nos últimos 7 dias")
    closings_overdue = serializers.IntegerField(help_text="Diários com o prazo da etapa vencido")
    results_to_compute = serializers.IntegerField(help_text="Turmas prontas para apurar")
    results_to_publish = serializers.IntegerField(help_text="Turmas apuradas e não publicadas")


class PerformanceChartSerializer(serializers.Serializer):  # type: ignore[type-arg]
    average_pct = serializers.DecimalField(
        max_digits=5, decimal_places=1, allow_null=True, help_text="Média dos alunos, em % da nota máxima"
    )
    students = serializers.IntegerField(help_text="Alunos com nota em etapa fechada")
    bands = serializers.ListField(
        child=serializers.IntegerField(), help_text="Alunos com média a partir de 90%, 70% e 50%, e abaixo de 50%"
    )


class AttendanceChartSerializer(serializers.Serializer):  # type: ignore[type-arg]
    attendance_pct = serializers.DecimalField(max_digits=5, decimal_places=1, allow_null=True)
    given = serializers.DecimalField(max_digits=12, decimal_places=2, help_text="Horas-aula com chamada")
    absent = serializers.DecimalField(max_digits=12, decimal_places=2, help_text="Faltas, inclusive justificadas")
    justified = serializers.DecimalField(max_digits=12, decimal_places=2, help_text="Faltas justificadas")


class AcademicChartsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    performance = PerformanceChartSerializer()
    attendance = AttendanceChartSerializer()
