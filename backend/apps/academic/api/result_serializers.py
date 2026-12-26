"""Serializers de resultado final, conselho, boletim e histórico."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.academic.api.serializers import DiarySectionSerializer, StageSerializer
from apps.academic.models import ClassResult, CouncilDecision, Outcome

YEAR_GRADE: dict[str, Any] = {"max_digits": 8, "decimal_places": 2}
HOURS: dict[str, Any] = {"max_digits": 7, "decimal_places": 2}
PCT: dict[str, Any] = {"max_digits": 5, "decimal_places": 2}
Base = serializers.Serializer[Any]


class OutcomeCountSerializer(Base):
    status = serializers.ChoiceField(choices=Outcome.choices)
    total = serializers.IntegerField()


class ClassResultRowSerializer(Base):
    class_group_id = serializers.UUIDField()
    class_group_name = serializers.CharField()
    level_name = serializers.CharField()
    unit_name = serializers.CharField()
    period_name = serializers.CharField()
    status = serializers.ChoiceField(choices=ClassResult.Status.choices)
    pending_total = serializers.IntegerField(help_text="Itens que impedem a apuração")
    students_total = serializers.IntegerField()
    counts = OutcomeCountSerializer(many=True)


class SubjectResultSerializer(Base):
    subject_name = serializers.CharField()
    year_average = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    exam_score = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    final_average = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    concept = serializers.CharField(allow_blank=True)
    stages_count = serializers.IntegerField(help_text="Etapas cursadas; menor que o total para quem entrou depois")
    status = serializers.ChoiceField(choices=Outcome.choices)


class StudentResultSerializer(Base):
    enrollment_id = serializers.UUIDField()
    student_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    status = serializers.ChoiceField(choices=Outcome.choices)
    base_status = serializers.ChoiceField(choices=Outcome.choices, help_text="Antes do conselho")
    can_deliberate = serializers.BooleanField(help_text="O conselho pode mudar a situação")
    attendance_pct = serializers.DecimalField(**PCT, allow_null=True)
    min_attendance_pct = serializers.DecimalField(**PCT)
    absent_hours = serializers.DecimalField(**HOURS)
    subjects = SubjectResultSerializer(many=True)


class CouncilDecisionSerializer(Base):
    enrollment_id = serializers.UUIDField()
    choice = serializers.ChoiceField(choices=CouncilDecision.Choice.choices)
    reason = serializers.CharField(allow_blank=True, default="")


class CouncilWriteSerializer(Base):
    held_on = serializers.DateField()
    participants = serializers.CharField()
    notes = serializers.CharField(allow_blank=True, default="")
    decisions = CouncilDecisionSerializer(many=True, default=list)


class CouncilSerializer(CouncilWriteSerializer):
    has_document = serializers.BooleanField()


class ClassResultSerializer(Base):
    class_group_id = serializers.UUIDField()
    class_group_name = serializers.CharField()
    level_name = serializers.CharField()
    period_name = serializers.CharField()
    status = serializers.ChoiceField(choices=ClassResult.Status.choices)
    computed_at = serializers.DateTimeField(allow_null=True)
    published_at = serializers.DateTimeField(allow_null=True)
    stages = StageSerializer(many=True)
    pending = serializers.ListField(child=serializers.CharField(), help_text="O que impede a apuração")
    students = StudentResultSerializer(many=True)
    council = CouncilSerializer(allow_null=True, help_text="Só para quem registra o conselho")
    has_council = serializers.BooleanField()
    can_manage = serializers.BooleanField()
    can_council = serializers.BooleanField()
    can_reopen = serializers.BooleanField()


class ReopenSerializer(Base):
    reason = serializers.CharField(allow_blank=True, default="")


class ExamRowSerializer(Base):
    id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    year_average = serializers.DecimalField(**YEAR_GRADE)
    exam_score = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    final_average = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    status = serializers.ChoiceField(choices=Outcome.choices)


class ExamSheetSerializer(Base):
    section = DiarySectionSerializer()
    stage = StageSerializer(allow_null=True)
    result_status = serializers.ChoiceField(choices=ClassResult.Status.choices)
    max_value = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    passing_grade = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    rows = ExamRowSerializer(many=True)
    can_edit = serializers.BooleanField()
    needs_reason = serializers.BooleanField()
    locked_reason = serializers.CharField(allow_blank=True)


class ExamEntrySerializer(Base):
    id = serializers.UUIDField()
    value = serializers.DecimalField(**YEAR_GRADE, allow_null=True, default=None)


class ExamWriteSerializer(Base):
    scores = ExamEntrySerializer(many=True)
    reason = serializers.CharField(allow_blank=True, default="")


class AcademicDownloadSerializer(Base):
    url = serializers.CharField()
    expires_in = serializers.IntegerField()
    filename = serializers.CharField()


class TranscriptSubjectSerializer(Base):
    name = serializers.CharField(max_length=150)
    grade = serializers.CharField(max_length=20, allow_blank=True, default="", help_text="Nota ou conceito")
    hours = serializers.DecimalField(**HOURS, min_value=0, allow_null=True, default=None)


class PriorStudyWriteSerializer(Base):
    year = serializers.IntegerField()
    level_name = serializers.CharField(max_length=60)
    school_name = serializers.CharField(max_length=150)
    city = serializers.CharField(max_length=100)
    state = serializers.RegexField(r"^[A-Za-z]{2}$", help_text="UF")
    outcome = serializers.CharField(max_length=60)
    total_hours = serializers.DecimalField(**HOURS, min_value=0, allow_null=True, default=None)
    attendance_pct = serializers.DecimalField(**PCT, min_value=0, max_value=100, allow_null=True, default=None)
    subjects = TranscriptSubjectSerializer(many=True, default=list)


class TranscriptYearSerializer(Base):
    prior_id = serializers.UUIDField(allow_null=True, help_text="Preenchido quando é de outra escola")
    year = serializers.IntegerField()
    level_name = serializers.CharField()
    school_name = serializers.CharField()
    place = serializers.CharField(allow_blank=True)
    outcome = serializers.CharField()
    is_final = serializers.BooleanField()
    total_hours = serializers.DecimalField(max_digits=9, decimal_places=2, allow_null=True)
    attendance_pct = serializers.DecimalField(**PCT, allow_null=True)
    subjects = TranscriptSubjectSerializer(many=True)


class TranscriptSerializer(Base):
    student_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    years = TranscriptYearSerializer(many=True)
    issued_at = serializers.DateTimeField(allow_null=True)
    issues_total = serializers.IntegerField()


class ReportCardCellSerializer(Base):
    stage_id = serializers.UUIDField()
    is_closed = serializers.BooleanField()
    grade = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    recovery_score = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    concept = serializers.CharField(allow_blank=True)
    report = serializers.CharField(allow_blank=True)
    absent_hours = serializers.DecimalField(**HOURS, allow_null=True)


class ReportCardFinalSerializer(Base):
    year_average = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    exam_score = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    final_average = serializers.DecimalField(**YEAR_GRADE, allow_null=True)
    concept = serializers.CharField(allow_blank=True)
    absent_hours = serializers.DecimalField(**HOURS)
    status = serializers.ChoiceField(choices=Outcome.choices)


class ReportCardLineSerializer(Base):
    subject_name = serializers.CharField()
    stages = ReportCardCellSerializer(many=True)
    final = ReportCardFinalSerializer(allow_null=True)


class LatestGradeSerializer(Base):
    """Sem nota e sem conceito, a etapa foi fechada com parecer descritivo."""

    subject_name = serializers.CharField()
    stage_name = serializers.CharField()
    grade = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    concept = serializers.CharField(allow_blank=True)
    closed_on = serializers.DateField()


class PortalAcademicCurrentSerializer(Base):
    enrollment_id = serializers.UUIDField()
    period_name = serializers.CharField()
    class_group_name = serializers.CharField(allow_blank=True)
    attendance_pct = serializers.DecimalField(max_digits=4, decimal_places=1, allow_null=True)
    absent_hours = serializers.DecimalField(max_digits=8, decimal_places=2)
    limit_hours = serializers.DecimalField(max_digits=8, decimal_places=2)
    latest_grade = LatestGradeSerializer(allow_null=True)


class PortalAcademicSummarySerializer(Base):
    current = PortalAcademicCurrentSerializer(allow_null=True, help_text="Nulo sem matrícula em período em andamento")


class PortalReportCardSerializer(Base):
    enrollment_id = serializers.UUIDField()
    period_name = serializers.CharField()
    class_group_name = serializers.CharField()
    stages = StageSerializer(many=True)
    subjects = ReportCardLineSerializer(many=True)
    has_content = serializers.BooleanField(help_text="Há etapa fechada: o PDF pode ser baixado")
    result = serializers.ChoiceField(choices=Outcome.choices, allow_null=True, help_text="Nulo até a publicação")
    attendance_pct = serializers.DecimalField(**PCT, allow_null=True)
