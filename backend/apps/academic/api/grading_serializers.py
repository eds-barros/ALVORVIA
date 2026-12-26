"""Serializers de avaliação, notas e fechamento."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.academic.api.serializers import DiarySectionSerializer, StageSerializer
from apps.academic.models import Assessment, DiaryClosure, GradingScheme

GRADE: dict[str, Any] = {"max_digits": 6, "decimal_places": 2}


class SchemeWeightSerializer(serializers.Serializer):  # type: ignore[type-arg]
    sequence = serializers.IntegerField(min_value=1, max_value=12)
    weight = serializers.DecimalField(max_digits=5, decimal_places=2)


class SchemeConceptSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.CharField(max_length=10)
    label = serializers.CharField(max_length=80, allow_blank=True, default="")  # type: ignore[assignment]
    is_passing = serializers.BooleanField(default=True)


class SchemeAssignmentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    curriculum_id = serializers.UUIDField()
    level_id = serializers.UUIDField(allow_null=True, default=None, help_text="Nulo = todas as séries da matriz")


class SchemeWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=80)
    kind = serializers.ChoiceField(choices=GradingScheme.Kind.choices)
    max_value = serializers.DecimalField(**GRADE, default=Decimal(10))
    decimal_places = serializers.IntegerField(min_value=0, max_value=2, default=1)
    rounding = serializers.ChoiceField(choices=GradingScheme.Rounding.choices, default="half_up")
    passing_grade = serializers.DecimalField(**GRADE, default=Decimal(6))
    final_passing_grade = serializers.DecimalField(**GRADE, default=Decimal(6))
    stage_formula = serializers.ChoiceField(choices=GradingScheme.Formula.choices, default="weighted")
    final_formula = serializers.ChoiceField(choices=GradingScheme.Formula.choices, default="arithmetic")
    recovery_policy = serializers.ChoiceField(choices=GradingScheme.Recovery.choices, default="replace_if_higher")
    final_recovery_policy = serializers.ChoiceField(choices=GradingScheme.Recovery.choices, default="none")
    final_recovery_passing_grade = serializers.DecimalField(**GRADE, default=Decimal(6))
    is_active = serializers.BooleanField(default=True)
    weights = SchemeWeightSerializer(many=True, default=list)
    concepts = SchemeConceptSerializer(many=True, default=list)
    assignments = SchemeAssignmentSerializer(many=True, default=list)


class SchemeSerializer(SchemeWriteSerializer):
    id = serializers.UUIDField()
    is_used = serializers.BooleanField(help_text="Há diário fechado com o sistema: as regras não mudam")
    is_final_locked = serializers.BooleanField(help_text="Há resultado apurado: a recuperação final não muda")


class LevelOptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()


class CurriculumOptionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    label = serializers.CharField()  # type: ignore[assignment]
    levels = LevelOptionSerializer(many=True)


class SimulatedStageInputSerializer(serializers.Serializer):  # type: ignore[type-arg]
    average = serializers.DecimalField(**GRADE, min_value=0)
    recovery = serializers.DecimalField(**GRADE, min_value=0, allow_null=True, default=None)


class SimulationRequestSerializer(serializers.Serializer):  # type: ignore[type-arg]
    scheme = SchemeWriteSerializer()
    stages = SimulatedStageInputSerializer(many=True)


class SimulatedStageSerializer(serializers.Serializer):  # type: ignore[type-arg]
    result = serializers.DecimalField(**GRADE)
    is_passing = serializers.BooleanField()


class SimulationSerializer(serializers.Serializer):  # type: ignore[type-arg]
    stages = SimulatedStageSerializer(many=True)
    year_average = serializers.DecimalField(max_digits=8, decimal_places=2, allow_null=True)
    is_passing = serializers.BooleanField()


class AssessmentSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    name = serializers.CharField()
    kind = serializers.ChoiceField(choices=Assessment.Kind.choices)
    weight = serializers.DecimalField(max_digits=5, decimal_places=2)
    max_score = serializers.DecimalField(**GRADE)
    date = serializers.DateField(allow_null=True)


class AssessmentWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    stage_id = serializers.UUIDField()
    name = serializers.CharField(max_length=60, allow_blank=True, default="")
    kind = serializers.ChoiceField(choices=Assessment.Kind.choices, default="regular")
    weight = serializers.DecimalField(max_digits=5, decimal_places=2, default=Decimal(1))
    max_score = serializers.DecimalField(**GRADE, allow_null=True, default=None, help_text="Vazio = nota máxima")
    date = serializers.DateField(allow_null=True, default=None)
    reason = serializers.CharField(allow_blank=True, default="")


class ScoreSerializer(serializers.Serializer):  # type: ignore[type-arg]
    assessment_id = serializers.UUIDField()
    value = serializers.DecimalField(**GRADE, allow_null=True)
    is_exempt = serializers.BooleanField()


class GradeRowSerializer(serializers.Serializer):  # type: ignore[type-arg]
    section_enrollment_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    is_current = serializers.BooleanField(help_text="Está na turma na data de referência da etapa")
    scores = ScoreSerializer(many=True)
    absent_hours = serializers.DecimalField(max_digits=7, decimal_places=2, help_text="Faltas na etapa, em horas-aula")
    average = serializers.DecimalField(**GRADE, allow_null=True)
    final_average = serializers.DecimalField(**GRADE, allow_null=True)
    is_below = serializers.BooleanField()
    concept = serializers.CharField(allow_blank=True)
    report = serializers.CharField(allow_blank=True, help_text="Vazio para quem só consulta")
    has_report = serializers.BooleanField()


class SchemeSummarySerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField()
    kind = serializers.ChoiceField(choices=GradingScheme.Kind.choices)
    max_value = serializers.DecimalField(**GRADE)
    passing_grade = serializers.DecimalField(**GRADE)
    stage_formula = serializers.ChoiceField(choices=GradingScheme.Formula.choices)
    recovery_policy = serializers.ChoiceField(choices=GradingScheme.Recovery.choices)
    concepts = SchemeConceptSerializer(many=True)


class GradeSheetSerializer(serializers.Serializer):  # type: ignore[type-arg]
    section = DiarySectionSerializer()
    stages = StageSerializer(many=True)
    stage = StageSerializer()
    status = serializers.ChoiceField(choices=DiaryClosure.Status.choices)
    scheme = SchemeSummarySerializer(allow_null=True)
    is_graded = serializers.BooleanField(help_text="Falso quando a disciplina não tem avaliação")
    has_final_recovery = serializers.BooleanField(help_text="O sistema e o período preveem recuperação final")
    assessments = AssessmentSerializer(many=True)
    rows = GradeRowSerializer(many=True)
    pending = serializers.ListField(child=serializers.CharField(), help_text="O que impede o fechamento")
    can_edit = serializers.BooleanField()
    needs_reason = serializers.BooleanField()
    can_reopen = serializers.BooleanField()
    locked_reason = serializers.CharField(allow_blank=True)


class ScoreWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    assessment_id = serializers.UUIDField()
    section_enrollment_id = serializers.UUIDField()
    value = serializers.DecimalField(**GRADE, allow_null=True, default=None)
    is_exempt = serializers.BooleanField(default=False)


class RecordWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    section_enrollment_id = serializers.UUIDField()
    concept = serializers.CharField(max_length=10, allow_blank=True, default="")
    report = serializers.CharField(allow_blank=True, default="")


class GradesWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    stage_id = serializers.UUIDField()
    scores = ScoreWriteSerializer(many=True, default=list)
    records = RecordWriteSerializer(many=True, default=list)
    reason = serializers.CharField(allow_blank=True, default="")


class StageActionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    stage_id = serializers.UUIDField()
    reason = serializers.CharField(allow_blank=True, default="")


class ClosingRowSerializer(serializers.Serializer):  # type: ignore[type-arg]
    section = DiarySectionSerializer()
    stage = StageSerializer()
    status = serializers.ChoiceField(choices=DiaryClosure.Status.choices)
    is_overdue = serializers.BooleanField(help_text="Passou do prazo e não está fechado")
    pending = serializers.ListField(child=serializers.CharField())


class ClosingPageSerializer(serializers.Serializer):  # type: ignore[type-arg]
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    closed_total = serializers.IntegerField(help_text="Diários fechados na etapa, em todas as páginas")
    sections_total = serializers.IntegerField(help_text="Diários da etapa, sem o filtro de abertos")
    results = ClosingRowSerializer(many=True)
