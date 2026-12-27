"""Serializers da API do núcleo (``/api/v1/institution/``)."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.institution.models import AcademicPeriod, CalendarEvent, EducationLevel, GradingPeriod, Unit

_READ_ONLY = {"id", "created_at", "updated_at"}


def _all_required(fields: list[str], declared: tuple[str, ...] = ()) -> dict[str, dict[str, bool]]:
    """Respostas: todos os campos presentes (o OpenAPI os marca como obrigatórios)."""
    return {name: {"required": True} for name in fields if name not in _READ_ONLY and name not in declared}


class UnitSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    parent_id = serializers.UUIDField(allow_null=True)

    class Meta:
        model = Unit
        fields = [
            "id", "code", "name", "kind", "offers_basic", "offers_higher", "parent_id", "cnpj", "inep_code",
            "emec_code", "timezone", "postal_code", "street", "number", "complement", "district",
            "city_ibge_code", "city_name", "state", "phone", "email", "is_active", "created_at", "updated_at",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("parent_id",))


class UnitOptionSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = Unit
        fields = ["id", "code", "name", "offers_basic", "offers_higher"]
        extra_kwargs = _all_required(fields, ())


class UnitWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.CharField(max_length=20)
    name = serializers.CharField(max_length=150)
    kind = serializers.ChoiceField(choices=Unit.Kind.choices)
    offers_basic = serializers.BooleanField(default=False)
    offers_higher = serializers.BooleanField(default=False)
    parent_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    cnpj = serializers.CharField(max_length=18, required=False, allow_blank=True, default="")
    inep_code = serializers.CharField(max_length=10, required=False, allow_blank=True, default="")
    emec_code = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    timezone = serializers.CharField(max_length=40, required=False, default="America/Sao_Paulo")
    postal_code = serializers.CharField(max_length=9, required=False, allow_blank=True, default="")
    street = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    number = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    complement = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    district = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    city_ibge_code = serializers.CharField(max_length=7, required=False, allow_blank=True, default="")
    city_name = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    state = serializers.CharField(max_length=2, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(default=True)


class GradingPeriodSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = GradingPeriod
        fields = [
            "id", "sequence", "name", "start_date", "end_date", "entry_deadline", "status", "is_final_assessment",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ())


class GradingPeriodWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    sequence = serializers.IntegerField(min_value=1, max_value=20)
    name = serializers.CharField(max_length=40)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    entry_deadline = serializers.DateField()
    is_final_assessment = serializers.BooleanField(default=False)
    status = serializers.ChoiceField(choices=GradingPeriod.Status.choices, default=GradingPeriod.Status.OPEN)


class PeriodSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField(source="unit.name")

    class Meta:
        model = AcademicPeriod
        fields = [
            "id", "unit_id", "unit_name", "education_level", "kind", "name", "year", "sequence", "start_date",
            "end_date", "status", "school_weekdays",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("unit_id", "unit_name"))


class PeriodDetailSerializer(PeriodSerializer):
    grading_periods = GradingPeriodSerializer(many=True)

    class Meta(PeriodSerializer.Meta):
        fields = [*PeriodSerializer.Meta.fields, "grading_periods"]


class PeriodWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    education_level = serializers.ChoiceField(choices=EducationLevel.choices)
    kind = serializers.ChoiceField(choices=AcademicPeriod.Kind.choices)
    name = serializers.CharField(max_length=40)
    year = serializers.IntegerField(min_value=2000, max_value=2100)
    sequence = serializers.IntegerField(min_value=1, max_value=12, default=1)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    school_weekdays = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=7), min_length=1, max_length=7, default=[1, 2, 3, 4, 5]
    )


class PeriodStatusSerializer(serializers.Serializer):  # type: ignore[type-arg]
    status = serializers.ChoiceField(choices=AcademicPeriod.Status.choices)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class SchoolDaysSerializer(serializers.Serializer):  # type: ignore[type-arg]
    school_days = serializers.IntegerField()
    daily_hours = serializers.DecimalField(max_digits=5, decimal_places=2)
    expected_hours = serializers.DecimalField(max_digits=8, decimal_places=2)
    min_school_days = serializers.IntegerField(allow_null=True)
    min_hours = serializers.IntegerField(allow_null=True)
    deficit_days = serializers.IntegerField()
    deficit_hours = serializers.DecimalField(max_digits=8, decimal_places=2)
    below_minimum = serializers.BooleanField()


class EventSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    academic_period_id = serializers.UUIDField(allow_null=True)

    class Meta:
        model = CalendarEvent
        fields = [
            "id", "unit_id", "academic_period_id", "kind", "title", "description", "start_date", "end_date",
            "suspends_classes", "counts_as_school_day", "is_public",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("unit_id", "academic_period_id"))


class EventWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    academic_period_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    kind = serializers.ChoiceField(choices=CalendarEvent.Kind.choices)
    title = serializers.CharField(max_length=150)
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    is_public = serializers.BooleanField(default=True)


class ParameterSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.CharField()
    name = serializers.CharField()
    description = serializers.CharField()
    type = serializers.CharField()
    group = serializers.CharField()
    nullable = serializers.BooleanField()
    unit_scope = serializers.BooleanField()
    min_value = serializers.CharField(allow_null=True)
    max_value = serializers.CharField(allow_null=True)
    pending_validation = serializers.CharField()
    default = serializers.JSONField(allow_null=True)
    value = serializers.JSONField(allow_null=True)
    origin = serializers.ChoiceField(choices=["unit", "institution", "default"])
    institution_value = serializers.JSONField(allow_null=True)
    has_institution_value = serializers.BooleanField()
    unit_value = serializers.JSONField(allow_null=True)
    has_unit_value = serializers.BooleanField()


class BrandingSerializer(serializers.Serializer):  # type: ignore[type-arg]
    primary_color = serializers.CharField(allow_null=True)
    display_name = serializers.CharField()
    #: Muda a cada envio; ausente quando a escola não tem logotipo.
    logo_version = serializers.UUIDField(allow_null=True)


class LogoUploadSerializer(serializers.Serializer):  # type: ignore[type-arg]
    file = serializers.FileField()


class LogoSavedSerializer(serializers.Serializer):  # type: ignore[type-arg]
    #: Falso enquanto a verificação antimalware não termina.
    visible = serializers.BooleanField()


class ParameterWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    value = serializers.JSONField(allow_null=True)


def parameter_body(resolved: Any) -> dict[str, Any]:
    """Corpo da resposta de um parâmetro resolvido (decimais como texto)."""
    d = resolved.definition
    return {
        "code": d.code,
        "name": d.label,
        "description": d.help_text,
        "type": d.type,
        "group": d.group,
        "nullable": d.nullable,
        "unit_scope": d.unit_scope,
        "min_value": None if d.min_value is None else str(d.min_value),
        "max_value": None if d.max_value is None else str(d.max_value),
        "pending_validation": d.pending_validation,
        "default": d.to_json(d.default),
        "value": d.to_json(resolved.value),
        "origin": resolved.source,
        "institution_value": d.to_json(resolved.institution_value),
        "has_institution_value": resolved.has_institution_value,
        "unit_value": d.to_json(resolved.unit_value),
        "has_unit_value": resolved.has_unit_value,
    }
