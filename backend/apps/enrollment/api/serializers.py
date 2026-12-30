"""Serializers da API de matrícula."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.enrollment.models import Contract, Enrollment, EnrollmentMovement, Holder, PreEnrollment
from apps.enrollment.services import REASON_MAX


class EnrollmentSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    student_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    academic_period_id = serializers.UUIDField()
    period_name = serializers.CharField()
    class_group_id = serializers.UUIDField(allow_null=True)
    class_group_name = serializers.CharField()
    financial_guardian_id = serializers.UUIDField()
    financial_guardian_name = serializers.CharField()
    payment_plan_name = serializers.CharField(help_text="Vazio quando vale o plano principal da série")
    kind = serializers.ChoiceField(choices=Enrollment.Kind.choices)
    status = serializers.ChoiceField(choices=Enrollment.Status.choices)
    over_capacity = serializers.BooleanField()
    over_capacity_reason = serializers.CharField()
    notes = serializers.CharField()
    sections_total = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    confirmed_at = serializers.DateTimeField(allow_null=True)
    cancelled_at = serializers.DateTimeField(allow_null=True)
    cancel_reason = serializers.CharField()
    contract_status = serializers.ChoiceField(choices=Contract.Status.choices, allow_null=True)


class EnrollmentWriteSerializer(serializers.Serializer[Any]):
    student_id = serializers.UUIDField()
    class_group_id = serializers.UUIDField()
    financial_guardian_id = serializers.UUIDField()
    over_capacity_reason = serializers.CharField(required=False, allow_blank=True, max_length=REASON_MAX, default="")
    notes = serializers.CharField(required=False, allow_blank=True, max_length=REASON_MAX, default="")


class CancelSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=REASON_MAX)


class MovementWriteSerializer(serializers.Serializer[Any]):
    kind = serializers.ChoiceField(choices=EnrollmentMovement.Kind.choices)
    effective_date = serializers.DateField()
    reason = serializers.CharField(max_length=REASON_MAX)
    class_group_id = serializers.UUIDField(allow_null=True, default=None, help_text="Destino da transferência interna")
    destination_school = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")
    over_capacity_reason = serializers.CharField(required=False, allow_blank=True, max_length=REASON_MAX, default="")


class MovementSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    enrollment_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    kind = serializers.ChoiceField(choices=EnrollmentMovement.Kind.choices)
    status = serializers.ChoiceField(choices=EnrollmentMovement.Status.choices)
    effective_date = serializers.DateField()
    reason = serializers.CharField()
    unit_name = serializers.CharField()
    class_group_name = serializers.CharField()
    to_unit_name = serializers.CharField()
    to_class_group_name = serializers.CharField()
    destination_school = serializers.CharField()
    created_at = serializers.DateTimeField()
    has_statement = serializers.BooleanField(help_text="Há declaração de transferência disponível")


class EnrollmentMovementsSerializer(serializers.Serializer[Any]):
    movements = MovementSerializer(many=True)
    allowed_kinds = serializers.ListField(child=serializers.ChoiceField(choices=EnrollmentMovement.Kind.choices))
    other_enrollments = serializers.ListField(
        child=serializers.CharField(), help_text="Períodos com outra matrícula vigente do aluno"
    )


class TransferOptionSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    shift_label = serializers.CharField()
    unit_name = serializers.CharField()
    period_name = serializers.CharField()
    capacity = serializers.IntegerField()
    taken = serializers.IntegerField()
    available = serializers.IntegerField()


class ClassGroupOccupancySerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    level_name = serializers.CharField()
    program_name = serializers.CharField()
    education_level = serializers.CharField()
    status = serializers.CharField()
    capacity = serializers.IntegerField()
    taken = serializers.IntegerField()
    available = serializers.IntegerField()


class StudentOptionSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    registration_number = serializers.CharField()
    unit_id = serializers.UUIDField()
    status = serializers.CharField()
    is_complete = serializers.BooleanField()


class GuardianOptionSerializer(serializers.Serializer[Any]):
    person_id = serializers.UUIDField()
    name = serializers.CharField()
    relationship = serializers.CharField()
    is_default = serializers.BooleanField()


class DocumentStatusSerializer(serializers.Serializer[Any]):
    requirement_id = serializers.UUIDField()
    kind = serializers.CharField()
    kind_label = serializers.CharField()
    holder = serializers.ChoiceField(choices=Holder.choices)
    person_id = serializers.UUIDField()
    person_name = serializers.CharField()
    status = serializers.CharField(help_text="missing, pending, rejected, expired, verified ou waived")
    reason = serializers.CharField()


class ContractSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=Contract.Status.choices)
    is_electronic = serializers.BooleanField()
    template_version = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    sent_at = serializers.DateTimeField(allow_null=True)
    expires_at = serializers.DateTimeField(allow_null=True)
    signed_at = serializers.DateTimeField(allow_null=True)
    cancel_reason = serializers.CharField()


class ContractSignerSerializer(serializers.Serializer[Any]):
    person_id = serializers.UUIDField()
    name = serializers.CharField()
    email = serializers.CharField(help_text="Vazio quando não há e-mail no cadastro")


class RequirementsSerializer(serializers.Serializer[Any]):
    documents_required = serializers.BooleanField()
    contract_required = serializers.BooleanField()
    pending = serializers.ListField(child=serializers.CharField())
    documents = DocumentStatusSerializer(many=True)
    contracts = ContractSerializer(many=True)
    has_template = serializers.BooleanField()
    electronic_available = serializers.BooleanField()
    signer = ContractSignerSerializer(
        allow_null=True, help_text="Quem recebe o contrato eletrônico; só na matrícula pendente"
    )
    can_simulate = serializers.BooleanField()


class ContractCreateSerializer(serializers.Serializer[Any]):
    electronic = serializers.BooleanField()


class SignedFileSerializer(serializers.Serializer[Any]):
    file = serializers.FileField()


class SimulateSerializer(serializers.Serializer[Any]):
    refuse = serializers.BooleanField(default=False)


class ContractDownloadSerializer(serializers.Serializer[Any]):
    url = serializers.CharField()
    expires_in = serializers.IntegerField()
    filename = serializers.CharField()


class DocumentRequirementSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField(read_only=True)
    kind = serializers.CharField(max_length=20)
    kind_label = serializers.CharField(read_only=True)
    holder = serializers.ChoiceField(choices=Holder.choices)
    program_id = serializers.UUIDField(allow_null=True, default=None)
    program_name = serializers.CharField(read_only=True)


class LabeledOptionSerializer(serializers.Serializer[Any]):
    value = serializers.CharField()
    label = serializers.CharField()  # type: ignore[assignment]


class RequirementSettingsSerializer(serializers.Serializer[Any]):
    requirements = DocumentRequirementSerializer(many=True)
    kinds = LabeledOptionSerializer(many=True)


class ContractTemplateSerializer(serializers.Serializer[Any]):
    version = serializers.IntegerField(read_only=True, help_text="0 enquanto não houver modelo publicado")
    title = serializers.CharField(max_length=150)
    body = serializers.CharField(max_length=100_000)
    published_at = serializers.DateTimeField(read_only=True, allow_null=True)
    fields_available = LabeledOptionSerializer(many=True, read_only=True)


# ------------------------------------------------------------------ pré-matrícula online (RF-MAT-004)


class OfferLevelSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    program_name = serializers.CharField()
    shifts = LabeledOptionSerializer(many=True)


class OfferPeriodSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    levels = OfferLevelSerializer(many=True)


class OfferUnitSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    periods = OfferPeriodSerializer(many=True)


class PreEnrollmentOfferSerializer(serializers.Serializer[Any]):
    institution_name = serializers.CharField()
    units = OfferUnitSerializer(many=True)


class PreEnrollmentStartSerializer(serializers.Serializer[Any]):
    unit_id = serializers.UUIDField()
    academic_period_id = serializers.UUIDField()
    level_id = serializers.UUIDField()
    preferred_shift = serializers.CharField(max_length=10, required=False, allow_blank=True, default="")
    student_name = serializers.CharField(max_length=200)
    student_birth_date = serializers.DateField()
    student_cpf = serializers.CharField(max_length=14, required=False, allow_blank=True, default="")
    guardian_name = serializers.CharField(max_length=200)
    guardian_cpf = serializers.CharField(max_length=14)
    guardian_email = serializers.EmailField(max_length=254)
    guardian_phone = serializers.CharField(max_length=20)
    relationship = serializers.ChoiceField(choices=PreEnrollment.Relationship.choices)


class PreEnrollmentAccessSerializer(serializers.Serializer[Any]):
    protocol = serializers.CharField(max_length=12)
    access_code = serializers.CharField(max_length=20)


class PreEnrollmentUploadSerializer(PreEnrollmentAccessSerializer):
    kind = serializers.CharField(max_length=20)
    holder = serializers.ChoiceField(choices=Holder.choices)
    file = serializers.FileField()


class RequiredDocumentSerializer(serializers.Serializer[Any]):
    kind = serializers.CharField()
    kind_label = serializers.CharField()
    holder = serializers.ChoiceField(choices=Holder.choices)
    is_sent = serializers.BooleanField()


class PreEnrollmentPublicSerializer(serializers.Serializer[Any]):
    """O que o responsável vê: nunca CPF, contato ou dados de outros cadastros."""

    protocol = serializers.CharField()
    status = serializers.ChoiceField(choices=PreEnrollment.Status.choices)
    student_first_name = serializers.CharField()
    level_name = serializers.CharField()
    submitted_at = serializers.DateTimeField(allow_null=True)
    documents = RequiredDocumentSerializer(many=True)


class PreEnrollmentCreatedSerializer(PreEnrollmentPublicSerializer):
    access_code = serializers.CharField(help_text="Mostrado uma única vez")


class PreEnrollmentRowSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    protocol = serializers.CharField()
    status = serializers.ChoiceField(choices=PreEnrollment.Status.choices)
    student_name = serializers.CharField()
    guardian_name = serializers.CharField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    academic_period_id = serializers.UUIDField()
    period_name = serializers.CharField()
    level_name = serializers.CharField()
    submitted_at = serializers.DateTimeField(allow_null=True)


class PersonMatchSerializer(serializers.Serializer[Any]):
    person_id = serializers.UUIDField()
    name = serializers.CharField()
    by_cpf = serializers.BooleanField()
    registration_number = serializers.CharField()


class PreEnrollmentDocumentSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    kind_label = serializers.CharField()
    holder = serializers.ChoiceField(choices=Holder.choices)


class PreEnrollmentDetailSerializer(PreEnrollmentRowSerializer):
    level_id = serializers.UUIDField()
    preferred_shift = serializers.CharField()
    student_birth_date = serializers.DateField()
    student_cpf = serializers.CharField()
    guardian_cpf = serializers.CharField()
    guardian_email = serializers.CharField()
    guardian_phone = serializers.CharField()
    relationship = serializers.ChoiceField(choices=PreEnrollment.Relationship.choices)
    decided_at = serializers.DateTimeField(allow_null=True)
    rejection_reason = serializers.CharField()
    enrollment_id = serializers.UUIDField(allow_null=True)
    documents = PreEnrollmentDocumentSerializer(many=True)
    student_matches = PersonMatchSerializer(many=True)
    guardian_matches = PersonMatchSerializer(many=True)


class PreEnrollmentConvertSerializer(serializers.Serializer[Any]):
    class_group_id = serializers.UUIDField()
    is_legal_guardian = serializers.BooleanField()
    confirm_matches = serializers.BooleanField(default=False)
    student_person_id = serializers.UUIDField(allow_null=True, default=None)
    over_capacity_reason = serializers.CharField(required=False, allow_blank=True, max_length=REASON_MAX, default="")


# ------------------------------------------------------------------ rematrícula (RF-MAT-007)


class CampaignWindowSerializer(serializers.Serializer[Any]):
    opens_on = serializers.DateField()
    closes_on = serializers.DateField()


class CampaignWriteSerializer(CampaignWindowSerializer):
    unit_id = serializers.UUIDField()
    from_period_id = serializers.UUIDField()
    to_period_id = serializers.UUIDField()


class CampaignSummarySerializer(serializers.Serializer[Any]):
    eligible = serializers.IntegerField()
    not_started = serializers.IntegerField()
    requested = serializers.IntegerField()
    confirmed = serializers.IntegerField()
    blocked_debt = serializers.IntegerField()
    no_class = serializers.IntegerField()


SITUATIONS = ["not_started", "requested", "confirmed", "blocked_debt", "no_class"]


class CampaignSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    unit_id = serializers.UUIDField()
    unit_name = serializers.CharField()
    from_period_name = serializers.CharField()
    to_period_name = serializers.CharField()
    opens_on = serializers.DateField()
    closes_on = serializers.DateField()
    state = serializers.ChoiceField(choices=["scheduled", "open", "closed"])
    summary = CampaignSummarySerializer()


class CampaignStudentSerializer(serializers.Serializer[Any]):
    student_id = serializers.UUIDField()
    student_name = serializers.CharField()
    registration_number = serializers.CharField()
    level_name = serializers.CharField()
    situation = serializers.ChoiceField(choices=SITUATIONS)
    enrollment_id = serializers.UUIDField(allow_null=True)


class CampaignDetailSerializer(CampaignSerializer):
    students = CampaignStudentSerializer(many=True)


class PlanLineSerializer(serializers.Serializer[Any]):
    sequence = serializers.IntegerField()
    due_date = serializers.DateField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)


class PlanOfferSerializer(serializers.Serializer[Any]):
    """O que seria cobrado se a matrícula fosse efetivada hoje, sem bolsas e descontos."""

    id = serializers.UUIDField()
    name = serializers.CharField()
    version = serializers.CharField(help_text="Devolvida no pedido, para recusar condições que mudaram")
    total_amount = serializers.DecimalField(max_digits=12, decimal_places=2, source="total")
    first_on_enrollment = serializers.BooleanField(help_text="A primeira parcela vence na efetivação")
    punctuality_pct = serializers.DecimalField(max_digits=5, decimal_places=2)
    installments = PlanLineSerializer(many=True, source="lines")


class RenewalClassGroupSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    level_name = serializers.CharField()
    shift_label = serializers.CharField()
    has_seats = serializers.BooleanField()
    payment_plans = PlanOfferSerializer(many=True)


class RenewalDocumentSerializer(serializers.Serializer[Any]):
    requirement_id = serializers.UUIDField()
    kind_label = serializers.CharField()
    person_name = serializers.CharField()
    status = serializers.CharField(help_text="missing, pending, rejected, expired, verified ou waived")
    can_send = serializers.BooleanField()


class RenewalEnrollmentSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    class_group_name = serializers.CharField()
    status = serializers.ChoiceField(choices=Enrollment.Status.choices)
    payment_plan = PlanOfferSerializer(allow_null=True)
    documents = RenewalDocumentSerializer(many=True)
    contract_required = serializers.BooleanField()
    contract_status = serializers.ChoiceField(choices=Contract.Status.choices, allow_null=True)


class PortalReEnrollmentSerializer(serializers.Serializer[Any]):
    student_id = serializers.UUIDField()
    student_name = serializers.CharField()
    period_name = serializers.CharField()
    current_level_name = serializers.CharField()
    closes_on = serializers.DateField()
    situation = serializers.ChoiceField(choices=SITUATIONS)
    class_groups = RenewalClassGroupSerializer(many=True)
    enrollment = RenewalEnrollmentSerializer(allow_null=True)


class RenewalRequestSerializer(serializers.Serializer[Any]):
    student_id = serializers.UUIDField()
    class_group_id = serializers.UUIDField()
    payment_plan_id = serializers.UUIDField(
        required=False, allow_null=True, default=None, help_text="Obrigatório quando a turma tem planos"
    )
    payment_plan_version = serializers.CharField(required=False, allow_blank=True, default="", max_length=40)


class EnrollmentSummarySerializer(serializers.Serializer):  # type: ignore[type-arg]
    active_students = serializers.IntegerField(help_text="Alunos com matrícula ativa nos períodos em andamento")
    active_class_groups = serializers.IntegerField(help_text="Turmas em que eles estão")
    pending = serializers.IntegerField(help_text="Aguardando efetivação")
    contracts_failed = serializers.IntegerField(help_text="Das pendentes, com falha no envio do contrato")
    failed_enrollment_id = serializers.UUIDField(allow_null=True, help_text="Preenchido quando há uma só falha")
