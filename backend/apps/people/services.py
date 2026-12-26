"""Regras do cadastro de pessoas (RF-CAD-001 a 010, RF-CAD-016; RN-CAD-001 a 008; RN-LGPD-004).

Toda escrita é auditada com as diferenças; campos restritos e sensíveis aparecem mascarados na
trilha. A leitura de saúde e necessidades especiais é auditada em ``selectors.read_health``.
"""

from __future__ import annotations

import contextlib
import re
import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Model, Q
from django.utils import timezone

from apps.audit.interfaces import AuditAction, compute_changes, record
from apps.core.data_classification import DataClass
from apps.core.events import DomainEvent, publish
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.core.validators import is_valid_cpf, normalize_cpf
from apps.documents.interfaces import (
    Download,
    UploadedFile,
    add_version,
    create_document,
    delete_document,
    document_owned_by,
    download_url,
    purge_document,
    transfer_document,
)
from apps.institution.interfaces import next_registration_number, unit_exists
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

_DIGITS = re.compile(r"\D")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_UF = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
    "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
}  # fmt: skip
#: RN-CAD-002: menor de idade é quem tem menos de 18 anos (emancipação A VALIDAR).
AGE_OF_MAJORITY = 18
MIN_REASON = 10


def _invalid(field_name: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field_name: [message]})


def _snapshot(obj: Model, fields: tuple[str, ...]) -> dict[str, Any]:
    return {name: getattr(obj, name) for name in fields}


def _audit(
    action: str, obj: Model, before: dict[str, Any] | None, after: dict[str, Any] | None,
    *, unit_id: uuid.UUID | None = None, reason: str = "",
) -> None:  # fmt: skip
    record(
        action,
        entity_type=obj._meta.label,
        entity_id=obj.pk,
        unit_id=unit_id,
        changes=compute_changes(type(obj), before, after),
        reason=reason,
    )


def _get_person(person_id: uuid.UUID, *, lock: bool = False) -> Person:
    qs = Person.objects.filter(id=person_id, anonymized_at__isnull=True)
    if lock:
        qs = qs.select_for_update()
    person: Person | None = qs.first()
    if person is None:
        raise NotFoundError("Pessoa não encontrada.", code="person_not_found")
    return person


def _get_student(student_id: uuid.UUID) -> Student:
    student: Student | None = Student.objects.select_related("person").filter(id=student_id).first()
    if student is None:
        raise NotFoundError("Aluno não encontrado.", code="student_not_found")
    return student


def age_on(birth_date: date, reference: date) -> int:
    """Idade completa em anos na data de referência."""
    years = reference.year - birth_date.year
    if (reference.month, reference.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years


def is_minor(birth_date: date | None, reference: date | None = None) -> bool:
    """RN-CAD-002. Sem data de nascimento, trata como menor (o cadastro fica incompleto)."""
    if birth_date is None:
        return True
    return age_on(birth_date, reference or timezone.localdate()) < AGE_OF_MAJORITY


# ------------------------------------------------------------------ pessoa (RF-CAD-001/002, RN-CAD-001)

PERSON_FIELDS = (
    "full_name", "social_name", "birth_date", "sex", "race_color", "nationality", "birth_city_ibge",
    "birth_state", "cpf", "rg_number", "rg_issuer", "rg_state", "mother_name", "father_name", "email",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class PersonInput:
    full_name: str
    social_name: str = ""
    birth_date: date | None = None
    sex: str = Person.Sex.NOT_INFORMED
    race_color: str = Person.RaceColor.NOT_DECLARED
    nationality: str = "BR"
    birth_city_ibge: str = ""
    birth_state: str = ""
    cpf: str | None = None
    rg_number: str = ""
    rg_issuer: str = ""
    rg_state: str = ""
    mother_name: str = ""
    father_name: str = ""
    email: str = ""


def _clean_person(data: PersonInput) -> dict[str, Any]:
    values = {name: getattr(data, name) for name in PERSON_FIELDS}
    for name in ("full_name", "social_name", "mother_name", "father_name", "rg_number", "rg_issuer", "email"):
        values[name] = " ".join(str(values[name] or "").split()) if name != "email" else values[name].strip()
    if not values["full_name"]:
        raise _invalid("full_name", "Informe o nome civil.")
    cpf = normalize_cpf(values["cpf"] or "")
    if cpf and not is_valid_cpf(cpf):
        raise _invalid("cpf", "CPF inválido.", code="invalid_cpf")
    values["cpf"] = cpf or None
    if values["birth_date"] and values["birth_date"] > timezone.localdate():
        raise _invalid("birth_date", "A data de nascimento não pode ser futura.")
    for name in ("birth_state", "rg_state"):
        values[name] = values[name].upper()
        if values[name] and values[name] not in _UF:
            raise _invalid(name, "UF inválida.")
    values["nationality"] = values["nationality"].upper()
    if not re.fullmatch(r"[A-Z]{2}", values["nationality"]):
        raise _invalid("nationality", "Use o código ISO de duas letras.")
    if values["birth_city_ibge"] and not re.fullmatch(r"\d{7}", values["birth_city_ibge"]):
        raise _invalid("birth_city_ibge", "Código IBGE com 7 dígitos.")
    if values["email"] and not _EMAIL.match(values["email"]):
        raise _invalid("email", "E-mail inválido.")
    return values


def _check_cpf(cpf: str | None, *, exclude_id: uuid.UUID | None = None) -> None:
    if not cpf:
        return
    existing = Person.objects.filter(cpf=cpf).exclude(id=exclude_id).values_list("id", flat=True).first()
    if existing:
        raise ConflictError(
            "Já existe uma pessoa com este CPF. Reutilize o cadastro existente.",
            code="person_cpf_exists",
            errors={"cpf": ["CPF já cadastrado."], "existing_person_id": [str(existing)]},
        )


def possible_duplicates(
    full_name: str, birth_date: date | None, mother_name: str = "", *, exclude_id: uuid.UUID | None = None
) -> list[Person]:
    """RN-CAD-001: mesmas iniciais de nome, data de nascimento e mãe (quando informada)."""
    if not birth_date or not full_name.strip():
        return []
    qs = Person.objects.filter(
        full_name__iexact=" ".join(full_name.split()), birth_date=birth_date, anonymized_at__isnull=True
    ).exclude(id=exclude_id)
    if mother_name.strip():
        qs = qs.filter(Q(mother_name__iexact=" ".join(mother_name.split())) | Q(mother_name=""))
    return list(qs[:5])


@transaction.atomic
def create_person(data: PersonInput, *, confirm_duplicate: bool = False) -> Person:
    """Cria a pessoa. CPF repetido: 409 com a pessoa existente. Sem CPF: alerta de possível duplicidade."""
    values = _clean_person(data)
    _check_cpf(values["cpf"])
    if not values["cpf"] and not confirm_duplicate:
        duplicates = possible_duplicates(values["full_name"], values["birth_date"], values["mother_name"])
        if duplicates:
            raise ConflictError(
                "Há cadastro com o mesmo nome, data de nascimento e mãe. Confirme para criar mesmo assim.",
                code="person_possible_duplicate",
                errors={"existing_person_id": [str(p.id) for p in duplicates]},
            )
    try:
        with transaction.atomic():
            person: Person = Person.objects.create(**values)
    except IntegrityError:
        _check_cpf(values["cpf"])
        raise
    _audit(AuditAction.CREATE, person, None, _snapshot(person, PERSON_FIELDS))
    return person


@transaction.atomic
def update_person(person_id: uuid.UUID, data: PersonInput) -> Person:
    person = _get_person(person_id, lock=True)
    before = _snapshot(person, PERSON_FIELDS)
    values = _clean_person(data)
    _check_cpf(values["cpf"], exclude_id=person.id)
    for name, value in values.items():
        setattr(person, name, value)
    person.save()
    _audit(AuditAction.UPDATE, person, before, _snapshot(person, PERSON_FIELDS))
    if before["birth_date"] != person.birth_date and hasattr(person, "student"):
        refresh_student_completeness(person.student.id)
    return person


@dataclass(frozen=True, slots=True)
class ContactInput:
    kind: str
    value: str
    is_primary: bool = False


@transaction.atomic
def set_contacts(person_id: uuid.UUID, contacts: list[ContactInput]) -> list[PersonContact]:
    """Substitui os contatos da pessoa (um principal por tipo)."""
    person = _get_person(person_id, lock=True)
    primaries: set[str] = set()
    cleaned: list[ContactInput] = []
    for index, item in enumerate(contacts):
        value = item.value.strip()
        if item.kind in (PersonContact.Kind.MOBILE, PersonContact.Kind.PHONE, PersonContact.Kind.WHATSAPP):
            value = _DIGITS.sub("", value)
            if not 10 <= len(value) <= 13:  # noqa: PLR2004 (DDD + número, com ou sem DDI)
                raise _invalid(f"contacts.{index}.value", "Telefone inválido.")
        elif not _EMAIL.match(value):
            raise _invalid(f"contacts.{index}.value", "E-mail inválido.")
        if item.is_primary:
            if item.kind in primaries:
                raise _invalid(f"contacts.{index}.is_primary", "Apenas um contato principal por tipo.")
            primaries.add(item.kind)
        cleaned.append(ContactInput(kind=item.kind, value=value, is_primary=item.is_primary))
    before = sorted(person.contacts.values_list("kind", "value"))
    person.contacts.all().delete()
    created = [PersonContact.objects.create(person=person, **vars_of(c)) for c in cleaned]
    record(
        AuditAction.UPDATE,
        entity_type=Person._meta.label,
        entity_id=person.id,
        changes={"contacts": {"from": "***" if before else None, "to": "***" if created else None}},
    )
    return created


def vars_of(obj: Any) -> dict[str, Any]:
    """Campos de um dataclass com ``slots``."""
    return {name: getattr(obj, name) for name in obj.__slots__}


ADDRESS_FIELDS = (
    "kind", "postal_code", "street", "number", "complement", "district", "city_ibge_code", "city_name",
    "state", "zone", "is_primary",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class AddressInput:
    postal_code: str
    street: str
    number: str
    district: str
    city_name: str
    state: str
    kind: str = Address.Kind.RESIDENTIAL
    complement: str = ""
    city_ibge_code: str = ""
    zone: str = ""
    is_primary: bool = False


@transaction.atomic
def set_addresses(person_id: uuid.UUID, addresses: list[AddressInput]) -> list[Address]:
    """Substitui os endereços da pessoa (no máximo um principal)."""
    person = _get_person(person_id, lock=True)
    if sum(1 for a in addresses if a.is_primary) > 1:
        raise _invalid("addresses", "Apenas um endereço principal.")
    cleaned = []
    for index, item in enumerate(addresses):
        values = vars_of(item)
        values["postal_code"] = _DIGITS.sub("", values["postal_code"])
        if len(values["postal_code"]) != 8:  # noqa: PLR2004
            raise _invalid(f"addresses.{index}.postal_code", "CEP com 8 dígitos.")
        values["state"] = values["state"].upper()
        if values["state"] not in _UF:
            raise _invalid(f"addresses.{index}.state", "UF inválida.")
        if values["city_ibge_code"] and not re.fullmatch(r"\d{7}", values["city_ibge_code"]):
            raise _invalid(f"addresses.{index}.city_ibge_code", "Código IBGE com 7 dígitos.")
        for name in ("street", "number", "district", "city_name"):
            values[name] = values[name].strip()
            if not values[name]:
                raise _invalid(f"addresses.{index}.{name}", "Campo obrigatório.")
        cleaned.append(values)
    had = person.addresses.exists()
    person.addresses.all().delete()
    created = [Address.objects.create(person=person, **values) for values in cleaned]
    record(
        AuditAction.UPDATE,
        entity_type=Person._meta.label,
        entity_id=person.id,
        changes={"addresses": {"from": "***" if had else None, "to": "***" if created else None}},
    )
    return created


# ------------------------------------------------------------------ aluno (RF-CAD-003/005, RN-CAD-003)

STUDENT_FIELDS = ("registration_number", "unit_id", "status", "is_complete", "previous_school", "inep_student_code")


@dataclass(frozen=True, slots=True)
class StudentInput:
    unit_id: uuid.UUID
    status: str = Student.Status.PROSPECT
    previous_school: str = ""
    inep_student_code: str = ""


def _clean_student(data: StudentInput) -> None:
    if not unit_exists(data.unit_id):
        raise _invalid("unit_id", "Unidade não encontrada.", code="unit_not_found")
    if data.inep_student_code and not re.fullmatch(r"\d{12}", data.inep_student_code):
        raise _invalid("inep_student_code", "ID do Educacenso com 12 dígitos.")


def _valid_on(today: date) -> Q:
    return (Q(valid_until__isnull=True) | Q(valid_until__gte=today)) & (
        Q(valid_from__isnull=True) | Q(valid_from__lte=today)
    )


def _legal_guardian_active(student: Student, today: date) -> bool:
    return student.guardianships.filter(_valid_on(today), is_legal_guardian=True).exists()


def completeness_issues(
    student: Student, today: date | None = None, *, has_legal_guardian: bool | None = None
) -> list[str]:
    """Pendências que impedem concluir o cadastro (RN-CAD-003)."""
    today = today or timezone.localdate()
    issues = []
    if student.person.birth_date is None:
        issues.append("birth_date_missing")
    if is_minor(student.person.birth_date, today) and not (
        _legal_guardian_active(student, today) if has_legal_guardian is None else has_legal_guardian
    ):
        issues.append("legal_guardian_missing")
    return issues


def students_with_issues(students: list[Student]) -> list[Student]:
    """Preenche ``pending`` de vários alunos com uma consulta só (mesma regra de ``completeness_issues``)."""
    today = timezone.localdate()
    covered = set(
        GuardianshipLink.objects.filter(_valid_on(today), student__in=students, is_legal_guardian=True).values_list(
            "student_id", flat=True
        )
    )
    for student in students:
        student.pending = completeness_issues(student, today, has_legal_guardian=student.id in covered)  # type: ignore[attr-defined]
    return students


def refresh_student_completeness(student_id: uuid.UUID) -> Student:
    student = _get_student(student_id)
    complete = not completeness_issues(student)
    if student.is_complete != complete:
        Student.objects.filter(id=student.id).update(is_complete=complete, updated_at=timezone.now())
        student.is_complete = complete
    return student


@transaction.atomic
def create_student(person_id: uuid.UUID, data: StudentInput) -> Student:
    """Atribui o papel de aluno à pessoa e gera o RA pela máscara da unidade (RN-CAD-008)."""
    person = _get_person(person_id, lock=True)
    if Student.all_objects.filter(person=person).exists():
        raise ConflictError("A pessoa já é aluno.", code="student_exists")
    _clean_student(data)
    number = next_registration_number(data.unit_id, timezone.localdate().year)
    student = Student.objects.create(
        person=person,
        registration_number=number,
        unit_id=data.unit_id,
        status=data.status,
        previous_school=data.previous_school.strip(),
        inep_student_code=data.inep_student_code,
    )
    student = refresh_student_completeness(student.id)
    _audit(AuditAction.CREATE, student, None, _snapshot(student, STUDENT_FIELDS), unit_id=student.unit_id)
    return student


@transaction.atomic
def update_student(student_id: uuid.UUID, data: StudentInput) -> Student:
    student = _get_student(student_id)
    before = _snapshot(student, STUDENT_FIELDS)
    _clean_student(data)
    if data.status == Student.Status.ACTIVE and not student.is_complete:
        raise DomainError("Cadastro incompleto: aluno menor precisa de responsável legal.", code="student_incomplete")
    student.unit_id = data.unit_id
    student.status = data.status
    student.previous_school = data.previous_school.strip()
    student.inep_student_code = data.inep_student_code
    student.save()
    _audit(AuditAction.UPDATE, student, before, _snapshot(student, STUDENT_FIELDS), unit_id=student.unit_id)
    return student


def move_student_unit(student_id: uuid.UUID, unit_id: uuid.UUID) -> None:
    student = _get_student(student_id)
    before = _snapshot(student, STUDENT_FIELDS)
    student.unit_id = unit_id
    student.save(update_fields=["unit", "updated_at"])
    _audit(AuditAction.UPDATE, student, before, _snapshot(student, STUDENT_FIELDS), unit_id=unit_id)


# ------------------------------------------------------------------ vínculos (RF-CAD-004, RN-CAD-004/005)

LINK_FIELDS = (
    "guardian_id", "relationship", "is_legal_guardian", "is_pedagogical", "is_financial", "lives_with_student",
    "access_restricted", "restriction_reason", "restriction_document_id", "valid_from", "valid_until",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class LinkInput:
    relationship: str
    is_legal_guardian: bool = False
    is_pedagogical: bool = True
    is_financial: bool = False
    lives_with_student: bool = False
    access_restricted: bool = False
    restriction_reason: str = ""
    restriction_document_id: uuid.UUID | None = None
    valid_from: date | None = None
    valid_until: date | None = None


def _clean_link(student: Student, guardian: Person, data: LinkInput) -> None:
    if data.relationship == GuardianshipLink.Relationship.SELF:
        if guardian.id != student.person_id:
            raise _invalid("relationship", "O vínculo 'próprio aluno' exige a pessoa do aluno.")
        if is_minor(student.person.birth_date):
            raise _invalid("relationship", "Aluno menor não pode ser o próprio responsável.", code="student_is_minor")
    elif guardian.id == student.person_id:
        raise _invalid("guardian_id", "Use o parentesco 'próprio aluno' para o aluno maior.")
    if data.access_restricted:
        if len(data.restriction_reason.strip()) < MIN_REASON:
            raise _invalid("restriction_reason", "Descreva a decisão que restringe o acesso.")
        if data.restriction_document_id is None:
            raise _invalid(
                "restriction_document_id", "Anexe o documento da decisão.", code="restriction_requires_document"
            )
    if data.access_restricted:
        check_person_document(data.restriction_document_id, "restriction_document_id")
    if data.valid_from and data.valid_until and data.valid_until < data.valid_from:
        raise _invalid("valid_until", "O fim do vínculo deve ser posterior ao início.")


def _apply_link(link: GuardianshipLink, data: LinkInput) -> None:
    for name in vars_of(data):
        setattr(link, name, getattr(data, name))
    link.restriction_reason = data.restriction_reason.strip() if data.access_restricted else ""
    if not data.access_restricted:
        link.restriction_document_id = None


@transaction.atomic
def link_guardian(student_id: uuid.UUID, guardian_id: uuid.UUID, data: LinkInput) -> GuardianshipLink:
    """Vincula uma pessoa existente como responsável (sem duplicar o cadastro — HU-CAD-003)."""
    student = _get_student(student_id)
    guardian = _get_person(guardian_id)
    _clean_link(student, guardian, data)
    if GuardianshipLink.objects.filter(student=student, guardian=guardian).exists():
        raise ConflictError("Esta pessoa já é responsável pelo aluno.", code="guardianship_exists")
    link = GuardianshipLink(student=student, guardian=guardian)
    _apply_link(link, data)
    link.save()
    refresh_student_completeness(student.id)
    _audit(AuditAction.CREATE, link, None, _snapshot(link, LINK_FIELDS), unit_id=student.unit_id)
    return link


def _get_link(link_id: uuid.UUID) -> GuardianshipLink:
    link: GuardianshipLink | None = (
        GuardianshipLink.objects.select_related("student__person", "guardian").filter(id=link_id).first()
    )
    if link is None:
        raise NotFoundError("Vínculo não encontrado.", code="guardianship_not_found")
    return link


@transaction.atomic
def update_link(link_id: uuid.UUID, data: LinkInput) -> GuardianshipLink:
    link = _get_link(link_id)
    before = _snapshot(link, LINK_FIELDS)
    _clean_link(link.student, link.guardian, data)
    _apply_link(link, data)
    link.save()
    refresh_student_completeness(link.student_id)
    _audit(AuditAction.UPDATE, link, before, _snapshot(link, LINK_FIELDS), unit_id=link.student.unit_id)
    return link


@transaction.atomic
def remove_link(link_id: uuid.UUID, *, actor_id: uuid.UUID | None) -> None:
    link = _get_link(link_id)
    before = _snapshot(link, LINK_FIELDS)
    link.deleted_at = timezone.now()
    link.deleted_by = actor_id
    link.save(update_fields=["deleted_at", "deleted_by", "updated_at"])
    refresh_student_completeness(link.student_id)
    _audit(AuditAction.DELETE, link, before, None, unit_id=link.student.unit_id)


# ------------------------------------------------------------------ saúde (RF-CAD-006/007, RN-CAD-006)

HEALTH_FIELDS = (
    "blood_type", "allergies", "continuous_medications", "dietary_restrictions", "health_plan_name",
    "health_plan_number", "clinical_notes",
)  # fmt: skip
BLOOD_TYPES = {"", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"}


@dataclass(frozen=True, slots=True)
class HealthInput:
    blood_type: str = ""
    allergies: str = ""
    continuous_medications: str = ""
    dietary_restrictions: str = ""
    health_plan_name: str = ""
    health_plan_number: str = ""
    clinical_notes: str = ""


@transaction.atomic
def set_health_record(person_id: uuid.UUID, data: HealthInput) -> HealthRecord:
    person = _get_person(person_id)
    if data.blood_type.upper() not in BLOOD_TYPES:
        raise _invalid("blood_type", "Tipo sanguíneo inválido.")
    health, created = HealthRecord.objects.get_or_create(person=person)
    before = None if created else _snapshot(health, HEALTH_FIELDS)
    for name in HEALTH_FIELDS:
        setattr(health, name, str(getattr(data, name)).strip())
    health.blood_type = health.blood_type.upper()
    health.save()
    _audit(AuditAction.CREATE if created else AuditAction.UPDATE, health, before, _snapshot(health, HEALTH_FIELDS))
    return health


@dataclass(frozen=True, slots=True)
class SpecialNeedInput:
    category: str
    diagnosis_description: str = ""
    cid_code: str = ""
    has_medical_report: bool = False
    report_document_id: uuid.UUID | None = None


NEED_FIELDS = ("category", "diagnosis_description", "cid_code", "has_medical_report", "report_document_id")


@transaction.atomic
def add_special_need(person_id: uuid.UUID, data: SpecialNeedInput) -> SpecialNeed:
    person = _get_person(person_id)
    check_person_document(data.report_document_id, "report_document_id")
    need = SpecialNeed.objects.create(person=person, **vars_of(data))
    _audit(AuditAction.CREATE, need, None, _snapshot(need, NEED_FIELDS))
    return need


@transaction.atomic
def update_special_need(need_id: uuid.UUID, data: SpecialNeedInput) -> SpecialNeed:
    need: SpecialNeed | None = SpecialNeed.objects.filter(id=need_id).first()
    if need is None:
        raise NotFoundError("Registro não encontrado.")
    check_person_document(data.report_document_id, "report_document_id")
    before = _snapshot(need, NEED_FIELDS)
    for name, value in vars_of(data).items():
        setattr(need, name, value)
    need.save()
    _audit(AuditAction.UPDATE, need, before, _snapshot(need, NEED_FIELDS))
    return need


@transaction.atomic
def delete_special_need(need_id: uuid.UUID) -> None:
    need: SpecialNeed | None = SpecialNeed.objects.filter(id=need_id).first()
    if need is None:
        raise NotFoundError("Registro não encontrado.")
    _audit(AuditAction.DELETE, need, _snapshot(need, NEED_FIELDS), None)
    need.delete()


@dataclass(frozen=True, slots=True)
class AccommodationInput:
    description: str
    applies_to: str = PedagogicalAccommodation.AppliesTo.BOTH
    is_active: bool = True


ACCOMMODATION_FIELDS = ("description", "applies_to", "is_active")


@transaction.atomic
def add_accommodation(student_id: uuid.UUID, data: AccommodationInput) -> PedagogicalAccommodation:
    student = _get_student(student_id)
    if not data.description.strip():
        raise _invalid("description", "Descreva a adaptação.")
    item = PedagogicalAccommodation.objects.create(
        student=student, description=data.description.strip(), applies_to=data.applies_to, is_active=data.is_active
    )
    _audit(AuditAction.CREATE, item, None, _snapshot(item, ACCOMMODATION_FIELDS), unit_id=student.unit_id)
    return item


@transaction.atomic
def update_accommodation(item_id: uuid.UUID, data: AccommodationInput) -> PedagogicalAccommodation:
    item: PedagogicalAccommodation | None = (
        PedagogicalAccommodation.objects.select_related("student").filter(id=item_id).first()
    )
    if item is None:
        raise NotFoundError("Registro não encontrado.")
    if not data.description.strip():
        raise _invalid("description", "Descreva a adaptação.")
    before = _snapshot(item, ACCOMMODATION_FIELDS)
    item.description = data.description.strip()
    item.applies_to = data.applies_to
    item.is_active = data.is_active
    item.save()
    _audit(AuditAction.UPDATE, item, before, _snapshot(item, ACCOMMODATION_FIELDS), unit_id=item.student.unit_id)
    return item


@dataclass(frozen=True, slots=True)
class EmergencyContactInput:
    name: str
    relationship: str
    phone: str


@transaction.atomic
def set_emergency_contacts(person_id: uuid.UUID, contacts: list[EmergencyContactInput]) -> list[EmergencyContact]:
    """Substitui os contatos de emergência; a ordem da lista define a prioridade."""
    person = _get_person(person_id, lock=True)
    cleaned = []
    for index, item in enumerate(contacts):
        phone = _DIGITS.sub("", item.phone)
        if not 10 <= len(phone) <= 13:  # noqa: PLR2004
            raise _invalid(f"contacts.{index}.phone", "Telefone inválido.")
        if not item.name.strip() or not item.relationship.strip():
            raise _invalid(f"contacts.{index}.name", "Informe nome e relação.")
        cleaned.append((item.name.strip(), item.relationship.strip(), phone))
    had = person.emergency_contacts.exists()
    person.emergency_contacts.all().delete()
    created = [
        EmergencyContact.objects.create(person=person, name=n, relationship=r, phone=p, priority=i + 1)
        for i, (n, r, p) in enumerate(cleaned)
    ]
    record(
        AuditAction.UPDATE,
        entity_type=Person._meta.label,
        entity_id=person.id,
        changes={"emergency_contacts": {"from": "***" if had else None, "to": "***" if created else None}},
    )
    return created


@dataclass(frozen=True, slots=True)
class PickupInput:
    name: str
    document_number: str
    relationship: str
    valid_until: date | None = None
    photo_document_id: uuid.UUID | None = None


PICKUP_FIELDS = ("name", "document_number", "relationship", "valid_until", "photo_document_id")


@transaction.atomic
def add_pickup(student_id: uuid.UUID, data: PickupInput) -> AuthorizedPickup:
    student = _get_student(student_id)
    if not all(s.strip() for s in (data.name, data.document_number, data.relationship)):
        raise _invalid("name", "Informe nome, documento e relação.")
    if data.valid_until and data.valid_until < timezone.localdate():
        raise _invalid("valid_until", "A validade não pode estar no passado.")
    item = AuthorizedPickup.objects.create(student=student, **vars_of(data))
    _audit(AuditAction.CREATE, item, None, _snapshot(item, PICKUP_FIELDS), unit_id=student.unit_id)
    return item


@transaction.atomic
def delete_pickup(item_id: uuid.UUID) -> None:
    item: AuthorizedPickup | None = AuthorizedPickup.objects.select_related("student").filter(id=item_id).first()
    if item is None:
        raise NotFoundError("Registro não encontrado.")
    _audit(AuditAction.DELETE, item, _snapshot(item, PICKUP_FIELDS), None, unit_id=item.student.unit_id)
    item.delete()


# ------------------------------------------------------------------ professor e funcionário (RF-CAD-009/010)

TEACHER_FIELDS = ("highest_degree", "regime", "contracted_weekly_hours", "lattes_url", "is_active")


@dataclass(frozen=True, slots=True)
class QualificationInput:
    degree: str
    course_name: str
    institution_name: str
    completion_year: int | None = None


@dataclass(frozen=True, slots=True)
class TeacherInput:
    highest_degree: str
    regime: str
    contracted_weekly_hours: Decimal | None = None
    lattes_url: str = ""
    is_active: bool = True
    qualifications: list[QualificationInput] = field(default_factory=list)


def _clean_teacher(data: TeacherInput) -> None:
    if data.contracted_weekly_hours is not None and not 0 < data.contracted_weekly_hours <= 60:  # noqa: PLR2004
        raise _invalid("contracted_weekly_hours", "Carga semanal entre 0 e 60 horas.")
    current_year = timezone.localdate().year
    for index, q in enumerate(data.qualifications):
        if not q.course_name.strip() or not q.institution_name.strip():
            raise _invalid(f"qualifications.{index}.course_name", "Informe curso e instituição.")
        if q.completion_year is not None and not 1940 <= q.completion_year <= current_year:  # noqa: PLR2004
            raise _invalid(f"qualifications.{index}.completion_year", "Ano de conclusão inválido.")


def _save_qualifications(teacher: Teacher, items: list[QualificationInput]) -> None:
    teacher.qualifications.all().delete()
    for q in items:
        TeacherQualification.objects.create(
            teacher=teacher,
            degree=q.degree,
            course_name=q.course_name.strip(),
            institution_name=q.institution_name.strip(),
            completion_year=q.completion_year,
        )


@transaction.atomic
def create_teacher(person_id: uuid.UUID, data: TeacherInput) -> Teacher:
    """Papel de professor na mesma pessoa (RN-CAD-008: professor que também é responsável)."""
    person = _get_person(person_id, lock=True)
    if Teacher.all_objects.filter(person=person).exists():
        raise ConflictError("A pessoa já é professor.", code="teacher_exists")
    _clean_teacher(data)
    teacher: Teacher = Teacher.objects.create(person=person, **{name: getattr(data, name) for name in TEACHER_FIELDS})
    _save_qualifications(teacher, data.qualifications)
    _audit(AuditAction.CREATE, teacher, None, _snapshot(teacher, TEACHER_FIELDS))
    return teacher


@transaction.atomic
def update_teacher(teacher_id: uuid.UUID, data: TeacherInput) -> Teacher:
    teacher: Teacher | None = Teacher.objects.filter(id=teacher_id).first()
    if teacher is None:
        raise NotFoundError("Professor não encontrado.", code="teacher_not_found")
    _clean_teacher(data)
    before = _snapshot(teacher, TEACHER_FIELDS)
    for name in TEACHER_FIELDS:
        setattr(teacher, name, getattr(data, name))
    teacher.save()
    _save_qualifications(teacher, data.qualifications)
    _audit(AuditAction.UPDATE, teacher, before, _snapshot(teacher, TEACHER_FIELDS))
    return teacher


STAFF_FIELDS = ("unit_id", "job_title", "department", "hired_on", "is_active")


@dataclass(frozen=True, slots=True)
class StaffInput:
    unit_id: uuid.UUID
    job_title: str
    department: str = ""
    hired_on: date | None = None
    is_active: bool = True


def _clean_staff(data: StaffInput) -> None:
    if not unit_exists(data.unit_id):
        raise _invalid("unit_id", "Unidade não encontrada.", code="unit_not_found")
    if not data.job_title.strip():
        raise _invalid("job_title", "Informe o cargo.")
    if data.hired_on and data.hired_on > timezone.localdate():
        raise _invalid("hired_on", "A admissão não pode ser futura.")


@transaction.atomic
def create_staff(person_id: uuid.UUID, data: StaffInput) -> Staff:
    person = _get_person(person_id, lock=True)
    if Staff.all_objects.filter(person=person).exists():
        raise ConflictError("A pessoa já é funcionário.", code="staff_exists")
    _clean_staff(data)
    staff: Staff = Staff.objects.create(person=person, **vars_of(data))
    _audit(AuditAction.CREATE, staff, None, _snapshot(staff, STAFF_FIELDS), unit_id=staff.unit_id)
    return staff


@transaction.atomic
def update_staff(staff_id: uuid.UUID, data: StaffInput) -> Staff:
    staff: Staff | None = Staff.objects.filter(id=staff_id).first()
    if staff is None:
        raise NotFoundError("Funcionário não encontrado.", code="staff_not_found")
    _clean_staff(data)
    before = _snapshot(staff, STAFF_FIELDS)
    for name, value in vars_of(data).items():
        setattr(staff, name, value)
    staff.save()
    _audit(AuditAction.UPDATE, staff, before, _snapshot(staff, STAFF_FIELDS), unit_id=staff.unit_id)
    return staff


# ------------------------------------------------------------------ anonimização (RF-CAD-016, RN-CAD-007)

ACTIVE_STUDENT = (Student.Status.PROSPECT, Student.Status.ACTIVE)
ANONYMIZED_DOCUMENT_KINDS = ("medical_report", "proof_of_address", "vaccination_card", "other")


#: Nome de quem não tem nenhum registro de guarda obrigatória.
ANONYMOUS_NAME = "Titular anonimizado"


def anonymization_blockers(person: Person) -> list[str]:
    """Vínculos ativos do cadastro que impedem a anonimização (RN-CAD-007)."""
    blockers = []
    student = Student.objects.filter(person=person).first()
    if student and student.status in ACTIVE_STUDENT:
        blockers.append("active_student")
    if Teacher.objects.filter(person=person, is_active=True).exists():
        blockers.append("active_teacher")
    if Staff.objects.filter(person=person, is_active=True).exists():
        blockers.append("active_staff")
    if GuardianshipLink.objects.filter(guardian=person, student__status__in=ACTIVE_STUDENT).exists():
        blockers.append("guardian_of_active_student")
    return blockers


@transaction.atomic
def anonymize_person(person_id: uuid.UUID, *, reason: str, keep_identity: bool = True) -> Person:
    """Elimina contatos, endereços, foto, saúde e dados não necessários à guarda (RN-LGPD-004).

    Com ``keep_identity``, permanecem nome civil, data de nascimento e CPF, necessários aos registros de
    guarda obrigatória; ficam bloqueados para outras finalidades (fora das listas e da busca). Sem ela,
    também são eliminados. Prazos de guarda: AV-09. A eliminação completa, com os demais módulos, é a de
    ``apps.core.personal_data.erase``.
    """
    if len(reason.strip()) < MIN_REASON:
        raise _invalid("reason", "Informe o motivo (pedido do titular, protocolo).")
    person = _get_person(person_id, lock=True)
    blockers = anonymization_blockers(person)
    if blockers:
        raise DomainError(
            "A pessoa tem vínculo ativo; encerre-o antes de anonimizar.",
            code="person_has_active_links",
            errors={"blockers": blockers},
        )
    person.contacts.all().delete()
    person.addresses.all().delete()
    person.emergency_contacts.all().delete()
    person.change_requests.all().delete()
    HealthRecord.objects.filter(person=person).delete()
    student = Student.objects.filter(person=person).first()
    if student:
        student.accommodations.all().delete()
        for photo_id in student.authorized_pickups.values_list("photo_document_id", flat=True):
            if photo_id:
                purge_document(photo_id)
        student.authorized_pickups.all().delete()
        student.previous_school = ""
        student.save(update_fields=["previous_school", "updated_at"])
    for name in ("social_name", "rg_number", "rg_issuer", "rg_state", "mother_name", "father_name", "email",
                 "birth_city_ibge", "birth_state"):  # fmt: skip
        setattr(person, name, "")
    person.sex = Person.Sex.NOT_INFORMED
    person.race_color = Person.RaceColor.NOT_DECLARED
    if person.photo_document_id:
        purge_document(person.photo_document_id)
    for report_id in person.special_needs.values_list("report_document_id", flat=True):
        if report_id:
            purge_document(report_id)
    person.special_needs.all().delete()
    # Laudos e comprovantes saem; documentos de identificação e histórico ficam para a guarda (AV-09).
    documents = person.documents.all()
    for item in documents.filter(kind__in=ANONYMIZED_DOCUMENT_KINDS) if keep_identity else documents:
        purge_document(item.document_id)
        item.delete()
    if not keep_identity:
        person.full_name, person.birth_date, person.cpf = ANONYMOUS_NAME, None, None
    person.photo_document_id = None
    person.user = None
    person.anonymized_at = timezone.now()
    person.save()
    # Sem o antes e o depois: gravá-los na trilha manteria o que o titular pediu para eliminar.
    record(
        AuditAction.UPDATE,
        entity_type=Person._meta.label,
        entity_id=person.id,
        changes={"anonymized_at": {"from": None, "to": person.anonymized_at.isoformat()}},
        reason=reason.strip(),
    )
    return person


# ------------------------------------------------------------------ maioridade (RN-CAD-003, HU-CAD-002)


@dataclass(frozen=True, kw_only=True)
class StudentReachedMajority(DomainEvent):
    event_type = "StudentReachedMajority"
    aggregate_type = "people.Student"
    unit_id: uuid.UUID


def publish_majority_reached(today: date | None = None) -> int:
    """Publica ``StudentReachedMajority`` para alunos que completam 18 anos na data (rotina diária).

    O consumidor (tarefa de revisão de vínculos para a Secretaria) entra com o módulo de comunicação.
    Nascidos em 29/02 completam a idade em 01/03 nos anos não bissextos.
    """
    today = today or timezone.localdate()
    try:
        birthday = today.replace(year=today.year - AGE_OF_MAJORITY)
        births = [birthday]
    except ValueError:  # 29/02 em ano não bissexto não ocorre como "hoje"
        births = []
    if today.month == 3 and today.day == 1:  # noqa: PLR2004
        with contextlib.suppress(ValueError):
            births.append(date(today.year - AGE_OF_MAJORITY, 2, 29))
    students = Student.objects.filter(
        person__birth_date__in=births, status__in=ACTIVE_STUDENT, person__anonymized_at__isnull=True
    )
    count = 0
    with transaction.atomic():
        for student in students:
            publish(StudentReachedMajority(aggregate_id=student.id, unit_id=student.unit_id))
            count += 1
    return count


# ------------------------------------------------------------------ documentos e foto (RF-CAD-011, HU-CAD-006)

PERSON_OWNER = "people.Person"
SENSITIVE_KINDS = frozenset({PersonDocument.Kind.MEDICAL_REPORT})
RESTRICTED_KINDS = frozenset({PersonDocument.Kind.COURT_ORDER, PersonDocument.Kind.RG, PersonDocument.Kind.CPF})
DOC_FIELDS = ("kind", "number", "issued_on", "expires_on", "status", "rejection_reason")


@dataclass(frozen=True, slots=True)
class PersonDocumentInput:
    kind: str
    number: str = ""
    issued_on: date | None = None
    expires_on: date | None = None


def _doc_class(kind: str) -> str:
    if kind in SENSITIVE_KINDS:
        return DataClass.SENSITIVE
    if kind in RESTRICTED_KINDS:
        return DataClass.RESTRICTED
    return DataClass.PERSONAL


def _clean_doc(data: PersonDocumentInput) -> None:
    today = timezone.localdate()
    if data.issued_on and data.issued_on > today:
        raise _invalid("issued_on", "A emissão não pode ser futura.")
    if data.issued_on and data.expires_on and data.expires_on < data.issued_on:
        raise _invalid("expires_on", "A validade deve ser posterior à emissão.")


@transaction.atomic
def add_person_document(person_id: uuid.UUID, data: PersonDocumentInput, upload: UploadedFile) -> PersonDocument:
    person = _get_person(person_id)
    _clean_doc(data)
    label = PersonDocument.Kind(data.kind).label
    document = create_document(
        owner_type=PERSON_OWNER, owner_id=person.id, category="person_document", title=label,
        upload=upload, data_class=_doc_class(data.kind),
    )  # fmt: skip
    item = PersonDocument.objects.create(
        person=person, kind=data.kind, number=data.number.strip(), document_id=document.id,
        issued_on=data.issued_on, expires_on=data.expires_on,
    )  # fmt: skip
    _audit(AuditAction.CREATE, item, None, _snapshot(item, DOC_FIELDS))
    return item


@transaction.atomic
def adopt_document(person_id: uuid.UUID, kind: str, document_id: uuid.UUID) -> PersonDocument:
    """Traz para o cadastro um arquivo já recebido por outro módulo; entra pendente de conferência."""
    person = _get_person(person_id)
    transfer_document(
        document_id, owner_type=PERSON_OWNER, owner_id=person.id, category="person_document",
        title=PersonDocument.Kind(kind).label, data_class=_doc_class(kind),
    )  # fmt: skip
    item: PersonDocument = PersonDocument.objects.create(person=person, kind=kind, document_id=document_id)
    _audit(AuditAction.CREATE, item, None, _snapshot(item, DOC_FIELDS))
    return item


def get_person_document(item_id: uuid.UUID) -> PersonDocument:
    item: PersonDocument | None = (
        PersonDocument.objects.select_related("person").filter(id=item_id, person__anonymized_at__isnull=True).first()
    )
    if item is None:
        raise NotFoundError("Documento não encontrado.", code="document_not_found")
    return item


@transaction.atomic
def new_document_version(item_id: uuid.UUID, upload: UploadedFile) -> PersonDocument:
    """Nova versão do arquivo: volta para conferência; as anteriores ficam no histórico."""
    item = get_person_document(item_id)
    before = _snapshot(item, DOC_FIELDS)
    add_version(item.document_id, upload)
    item.status = PersonDocument.Status.PENDING
    item.verified_by = None
    item.verified_at = None
    item.rejection_reason = ""
    item.save()
    _audit(AuditAction.UPDATE, item, before, _snapshot(item, DOC_FIELDS))
    return item


@transaction.atomic
def review_document(item_id: uuid.UUID, *, approve: bool, reason: str, actor_id: uuid.UUID) -> PersonDocument:
    item = get_person_document(item_id)
    if not approve and len(reason.strip()) < MIN_REASON:
        raise _invalid("reason", "Informe o motivo da rejeição.")
    before = _snapshot(item, DOC_FIELDS)
    item.status = PersonDocument.Status.VERIFIED if approve else PersonDocument.Status.REJECTED
    item.rejection_reason = "" if approve else reason.strip()[:300]
    item.verified_by = actor_id
    item.verified_at = timezone.now()
    item.save()
    _audit(AuditAction.UPDATE, item, before, _snapshot(item, DOC_FIELDS))
    return item


@transaction.atomic
def remove_person_document(item_id: uuid.UUID, *, actor_id: uuid.UUID) -> None:
    item = get_person_document(item_id)
    in_use = GuardianshipLink.objects.filter(restriction_document_id=item.document_id).exists() or (
        SpecialNeed.objects.filter(report_document_id=item.document_id).exists()
    )
    if in_use:
        raise ConflictError("O documento comprova uma restrição ou um laudo.", code="document_in_use")
    _audit(AuditAction.DELETE, item, _snapshot(item, DOC_FIELDS), None)
    delete_document(item.document_id, actor_id=actor_id)
    item.delete()


def person_document_download(item_id: uuid.UUID, *, version_id: uuid.UUID | None, reason: str) -> Download:
    item = get_person_document(item_id)
    return download_url(item.document_id, version_id=version_id, reason=reason)


@transaction.atomic
def set_photo(person_id: uuid.UUID, upload: UploadedFile) -> Person:
    """Foto da pessoa (somente imagem); cada troca vira nova versão do mesmo documento."""
    person = _get_person(person_id, lock=True)
    if person.photo_document_id and document_owned_by(person.photo_document_id, PERSON_OWNER, person.id):
        add_version(person.photo_document_id, upload, images_only=True)
    else:
        document = create_document(
            owner_type=PERSON_OWNER, owner_id=person.id, category="photo", title="Foto",
            upload=upload, images_only=True,
        )  # fmt: skip
        person.photo_document_id = document.id
        person.save(update_fields=["photo_document_id", "updated_at"])
    record(AuditAction.UPDATE, entity_type=Person._meta.label, entity_id=person.id,
           changes={"photo_document_id": {"from": None, "to": str(person.photo_document_id)}})  # fmt: skip
    return person


def photo_download(person_id: uuid.UUID) -> Download:
    person = _get_person(person_id)
    if not person.photo_document_id:
        raise NotFoundError("A pessoa não tem foto.", code="photo_not_found")
    return download_url(person.photo_document_id)


def check_person_document(document_id: uuid.UUID | None, field_name: str) -> None:
    """Documento referenciado (restrição, laudo) precisa existir no cadastro de documentos de pessoas."""
    if document_id is not None and not PersonDocument.objects.filter(document_id=document_id).exists():
        raise _invalid(field_name, "Anexe o documento antes, na aba Documentos.", code="document_not_found")
