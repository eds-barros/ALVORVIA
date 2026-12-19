"""Serializers da API de pessoas (``/api/v1/people/``).

CPF e RG saem mascarados para quem não tem ``people.identity.view`` (contexto ``show_identity``).
"""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.people.models import (
    Address,
    AuthorizedPickup,
    EmergencyContact,
    GuardianshipLink,
    HealthRecord,
    PedagogicalAccommodation,
    Person,
    PersonContact,
    PersonDocument,
    SpecialNeed,
    Staff,
    Student,
    Teacher,
    TeacherQualification,
)
from apps.people.selectors import mask_document, person_roles

_READ_ONLY = {"id", "created_at", "updated_at"}


def _all_required(fields: list[str], declared: tuple[str, ...] = ()) -> dict[str, dict[str, bool]]:
    """Respostas: todos os campos presentes (o OpenAPI os marca como obrigatórios)."""
    return {name: {"required": True} for name in fields if name not in _READ_ONLY and name not in declared}


def _text(max_length: int) -> serializers.CharField:
    return serializers.CharField(max_length=max_length, required=False, allow_blank=True, default="")


# ------------------------------------------------------------------ respostas


class ContactSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = PersonContact
        fields = ["id", "kind", "value", "is_primary"]
        extra_kwargs = _all_required(fields)


class AddressSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = Address
        fields = [
            "id", "kind", "postal_code", "street", "number", "complement", "district", "city_ibge_code",
            "city_name", "state", "zone", "is_primary",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields)


class EmergencyContactSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = EmergencyContact
        fields = ["id", "name", "relationship", "phone", "priority"]
        extra_kwargs = _all_required(fields)


class StudentSummarySerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()

    class Meta:
        model = Student
        fields = ["id", "registration_number", "unit_id", "status", "is_complete"]
        extra_kwargs = _all_required(fields, ("unit_id",))


class PersonListSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    display_name = serializers.CharField()
    cpf = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    registration_number = serializers.SerializerMethodField()

    class Meta:
        model = Person
        fields = ["id", "full_name", "social_name", "display_name", "birth_date", "cpf", "roles",
                  "registration_number"]  # fmt: skip
        extra_kwargs = _all_required(fields, ("display_name", "cpf", "roles", "registration_number"))

    def get_cpf(self, obj: Person) -> str | None:
        return obj.cpf if self.context.get("show_identity") else mask_document(obj.cpf)

    def get_roles(self, obj: Person) -> list[str]:
        return person_roles(obj)

    def get_registration_number(self, obj: Person) -> str | None:
        student = getattr(obj, "student", None)
        return student.registration_number if student is not None and student.deleted_at is None else None


class PersonDetailSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    display_name = serializers.CharField()
    cpf = serializers.SerializerMethodField()
    rg_number = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    contacts = ContactSerializer(many=True)
    addresses = AddressSerializer(many=True)
    emergency_contacts = EmergencyContactSerializer(many=True)
    student = serializers.SerializerMethodField()
    teacher_id = serializers.SerializerMethodField()
    staff_id = serializers.SerializerMethodField()
    is_minor = serializers.BooleanField()
    has_photo = serializers.SerializerMethodField()

    class Meta:
        model = Person
        fields = [
            "id", "full_name", "social_name", "display_name", "birth_date", "is_minor", "sex", "race_color",
            "nationality", "birth_city_ibge", "birth_state", "cpf", "rg_number", "rg_issuer", "rg_state",
            "mother_name", "father_name", "email", "roles", "contacts", "addresses", "emergency_contacts",
            "student", "teacher_id", "staff_id", "has_photo", "created_at", "updated_at",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("display_name", "is_minor", "has_photo"))

    def get_has_photo(self, obj: Person) -> bool:
        return obj.photo_document_id is not None

    def get_cpf(self, obj: Person) -> str | None:
        return obj.cpf if self.context.get("show_identity") else mask_document(obj.cpf)

    def get_rg_number(self, obj: Person) -> str:
        return obj.rg_number if self.context.get("show_identity") else (mask_document(obj.rg_number) or "")

    def get_roles(self, obj: Person) -> list[str]:
        return person_roles(obj)

    def _role(self, obj: Person, name: str) -> Any:
        role = getattr(obj, name, None)
        return role if role is not None and role.deleted_at is None else None

    @extend_schema_field(StudentSummarySerializer(allow_null=True))
    def get_student(self, obj: Person) -> dict[str, Any] | None:
        student = self._role(obj, "student")
        return StudentSummarySerializer(student).data if student else None

    def get_teacher_id(self, obj: Person) -> str | None:
        teacher = self._role(obj, "teacher")
        return str(teacher.id) if teacher else None

    def get_staff_id(self, obj: Person) -> str | None:
        staff = self._role(obj, "staff")
        return str(staff.id) if staff else None


class PersonRefSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    display_name = serializers.CharField()

    class Meta:
        model = Person
        fields = ["id", "display_name", "birth_date"]
        extra_kwargs = _all_required(fields, ("display_name",))


class StudentSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    person = PersonRefSerializer()
    unit_id = serializers.UUIDField()
    pending = serializers.ListField(child=serializers.CharField())

    class Meta:
        model = Student
        fields = [
            "id", "person", "registration_number", "unit_id", "status", "is_complete", "pending",
            "previous_school", "inep_student_code", "created_at", "updated_at",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("person", "unit_id", "pending"))


class GuardianshipSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    guardian = PersonRefSerializer()
    student_id = serializers.UUIDField()
    restriction_document_id = serializers.UUIDField(allow_null=True)

    class Meta:
        model = GuardianshipLink
        fields = [
            "id", "student_id", "guardian", "relationship", "is_legal_guardian", "is_pedagogical", "is_financial",
            "lives_with_student", "access_restricted", "restriction_reason", "restriction_document_id",
            "valid_from", "valid_until",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("guardian", "student_id", "restriction_document_id"))


class WardSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    """Aluno sob responsabilidade de uma pessoa (HU-CAD-003)."""

    student = StudentSummarySerializer()
    student_name = serializers.CharField(source="student.person.display_name")

    class Meta:
        model = GuardianshipLink
        fields = ["id", "student", "student_name", "relationship", "is_legal_guardian", "is_financial",
                  "access_restricted"]  # fmt: skip
        extra_kwargs = _all_required(fields, ("student", "student_name"))


class AccommodationSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = PedagogicalAccommodation
        fields = ["id", "description", "applies_to", "is_active"]
        extra_kwargs = _all_required(fields)


class PickupSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    photo_document_id = serializers.UUIDField(allow_null=True)

    class Meta:
        model = AuthorizedPickup
        fields = ["id", "name", "document_number", "relationship", "valid_until", "photo_document_id"]
        extra_kwargs = _all_required(fields, ("photo_document_id",))


class HealthRecordSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = HealthRecord
        fields = [
            "blood_type", "allergies", "continuous_medications", "dietary_restrictions", "health_plan_name",
            "health_plan_number", "clinical_notes", "updated_at",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields)


class SpecialNeedSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    report_document_id = serializers.UUIDField(allow_null=True)

    class Meta:
        model = SpecialNeed
        fields = ["id", "category", "diagnosis_description", "cid_code", "has_medical_report", "report_document_id"]
        extra_kwargs = _all_required(fields, ("report_document_id",))


class HealthSerializer(serializers.Serializer):  # type: ignore[type-arg]
    record = HealthRecordSerializer(allow_null=True)
    special_needs = SpecialNeedSerializer(many=True)


class QualificationSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = TeacherQualification
        fields = ["id", "degree", "course_name", "institution_name", "completion_year"]
        extra_kwargs = _all_required(fields)


class TeacherSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    person = PersonRefSerializer()
    qualifications = QualificationSerializer(many=True)

    class Meta:
        model = Teacher
        fields = ["id", "person", "highest_degree", "regime", "contracted_weekly_hours", "lattes_url", "is_active",
                  "qualifications"]  # fmt: skip
        extra_kwargs = _all_required(fields, ("person", "qualifications"))


class StaffSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    person = PersonRefSerializer()
    unit_id = serializers.UUIDField()

    class Meta:
        model = Staff
        fields = ["id", "person", "unit_id", "job_title", "department", "hired_on", "is_active"]
        extra_kwargs = _all_required(fields, ("person", "unit_id"))


class AddressLookupSerializer(serializers.Serializer):  # type: ignore[type-arg]
    postal_code = serializers.CharField()
    street = serializers.CharField()
    district = serializers.CharField()
    city_name = serializers.CharField()
    city_ibge_code = serializers.CharField()
    state = serializers.CharField()


# ------------------------------------------------------------------ entradas


class PersonWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    full_name = serializers.CharField(max_length=200)
    social_name = _text(200)
    birth_date = serializers.DateField(required=False, allow_null=True, default=None)
    sex = serializers.ChoiceField(choices=Person.Sex.choices, default=Person.Sex.NOT_INFORMED)
    race_color = serializers.ChoiceField(choices=Person.RaceColor.choices, default=Person.RaceColor.NOT_DECLARED)
    nationality = serializers.CharField(max_length=2, default="BR")
    birth_city_ibge = _text(7)
    birth_state = _text(2)
    cpf = serializers.CharField(max_length=14, required=False, allow_blank=True, allow_null=True, default=None)
    rg_number = _text(20)
    rg_issuer = _text(20)
    rg_state = _text(2)
    mother_name = _text(200)
    father_name = _text(200)
    email = _text(254)


class PersonCreateSerializer(PersonWriteSerializer):
    confirm_duplicate = serializers.BooleanField(default=False)


class ContactWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    kind = serializers.ChoiceField(choices=PersonContact.Kind.choices)
    value = serializers.CharField(max_length=254)
    is_primary = serializers.BooleanField(default=False)


class ContactsWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    contacts = ContactWriteSerializer(many=True)


class AddressWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    kind = serializers.ChoiceField(choices=Address.Kind.choices, default=Address.Kind.RESIDENTIAL)
    postal_code = serializers.CharField(max_length=9)
    street = serializers.CharField(max_length=150)
    number = serializers.CharField(max_length=20)
    complement = _text(80)
    district = serializers.CharField(max_length=80)
    city_ibge_code = _text(7)
    city_name = serializers.CharField(max_length=80)
    state = serializers.CharField(max_length=2)
    zone = serializers.ChoiceField(choices=Address.Zone.choices, required=False, allow_blank=True, default="")
    is_primary = serializers.BooleanField(default=False)


class AddressesWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    addresses = AddressWriteSerializer(many=True)


class EmergencyContactWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=150)
    relationship = serializers.CharField(max_length=60)
    phone = serializers.CharField(max_length=20)


class EmergencyContactsWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    contacts = EmergencyContactWriteSerializer(many=True)


class StudentWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=Student.Status.choices, default=Student.Status.PROSPECT)
    previous_school = _text(200)
    inep_student_code = _text(12)


class LinkWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    relationship = serializers.ChoiceField(choices=GuardianshipLink.Relationship.choices)
    is_legal_guardian = serializers.BooleanField(default=False)
    is_pedagogical = serializers.BooleanField(default=True)
    is_financial = serializers.BooleanField(default=False)
    lives_with_student = serializers.BooleanField(default=False)
    access_restricted = serializers.BooleanField(default=False)
    restriction_reason = _text(2000)
    restriction_document_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    valid_from = serializers.DateField(required=False, allow_null=True, default=None)
    valid_until = serializers.DateField(required=False, allow_null=True, default=None)


class LinkCreateSerializer(LinkWriteSerializer):
    guardian_id = serializers.UUIDField()


class AccommodationWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    description = serializers.CharField(max_length=2000)
    applies_to = serializers.ChoiceField(
        choices=PedagogicalAccommodation.AppliesTo.choices, default=PedagogicalAccommodation.AppliesTo.BOTH
    )
    is_active = serializers.BooleanField(default=True)


class PickupWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=150)
    document_number = serializers.CharField(max_length=30)
    relationship = serializers.CharField(max_length=60)
    valid_until = serializers.DateField(required=False, allow_null=True, default=None)
    photo_document_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class HealthReadSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class HealthWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    blood_type = _text(3)
    allergies = _text(4000)
    continuous_medications = _text(4000)
    dietary_restrictions = _text(4000)
    health_plan_name = _text(100)
    health_plan_number = _text(40)
    clinical_notes = _text(8000)


class SpecialNeedWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    category = serializers.ChoiceField(choices=SpecialNeed.Category.choices)
    diagnosis_description = _text(4000)
    cid_code = _text(20)
    has_medical_report = serializers.BooleanField(default=False)
    report_document_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class QualificationWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    degree = serializers.ChoiceField(choices=Teacher.Degree.choices)
    course_name = serializers.CharField(max_length=150)
    institution_name = serializers.CharField(max_length=150)
    completion_year = serializers.IntegerField(required=False, allow_null=True, default=None)


class TeacherWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    highest_degree = serializers.ChoiceField(choices=Teacher.Degree.choices)
    regime = serializers.ChoiceField(choices=Teacher.Regime.choices)
    contracted_weekly_hours = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True, default=None
    )
    lattes_url = serializers.URLField(required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(default=True)
    qualifications = QualificationWriteSerializer(many=True, required=False, default=list)


class StaffWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    unit_id = serializers.UUIDField()
    job_title = serializers.CharField(max_length=100)
    department = _text(100)
    hired_on = serializers.DateField(required=False, allow_null=True, default=None)
    is_active = serializers.BooleanField(default=True)


class AnonymizeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    reason = serializers.CharField(max_length=500)


# ------------------------------------------------------------------ documentos e foto


class DocumentVersionSerializer(serializers.Serializer):  # type: ignore[type-arg]
    id = serializers.UUIDField()
    version = serializers.IntegerField()
    original_filename = serializers.CharField()
    content_type = serializers.CharField()
    size_bytes = serializers.IntegerField()
    scan_status = serializers.CharField()
    created_at = serializers.DateTimeField()


class PersonDocumentSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    current_version = serializers.SerializerMethodField()
    is_expired = serializers.SerializerMethodField()

    class Meta:
        model = PersonDocument
        fields = [
            "id", "kind", "number", "issued_on", "expires_on", "is_expired", "status", "rejection_reason",
            "verified_at", "document_id", "current_version", "created_at",
        ]  # fmt: skip
        extra_kwargs = _all_required(fields, ("current_version", "is_expired"))

    @extend_schema_field(DocumentVersionSerializer(allow_null=True))
    def get_current_version(self, obj: PersonDocument) -> dict[str, Any] | None:
        version = self.context.get("versions", {}).get(obj.document_id)
        return DocumentVersionSerializer(version).data if version is not None else None

    def get_is_expired(self, obj: PersonDocument) -> bool:
        from django.utils import timezone

        return obj.expires_on is not None and obj.expires_on < timezone.localdate()


class PersonDocumentUploadSerializer(serializers.Serializer):  # type: ignore[type-arg]
    kind = serializers.ChoiceField(choices=PersonDocument.Kind.choices)
    number = _text(40)
    issued_on = serializers.DateField(required=False, allow_null=True, default=None)
    expires_on = serializers.DateField(required=False, allow_null=True, default=None)
    file = serializers.FileField()


class FileUploadSerializer(serializers.Serializer):  # type: ignore[type-arg]
    file = serializers.FileField()


class DocumentReviewSerializer(serializers.Serializer):  # type: ignore[type-arg]
    approve = serializers.BooleanField()
    reason = _text(300)


class DownloadRequestSerializer(serializers.Serializer):  # type: ignore[type-arg]
    version_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    reason = _text(500)


class DownloadSerializer(serializers.Serializer):  # type: ignore[type-arg]
    url = serializers.CharField()
    expires_in = serializers.IntegerField()
    filename = serializers.CharField()
