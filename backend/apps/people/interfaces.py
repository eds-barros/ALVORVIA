"""Contrato público do módulo people para os demais módulos."""

from __future__ import annotations

import uuid

from apps.people.models import Person, Student
from apps.people.services import StudentReachedMajority, is_minor


def person_exists(person_id: uuid.UUID) -> bool:
    """A pessoa existe e não foi anonimizada?"""
    return Person.objects.filter(id=person_id, anonymized_at__isnull=True).exists()


def student_is_complete(student_id: uuid.UUID) -> bool:
    """Cadastro do aluno concluído (RN-CAD-003): condição para a matrícula."""
    return Student.objects.filter(id=student_id, is_complete=True).exists()


__all__ = ["StudentReachedMajority", "is_minor", "person_exists", "student_is_complete"]
