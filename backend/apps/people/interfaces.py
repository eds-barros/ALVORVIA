"""Contrato público do módulo people para os demais módulos."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any

from django.db.models import Q

from apps.people.models import GuardianshipLink, Person, Student, Teacher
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


__all__ = [
    "PortalStudent",
    "StudentReachedMajority",
    "active_teachers",
    "is_minor",
    "person_exists",
    "portal_students",
    "student_is_complete",
    "teacher_for_user",
    "teacher_is_active",
    "teacher_names",
    "teacher_user_ids",
]
