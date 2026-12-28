"""Contrato público do módulo people para os demais módulos."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any

from django.db.models import Case, IntegerField, Max, Q, QuerySet, TextField, Value, When
from django.db.models.functions import Cast

from apps.documents.interfaces import UploadedFile
from apps.people import services
from apps.people.models import GuardianshipLink, PedagogicalAccommodation, Person, PersonDocument, Student, Teacher
from apps.people.personal_data import data_subject
from apps.people.selectors import mask_document
from apps.people.services import StudentReachedMajority, is_minor


def person_exists(person_id: uuid.UUID) -> bool:
    """A pessoa existe e não foi anonimizada?"""
    return Person.objects.filter(id=person_id, anonymized_at__isnull=True).exists()


def student_is_complete(student_id: uuid.UUID) -> bool:
    """Cadastro do aluno concluído (RN-CAD-003): condição para a matrícula."""
    return Student.objects.filter(id=student_id, is_complete=True).exists()


def teacher_is_active(teacher_id: uuid.UUID) -> bool:
    """O professor existe, está ativo e a pessoa não foi anonimizada?"""
    return Teacher.objects.filter(id=teacher_id, is_active=True, person__anonymized_at__isnull=True).exists()


def teacher_names(teacher_ids: Any) -> dict[uuid.UUID, str]:
    """Nome de exibição dos professores (nome social, se houver)."""
    rows = Teacher.all_objects.filter(id__in=list(teacher_ids)).select_related("person")
    return {t.id: t.person.social_name or t.person.full_name for t in rows}


def active_teachers() -> list[tuple[uuid.UUID, str]]:
    """Professores ativos (id, nome de exibição) em ordem alfabética, para seleção na alocação."""
    rows = Teacher.objects.filter(is_active=True).select_related("person")
    return sorted(((t.id, t.person.social_name or t.person.full_name) for t in rows), key=lambda r: r[1].casefold())


def teacher_for_user(user_id: uuid.UUID) -> uuid.UUID | None:
    """Professor ativo vinculado ao usuário (Person.user), base do escopo do professor."""
    return Teacher.objects.filter(person__user_id=user_id, is_active=True).values_list("id", flat=True).first()


def teacher_user_ids(teacher_ids: Any) -> set[uuid.UUID]:
    """Usuários vinculados aos professores ativos informados (Person.user)."""
    rows = Teacher.objects.filter(id__in=list(teacher_ids), is_active=True, person__user_id__isnull=False)
    return set(rows.values_list("person__user_id", flat=True))


@dataclass(frozen=True, slots=True)
class PortalStudent:
    """Aluno acessível no portal: o próprio usuário ou aluno com vínculo de responsável vigente."""

    student_id: uuid.UUID
    name: str
    registration_number: str
    unit_id: uuid.UUID
    status: str
    relationship: str
    is_financial: bool


def portal_students(user_id: uuid.UUID, on: date) -> list[PortalStudent]:
    """Alunos do usuário no portal (HU-POR-001): o próprio e os vinculados, sem acesso restrito (RN-CAD-005)."""
    rows: dict[uuid.UUID, PortalStudent] = {}
    own = Student.objects.filter(person__user_id=user_id, person__anonymized_at__isnull=True).select_related("person")
    for st in own:
        rows[st.id] = PortalStudent(
            st.id, _display(st.person), st.registration_number, st.unit_id, st.status, "self", False
        )
    links = (
        GuardianshipLink.objects.filter(
            guardian__user_id=user_id,
            access_restricted=False,
            student__person__anonymized_at__isnull=True,
        )
        .filter(
            Q(valid_from__isnull=True) | Q(valid_from__lte=on), Q(valid_until__isnull=True) | Q(valid_until__gte=on)
        )
        .select_related("student__person")
    )
    for link in links:
        st = link.student
        rows.setdefault(
            st.id,
            PortalStudent(
                st.id, _display(st.person), st.registration_number, st.unit_id, st.status, link.relationship,
                link.is_financial,
            ),
        )  # fmt: skip
    return sorted(rows.values(), key=lambda r: r.name.casefold())


def _display(person: Person) -> str:
    return person.social_name or person.full_name


# ------------------------------------------------------------------ Importação (HU-IMP-001)
# A importação grava pelos mesmos services do cadastro manual (regras, RA e auditoria).

RELATIONSHIPS = tuple(c for c in GuardianshipLink.Relationship.values if c != GuardianshipLink.Relationship.SELF)
SEXES = tuple(Person.Sex.values)


@dataclass(frozen=True)
class PersonData:
    full_name: str
    birth_date: date | None = None
    cpf: str | None = None
    social_name: str = ""
    sex: str = Person.Sex.NOT_INFORMED
    mother_name: str = ""
    father_name: str = ""
    email: str = ""
    phone: str = ""


def persons_by_cpf(cpfs: Any) -> dict[str, uuid.UUID]:
    """Pessoas existentes por CPF (normalizado)."""
    return dict(Person.objects.filter(cpf__in=[c for c in cpfs if c]).values_list("cpf", "id"))


def student_person_ids(person_ids: Any) -> set[uuid.UUID]:
    """Quais dessas pessoas já são alunos."""
    return set(Student.all_objects.filter(person_id__in=list(person_ids)).values_list("person_id", flat=True))


def students_by_registration(numbers: Any) -> dict[str, uuid.UUID]:
    """Alunos por RA."""
    rows = Student.objects.filter(registration_number__in=[n for n in numbers if n])
    return dict(rows.values_list("registration_number", "id"))


def students_by_person(person_ids: Any) -> dict[uuid.UUID, uuid.UUID]:
    """Aluno de cada pessoa."""
    return dict(Student.objects.filter(person_id__in=list(person_ids)).values_list("person_id", "id"))


def has_possible_duplicate(full_name: str, birth_date: date | None, mother_name: str = "") -> bool:
    """RN-CAD-001: já há cadastro com o mesmo nome, nascimento e mãe?"""
    return bool(services.possible_duplicates(full_name, birth_date, mother_name))


def import_person(data: PersonData) -> uuid.UUID:
    """Cria a pessoa (duplicidade já avisada na prévia) e seus contatos. Erros: ``DomainError``."""
    person = services.create_person(
        services.PersonInput(
            full_name=data.full_name, birth_date=data.birth_date, cpf=data.cpf, social_name=data.social_name,
            sex=data.sex, mother_name=data.mother_name, father_name=data.father_name, email=data.email,
        ),
        confirm_duplicate=True,
    )  # fmt: skip
    contacts = []
    if data.email:
        contacts.append(services.ContactInput(kind="email", value=data.email, is_primary=True))
    if data.phone:
        contacts.append(services.ContactInput(kind="mobile", value=data.phone, is_primary=True))
    if contacts:
        services.set_contacts(person.id, contacts)
    return person.id


def import_student(person_id: uuid.UUID, unit_id: uuid.UUID) -> uuid.UUID:
    """Torna a pessoa aluno da unidade (situação "candidato"; a matrícula vem depois)."""
    return services.create_student(person_id, services.StudentInput(unit_id=unit_id)).id


def import_guardianship(
    student_id: uuid.UUID, guardian_id: uuid.UUID, *, relationship: str, legal: bool, financial: bool
) -> None:
    """Vincula o responsável ao aluno (RN-CAD-004)."""
    services.link_guardian(
        student_id,
        guardian_id,
        services.LinkInput(relationship=relationship, is_legal_guardian=legal, is_financial=financial),
    )


# ------------------------------------------------------------------ Matrícula (HU-MAT-002)


@dataclass(frozen=True, slots=True)
class StudentInfo:
    id: uuid.UUID
    person_id: uuid.UUID
    name: str
    registration_number: str
    unit_id: uuid.UUID
    status: str
    is_complete: bool
    is_minor: bool
    birth_date: date | None


def _student_info(student: Student) -> StudentInfo:
    return StudentInfo(
        id=student.id,
        person_id=student.person_id,
        name=_display(student.person),
        registration_number=student.registration_number,
        unit_id=student.unit_id,
        status=student.status,
        is_complete=student.is_complete,
        is_minor=is_minor(student.person.birth_date),
        birth_date=student.person.birth_date,
    )


def student_info(student_id: uuid.UUID) -> StudentInfo | None:
    student = Student.objects.select_related("person").filter(id=student_id).first()
    return _student_info(student) if student else None


def student_infos(student_ids: Any) -> dict[uuid.UUID, StudentInfo]:
    qs = Student.objects.select_related("person").filter(id__in=list(student_ids))
    return {s.id: _student_info(s) for s in qs}


def student_person_names(students: QuerySet[Any]) -> dict[str, tuple[str, str]]:
    """Pessoa e nome de exibição por aluno, para listas longas.

    ``students`` é uma subconsulta de ids. Os ids saem como texto: em milhares de linhas, criar
    e comparar ``UUID`` custa mais que a própria consulta.
    """
    rows = Student.objects.filter(id__in=students).annotate(
        key=Cast("id", TextField()), person_key=Cast("person_id", TextField())
    )
    columns = ("key", "person_key", "person__social_name", "person__full_name")
    return {key: (person, social or full) for key, person, social, full in rows.values_list(*columns)}


def search_students(query: str, unit_ids: list[uuid.UUID] | None, limit: int = 20) -> list[StudentInfo]:
    """Alunos por nome, nome social ou RA (opcionalmente restritos às unidades)."""
    qs = Student.objects.select_related("person")
    if unit_ids is not None:
        qs = qs.filter(unit_id__in=unit_ids)
    term = query.strip()
    if term:
        qs = qs.filter(
            Q(person__full_name__icontains=term)
            | Q(person__social_name__icontains=term)
            | Q(registration_number__icontains=term)
        )
    return [_student_info(s) for s in qs.order_by("person__full_name")[:limit]]


def matching_students(term: str) -> QuerySet[Student, uuid.UUID]:
    """Ids dos alunos por nome, nome social ou RA, para filtrar listas de outros módulos (subconsulta)."""
    return Student.objects.filter(
        Q(person__full_name__icontains=term)
        | Q(person__social_name__icontains=term)
        | Q(registration_number__icontains=term)
    ).values_list("id", flat=True)


def find_payers(term: str) -> tuple[list[uuid.UUID], list[uuid.UUID]]:
    """Alunos (nome, nome social ou RA) e pessoas (nome) que casam com o termo, para filtrar cobranças."""
    persons = Person.objects.filter(Q(full_name__icontains=term) | Q(social_name__icontains=term))
    return list(matching_students(term)), list(persons.values_list("id", flat=True))


@dataclass(frozen=True, slots=True)
class FinancialGuardianOption:
    person_id: uuid.UUID
    name: str
    relationship: str
    is_default: bool


def financial_guardian_options(student_id: uuid.UUID, on: date) -> list[FinancialGuardianOption]:
    """Quem pode ser responsável financeiro na matrícula (RN-CAD-004).

    Responsáveis com vínculo vigente na data; o aluno maior também pode ser o próprio
    responsável. O padrão é o vínculo marcado como financeiro (ou o próprio aluno maior).
    """
    student = Student.objects.select_related("person").filter(id=student_id).first()
    if student is None:
        return []
    links = (
        GuardianshipLink.objects.select_related("guardian")
        .filter(student_id=student_id)
        .filter(Q(valid_from__isnull=True) | Q(valid_from__lte=on))
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=on))
        .exclude(relationship=GuardianshipLink.Relationship.SELF)
        .order_by("-is_financial", "guardian__full_name")
    )
    options = [
        FinancialGuardianOption(
            person_id=link.guardian_id,
            name=_display(link.guardian),
            relationship=link.get_relationship_display(),
            is_default=link.is_financial,
        )
        for link in links
    ]
    if not is_minor(student.person.birth_date, on):
        options.append(
            FinancialGuardianOption(
                person_id=student.person_id,
                name=_display(student.person),
                relationship=GuardianshipLink.Relationship.SELF.label,
                is_default=not any(o.is_default for o in options),
            )
        )
    return options


def classroom_accommodations(student_ids: Any) -> dict[uuid.UUID, list[str]]:
    """Adaptações vigentes em sala, redigidas sem diagnóstico (perfis.md, nota 3)."""
    found: dict[uuid.UUID, list[str]] = {}
    rows = PedagogicalAccommodation.objects.filter(student_id__in=list(student_ids), is_active=True).exclude(
        applies_to=PedagogicalAccommodation.AppliesTo.ASSESSMENT
    )
    for student_id, text in rows.order_by("created_at").values_list("student_id", "description"):
        found.setdefault(student_id, []).append(text)
    return found


def portal_user_ids(student_id: uuid.UUID, on: date) -> set[uuid.UUID]:
    """Usuários que acompanham o aluno no portal: ele próprio e os responsáveis sem restrição (RN-CAD-005)."""
    own = Student.objects.filter(id=student_id).values_list("person__user_id", flat=True)
    links = GuardianshipLink.objects.filter(student_id=student_id, access_restricted=False).filter(
        Q(valid_from__isnull=True) | Q(valid_from__lte=on), Q(valid_until__isnull=True) | Q(valid_until__gte=on)
    )
    users = [*own, *links.values_list("guardian__user_id", flat=True)]
    return {u for u in users if u is not None}


def person_user_id(person_id: uuid.UUID) -> uuid.UUID | None:
    """Usuário do portal vinculado à pessoa."""
    return Person.objects.filter(id=person_id, anonymized_at__isnull=True).values_list("user_id", flat=True).first()


def person_names(person_ids: Any) -> dict[uuid.UUID, str]:
    return {p.id: _display(p) for p in Person.objects.filter(id__in=list(person_ids))}


# ------------------------------------------------------------------ Matrícula online (HU-MAT-001, HU-MAT-004)


def person_for_user(user_id: uuid.UUID) -> uuid.UUID | None:
    """Pessoa vinculada ao usuário do portal."""
    return Person.objects.filter(user_id=user_id, anonymized_at__isnull=True).values_list("id", flat=True).first()


@dataclass(frozen=True, slots=True)
class PersonMatch:
    """Cadastro existente que pode ser a pessoa declarada na pré-matrícula."""

    person_id: uuid.UUID
    name: str
    by_cpf: bool
    student_id: uuid.UUID | None
    registration_number: str
    unit_id: uuid.UUID | None


def person_matches(full_name: str, birth_date: date | None, cpf: str) -> list[PersonMatch]:
    """Mesmo CPF primeiro; depois, mesmo nome e nascimento (RN-CAD-001)."""
    found: dict[uuid.UUID, tuple[Person, bool]] = {}
    if cpf:
        for person in Person.objects.filter(cpf=cpf):
            found[person.id] = (person, True)
    for person in services.possible_duplicates(full_name, birth_date):
        found.setdefault(person.id, (person, False))
    students = {s.person_id: s for s in Student.objects.filter(person_id__in=list(found))}
    rows = []
    for person, by_cpf in found.values():
        student = students.get(person.id)
        rows.append(
            PersonMatch(
                person_id=person.id, name=_display(person), by_cpf=by_cpf,
                student_id=student.id if student else None,
                registration_number=student.registration_number if student else "",
                unit_id=student.unit_id if student else None,
            )
        )  # fmt: skip
    return rows


def has_guardianship(student_id: uuid.UUID, guardian_id: uuid.UUID) -> bool:
    return GuardianshipLink.objects.filter(student_id=student_id, guardian_id=guardian_id).exists()


def adopt_document(person_id: uuid.UUID, kind: str, document_id: uuid.UUID) -> None:
    """Passa ao cadastro da pessoa um arquivo recebido na pré-matrícula."""
    services.adopt_document(person_id, kind, document_id)


def submit_document(person_id: uuid.UUID, kind: str, upload: UploadedFile) -> None:
    """Documento enviado pelo responsável no portal; fica pendente de conferência."""
    services.add_person_document(person_id, services.PersonDocumentInput(kind=kind), upload)


class DocumentSituation(StrEnum):
    """Situação de um tipo de documento no cadastro da pessoa."""

    MISSING = "missing"
    PENDING = "pending"
    REJECTED = "rejected"
    EXPIRED = "expired"
    VERIFIED = "verified"


# Laudo e decisão judicial ficam fora: exigi-los revelaria um dado sensível na tela da matrícula.
ENROLLMENT_DOCUMENT_KINDS = tuple(
    (k.value, str(k.label))
    for k in PersonDocument.Kind
    if k not in (PersonDocument.Kind.MEDICAL_REPORT, PersonDocument.Kind.COURT_ORDER, PersonDocument.Kind.OTHER)
)

_SITUATION_RANK = {s: rank for rank, s in enumerate(DocumentSituation)}
_SITUATION_RANK[DocumentSituation.PENDING] = len(DocumentSituation) - 1
_SITUATION_RANK[DocumentSituation.VERIFIED] = len(DocumentSituation)


def document_situations(
    person_ids: Any, on: date
) -> dict[tuple[uuid.UUID, str], tuple[DocumentSituation, uuid.UUID | None]]:
    """Melhor situação de cada (pessoa, tipo de documento) e o documento correspondente."""
    best: dict[tuple[uuid.UUID, str], tuple[DocumentSituation, uuid.UUID | None]] = {}
    items = PersonDocument.objects.filter(person_id__in=list(person_ids))
    columns = ("id", "person_id", "kind", "status", "expires_on")
    for item_id, person_id, kind, status, expires_on in items.order_by("-created_at").values_list(*columns):
        if expires_on is not None and expires_on < on:
            situation = DocumentSituation.EXPIRED
        else:
            situation = DocumentSituation(status)
        key = (person_id, kind)
        current = best.get(key)
        if current is None or _SITUATION_RANK[situation] > _SITUATION_RANK[current[0]]:
            best[key] = (situation, item_id)
    return best


def best_situations(
    students: QuerySet[Any], persons: QuerySet[Any], kinds: Iterable[str], on: date
) -> dict[str, dict[str, DocumentSituation]]:
    """O mesmo que ``document_situations``, somado no banco: por tipo e pessoa (id em texto).

    ``students`` e ``persons`` são subconsultas de ids. Quem não tem o documento não aparece.
    """
    rank = Case(
        When(expires_on__lt=on, then=Value(_SITUATION_RANK[DocumentSituation.EXPIRED])),
        *(When(status=s.value, then=Value(_SITUATION_RANK[DocumentSituation(s.value)])) for s in PersonDocument.Status),
        output_field=IntegerField(),
    )
    holders = Q(person_id__in=Student.objects.filter(id__in=students).values("person_id")) | Q(person_id__in=persons)
    rows = (
        PersonDocument.objects.filter(holders, kind__in=list(kinds))
        .annotate(person_key=Cast("person_id", TextField()))
        .values("kind", "person_key")
        .annotate(best=Max(rank))
        .values_list("kind", "person_key", "best")
    )
    by_rank = {rank: situation for situation, rank in _SITUATION_RANK.items()}
    found: dict[str, dict[str, DocumentSituation]] = {}
    for kind, person, best in rows:
        found.setdefault(kind, {})[person] = by_rank[best]
    return found


@dataclass(frozen=True, slots=True)
class ContractParty:
    """Dados civis da pessoa para o contrato (nome civil, não o social)."""

    full_name: str
    cpf: str
    birth_date: date | None
    email: str
    phone: str
    address: str


def contract_party(person_id: uuid.UUID) -> ContractParty | None:
    person = Person.objects.filter(id=person_id, anonymized_at__isnull=True).first()
    if person is None:
        return None
    contacts = list(person.contacts.order_by("-is_primary", "created_at"))
    email = next((c.value for c in contacts if c.kind == "email"), person.email or "")
    phone = next((c.value for c in contacts if c.kind in ("mobile", "whatsapp", "phone")), "")
    home = person.addresses.order_by("-is_primary", "created_at").first()
    address = ""
    if home is not None:
        parts = (f"{home.street}, {home.number}", home.complement, home.district, f"{home.city_name}/{home.state}")
        address = ", ".join(p for p in parts if p) + f", CEP {home.postal_code}"
    return ContractParty(person.full_name, person.cpf or "", person.birth_date, email, phone, address)


def set_student_status(student_id: uuid.UUID, status: str) -> None:
    """Situação do aluno conforme a matrícula."""
    Student.objects.filter(id=student_id).update(status=status)


STUDENT_ACTIVE = Student.Status.ACTIVE
STUDENT_INACTIVE = Student.Status.INACTIVE
STUDENT_PROSPECT = Student.Status.PROSPECT
STUDENT_TRANSFERRED = Student.Status.TRANSFERRED


def move_student_unit(student_id: uuid.UUID, unit_id: uuid.UUID) -> None:
    """Muda a unidade principal do aluno (transferência entre unidades). Auditado."""
    services.move_student_unit(student_id, unit_id)


@dataclass(frozen=True, slots=True)
class Titular:
    """Por quem o usuário do portal exerce direitos: ele próprio ou aluno menor sob guarda legal."""

    person_id: uuid.UUID
    name: str
    is_self: bool


def titulars_for_user(user_id: uuid.UUID, on: date) -> list[Titular]:
    """RN-LGPD-002. O aluno menor não pede sozinho; o responsável precisa ser legal, vigente e sem restrição.

    Quem pode pedir pelo menor e a partir de que idade ele pede sozinho: A VALIDAR (AV-01).
    """
    person = Person.objects.filter(user_id=user_id, anonymized_at__isnull=True).first()
    if person is None:
        return []
    found = []
    is_student = Student.objects.filter(person=person).exists()
    if not (is_student and is_minor(person.birth_date, on)):
        found.append(Titular(person.id, _display(person), True))
    links = (
        GuardianshipLink.objects.filter(
            guardian=person, is_legal_guardian=True, access_restricted=False,
            student__person__anonymized_at__isnull=True,
        )
        .filter(Q(valid_from__isnull=True) | Q(valid_from__lte=on))
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=on))
        .select_related("student__person")
    )  # fmt: skip
    children = [x.student.person for x in links if is_minor(x.student.person.birth_date, on)]
    found += [Titular(p.id, _display(p), False) for p in sorted(children, key=_display) if p.id != person.id]
    return found


def legal_portal_user_ids(student_id: uuid.UUID, on: date) -> set[uuid.UUID]:
    """Usuários que respondem pelo aluno: o responsável legal do menor ou o próprio aluno maior."""
    student = student_info(student_id)
    if student is None:
        return set()
    return {
        user_id
        for user_id in portal_user_ids(student_id, on)
        if student.person_id in {t.person_id for t in titulars_for_user(user_id, on)}
    }


__all__ = [
    "ENROLLMENT_DOCUMENT_KINDS",
    "RELATIONSHIPS",
    "SEXES",
    "STUDENT_ACTIVE",
    "STUDENT_INACTIVE",
    "STUDENT_PROSPECT",
    "STUDENT_TRANSFERRED",
    "ContractParty",
    "DocumentSituation",
    "FinancialGuardianOption",
    "PersonData",
    "PersonMatch",
    "PortalStudent",
    "StudentInfo",
    "StudentReachedMajority",
    "Titular",
    "active_teachers",
    "adopt_document",
    "classroom_accommodations",
    "contract_party",
    "data_subject",
    "document_situations",
    "financial_guardian_options",
    "has_guardianship",
    "has_possible_duplicate",
    "import_guardianship",
    "import_person",
    "import_student",
    "is_minor",
    "legal_portal_user_ids",
    "mask_document",
    "move_student_unit",
    "person_exists",
    "person_for_user",
    "person_matches",
    "person_names",
    "person_user_id",
    "persons_by_cpf",
    "portal_students",
    "portal_user_ids",
    "search_students",
    "set_student_status",
    "student_info",
    "student_infos",
    "student_is_complete",
    "student_person_ids",
    "students_by_person",
    "students_by_registration",
    "submit_document",
    "teacher_for_user",
    "teacher_is_active",
    "teacher_names",
    "teacher_user_ids",
    "titulars_for_user",
]
