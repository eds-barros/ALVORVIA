"""Consultas do cadastro de pessoas.

Busca por nome: ``ILIKE`` (``icontains``). Quando a extensão ``pg_trgm`` existe (CI e RDS), a
migração cria o índice trigram sobre ``UPPER(full_name)``, que acelera a mesma consulta; sem ela
(ambiente local), a busca funciona sem índice.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet, prefetch_related_objects

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import DomainError, NotFoundError
from apps.people.models import GuardianshipLink, HealthRecord, Person, SpecialNeed, Student

MIN_HEALTH_REASON = 10
_DIGITS = re.compile(r"\D")


def search_people(term: str = "", *, role: str = "") -> QuerySet[Person]:
    """Pessoas não anonimizadas, filtradas por nome, nome social, CPF ou RA e pelo papel."""
    qs = Person.objects.filter(anonymized_at__isnull=True).select_related("student", "teacher", "staff")
    term = " ".join(term.split())
    if term:
        digits = _DIGITS.sub("", term)
        cond = Q(full_name__icontains=term) | Q(social_name__icontains=term)
        if len(digits) == 11:  # noqa: PLR2004
            cond |= Q(cpf=digits)
        cond |= Q(student__registration_number=term)
        qs = qs.filter(cond)
    if role == "student":
        qs = qs.filter(student__isnull=False, student__deleted_at__isnull=True)
    elif role == "teacher":
        qs = qs.filter(teacher__isnull=False, teacher__deleted_at__isnull=True)
    elif role == "staff":
        qs = qs.filter(staff__isnull=False, staff__deleted_at__isnull=True)
    elif role == "guardian":
        qs = qs.filter(guardianships__deleted_at__isnull=True, guardianships__isnull=False).distinct()
    return qs.order_by("full_name", "id")


def mask_document(value: str | None) -> str | None:
    """Mascara CPF ou RG mantendo os dois últimos dígitos."""
    if not value:
        return value
    return "*" * max(len(value) - 2, 0) + value[-2:]


@dataclass(frozen=True, slots=True)
class HealthView:
    record: HealthRecord | None
    special_needs: list[SpecialNeed]


def read_health(person_id: uuid.UUID, *, reason: str, reason_required: bool) -> HealthView:
    """Lê saúde e necessidades especiais, registrando a consulta (RN-CAD-006, RF-AUD-002).

    Quem só consulta (Administrador, Direção) informa a justificativa (perfis.md, nota 2).
    """
    if reason_required and len(reason.strip()) < MIN_HEALTH_REASON:
        raise DomainError(
            "Informe a justificativa da consulta a dados de saúde.",
            code="health_reason_required",
            errors={"reason": ["Mínimo de 10 caracteres."]},
        )
    if not Person.objects.filter(id=person_id, anonymized_at__isnull=True).exists():
        raise NotFoundError("Pessoa não encontrada.", code="person_not_found")
    health = HealthRecord.objects.filter(person_id=person_id).first()
    needs = list(SpecialNeed.objects.filter(person_id=person_id).order_by("created_at"))
    fields: list[str] = []
    if health is not None:
        fields += [f"health_record.{name}" for name in ("blood_type", "allergies", "continuous_medications",
                                                        "dietary_restrictions", "health_plan_name",
                                                        "health_plan_number", "clinical_notes")]  # fmt: skip
    if needs:
        fields += ["special_need.category", "special_need.diagnosis_description", "special_need.cid_code"]
    record(
        AuditAction.VIEW_SENSITIVE,
        entity_type=Person._meta.label,
        entity_id=person_id,
        fields_viewed=fields,
        reason=reason.strip(),
    )
    return HealthView(record=health, special_needs=needs)


def with_roles(people: list[Person]) -> list[Person]:
    """Carrega de uma vez os vínculos de responsável, usados por ``person_roles``."""
    prefetch_related_objects(people, "guardianships")
    return people


def person_roles(person: Person) -> list[str]:
    roles = []
    for name in ("student", "teacher", "staff"):
        obj: Any = getattr(person, name, None)
        if obj is not None and obj.deleted_at is None:
            roles.append(name)
    if len(person.guardianships.all()):
        roles.append("guardian")
    return roles


def _by_name(term: str, prefix: str = "") -> Q:
    """Todas as palavras do termo, em qualquer ordem, no nome ou no nome social."""
    cond = Q()
    for word in term.split():
        cond &= Q(**{f"{prefix}full_name__icontains": word}) | Q(**{f"{prefix}social_name__icontains": word})
    return cond


def full_cpf(term: str) -> str:
    """O CPF digitado por inteiro; vazio se faltar dígito, para ninguém descobrir CPFs por partes."""
    digits = _DIGITS.sub("", term)
    return digits if len(digits) == 11 and not re.search(r"[^\d.\-\s]", term) else ""  # noqa: PLR2004


def global_students(term: str) -> QuerySet[Student]:
    """Alunos por nome, RA ou CPF completo (busca geral)."""
    cond = _by_name(term, "person__") | Q(registration_number__iexact=term)
    if cpf := full_cpf(term):
        cond |= Q(person__cpf=cpf)
    rows = Student.objects.filter(cond, person__anonymized_at__isnull=True).select_related("person")
    return rows.order_by("person__full_name", "id")


def global_people(term: str) -> QuerySet[Person]:
    """Responsáveis e equipe por nome ou CPF completo (busca geral). O aluno sai em ``global_students``."""
    cond = _by_name(term)
    if cpf := full_cpf(term):
        cond |= Q(cpf=cpf)
    links = GuardianshipLink.objects.filter(guardian_id=OuterRef("id")).exclude(
        relationship=GuardianshipLink.Relationship.SELF
    )
    role = Exists(links) | Q(teacher__isnull=False, teacher__deleted_at__isnull=True)
    role |= Q(staff__isnull=False, staff__deleted_at__isnull=True)
    rows = Person.objects.filter(cond, role, anonymized_at__isnull=True)
    return rows.select_related("student", "teacher", "staff").order_by("full_name", "id")
