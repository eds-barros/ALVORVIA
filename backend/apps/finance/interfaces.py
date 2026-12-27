"""Contrato público do módulo finance para os demais módulos."""

from __future__ import annotations

import uuid

from apps.finance.models import EnrollmentAccount
from apps.finance.receivables import OpenBalance, import_balance, imported_amounts
from apps.people.interfaces import person_for_user


def paid_by_user(user_id: uuid.UUID) -> set[uuid.UUID]:
    """Alunos com parcelas em nome deste usuário. O chamador ainda confere o acesso ao aluno (RN-CAD-005)."""
    person_id = person_for_user(user_id)
    if person_id is None:
        return set()
    return set(EnrollmentAccount.objects.filter(payer_person_id=person_id).values_list("student_id", flat=True))


__all__ = ["OpenBalance", "import_balance", "imported_amounts", "paid_by_user"]
