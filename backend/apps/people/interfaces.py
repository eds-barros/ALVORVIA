"""Contrato público do módulo people para os demais módulos."""

from __future__ import annotations

import uuid
from typing import Any

from apps.people.models import Person, Student, Teacher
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


__all__ = [
    "StudentReachedMajority",
    "active_teachers",
    "is_minor",
    "person_exists",
    "student_is_complete",
    "teacher_for_user",
    "teacher_is_active",
    "teacher_names",
    "teacher_user_ids",
]
