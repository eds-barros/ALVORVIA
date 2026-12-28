"""Documentos pendentes de todas as matrículas em vigor, em uma lista só (C10.3, ADR-0055).

Compara o cadastro da pessoa com as exigências de hoje. O retrato gravado na efetivação
(``EnrollmentDocumentCheck``) não muda: aqui ele só informa o que foi dispensado.
"""

from __future__ import annotations

from collections import Counter
from typing import NamedTuple

from django.db.models import QuerySet, TextField
from django.db.models.functions import Cast
from django.utils import timezone

from apps.enrollment.models import DocumentRequirement, Enrollment, EnrollmentDocumentCheck, Holder
from apps.institution.interfaces import open_periods
from apps.people.interfaces import DocumentSituation, best_situations, student_person_names

#: O que ainda depende da família ou da Secretaria.
OPEN_SITUATIONS = tuple(s for s in DocumentSituation if s is not DocumentSituation.VERIFIED)


class PendingRow(NamedTuple):
    """Linha leve: são criadas para todas as matrículas, e os detalhes só para a página pedida."""

    enrollment_id: str
    student_name: str
    is_waiting: bool
    #: (exigência, pessoa, situação) de cada documento pendente.
    documents: list[tuple[DocumentRequirement, str, str]]


class PendingList(NamedTuple):
    rows: list[PendingRow]
    #: Documentos distintos por situação, antes do filtro de situação.
    totals: dict[str, int]


def in_force(qs: QuerySet[Enrollment]) -> QuerySet[Enrollment]:
    """Pendentes e ativas de período não encerrado; trancada e encerrada não têm o que cobrar."""
    return qs.filter(
        status__in=(Enrollment.Status.PENDING, Enrollment.Status.ACTIVE), academic_period_id__in=list(open_periods())
    )


def pending_documents(qs: QuerySet[Enrollment], *, kind: str = "", situation: str = "") -> PendingList:
    """Uma linha por matrícula com pendência: primeiro as que esperam a efetivação, depois por nome."""
    required = DocumentRequirement.objects.filter(is_active=True)
    if kind:
        required = required.filter(kind=kind)
    requirements = [
        (req, req.kind, req.holder == Holder.STUDENT, str(req.program_id) if req.program_id else None)
        for req in required.order_by("-holder", "kind", "created_at")
    ]
    if not requirements:
        return PendingList([], dict.fromkeys(OPEN_SITUATIONS, 0))
    qs = in_force(qs)
    students = student_person_names(qs.values("student_id"))
    found = best_situations(
        qs.values("student_id"), qs.values("financial_guardian_id"), {r[1] for r in requirements}, timezone.localdate()
    )
    waived = {
        (str(enrollment), str(person), waived_kind)
        for enrollment, person, waived_kind in EnrollmentDocumentCheck.objects.filter(
            status=EnrollmentDocumentCheck.Status.WAIVED, enrollment__in=qs
        ).values_list("enrollment_id", "person_id", "requirement__kind")
    }
    # Ids em texto: em milhares de linhas, criar e comparar ``UUID`` custa mais que a consulta.
    names = ("id", "student_id", "financial_guardian_id", "program_id")
    keys = {f"{name}_key": Cast(name, TextField()) for name in names}
    # O CPF do responsável por dois irmãos aparece nas duas linhas, mas é um documento só.
    distinct: dict[tuple[str, str], str] = {}
    rows = []
    for enrollment, student, guardian, program, status in qs.annotate(**keys).values_list(*keys, "status"):
        if student not in students:  # aluno excluído do cadastro
            continue
        student_person, name = students[student]
        documents: dict[tuple[str, str], tuple[DocumentRequirement, str, str]] = {}
        for req, req_kind, of_student, req_program in requirements:
            person = student_person if of_student else guardian
            best = found.get(req_kind, {}).get(person, DocumentSituation.MISSING)
            if best is DocumentSituation.VERIFIED or (req_program and req_program != program):
                continue
            if waived and (enrollment, person, req_kind) in waived:
                continue
            distinct[person, req_kind] = best
            if not situation or best == situation:
                documents.setdefault((person, req_kind), (req, person, best))
        if documents:
            waiting = status == Enrollment.Status.PENDING
            rows.append(PendingRow(enrollment, name, waiting, list(documents.values())))
    rows.sort(key=lambda r: (not r.is_waiting, r.student_name.casefold(), r.enrollment_id))
    totals = Counter(distinct.values())
    return PendingList(rows, {s.value: totals[s] for s in OPEN_SITUATIONS})
