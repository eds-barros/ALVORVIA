"""Conselho de classe: deliberações e ata (RF-ACA-008; RN-ACA-004; ADR-0038)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from django.db import transaction
from django.utils import timezone

from apps.academic import pdf, results
from apps.academic.diary import _invalid
from apps.academic.models import ClassCouncil, ClassResult, CouncilDecision, EnrollmentResult, Outcome
from apps.audit.interfaces import AuditAction, record
from apps.core.data_classification import DataClass
from apps.core.exceptions import ConflictError
from apps.curriculum.interfaces import ClassGroupInfo
from apps.documents.interfaces import UploadedFile, add_version, create_document
from apps.institution.interfaces import period_names, unit_names
from apps.people.interfaces import student_infos

TEXT_MAX = 5000
REASON_MAX = 1000
Choice = CouncilDecision.Choice


@dataclass(frozen=True, slots=True)
class DecisionInput:
    enrollment_id: uuid.UUID
    choice: str
    reason: str = ""


def get_council(item: ClassResult | None) -> ClassCouncil | None:
    if item is None:
        return None
    found: ClassCouncil | None = ClassCouncil.objects.filter(class_result=item).prefetch_related("decisions").first()
    return found


@transaction.atomic
def save_council(
    class_group_id: uuid.UUID, held_on: date, participants: str, notes: str, decisions: list[DecisionInput]
) -> ClassCouncil:
    """Registra a reunião, aplica as deliberações e gera a ata. Refazer gera nova versão da ata."""
    group = results.get_group(class_group_id)
    item = results.lock_result(group)
    if item.status != ClassResult.Status.COMPUTED:
        raise ConflictError("Apure o resultado antes do conselho.", code="result_not_computed")
    participants, notes = participants.strip(), notes.strip()
    if held_on > timezone.localdate():
        raise _invalid("held_on", "A data não pode ser futura.")
    if not participants:
        raise _invalid("participants", "Informe quem participou.")
    for name, value in (("participants", participants), ("notes", notes)):
        if len(value) > TEXT_MAX:
            raise _invalid(name, f"Use até {TEXT_MAX} caracteres.")
    students = {r.enrollment_id: r for r in EnrollmentResult.objects.filter(class_result=item)}
    if len({d.enrollment_id for d in decisions}) != len(decisions):
        raise _invalid("decisions", "Há mais de uma deliberação para o mesmo aluno.")
    for d in decisions:
        row = students.get(d.enrollment_id)
        if row is None or not results.can_deliberate(row.base_status, item.unit_id):
            raise _invalid("decisions", "O conselho não pode mudar a situação deste aluno.", code="not_deliberable")
        if d.choice == Choice.APPROVE and not d.reason.strip():
            raise _invalid("decisions", "Informe o motivo de cada aprovação.", code="reason_required")
        if len(d.reason) > REASON_MAX:
            raise _invalid("decisions", f"Use até {REASON_MAX} caracteres no motivo.")
    before = {r.enrollment_id: r.status for r in students.values()}
    found = get_council(item) or ClassCouncil(class_result=item)
    found.held_on, found.participants, found.notes = held_on, participants, notes
    found.save()
    found.decisions.all().delete()
    rows = CouncilDecision.objects.bulk_create(
        CouncilDecision(
            council=found, enrollment_id=d.enrollment_id, choice=d.choice, reason=d.reason.strip(),
            previous_status=students[d.enrollment_id].base_status,
        )
        for d in decisions
    )  # fmt: skip
    by_id = {d.enrollment_id: d for d in rows}
    for r in students.values():
        results.settle(r, list(r.subjects.all()), group.stage, by_id.get(r.enrollment_id))
        if r.status != before[r.enrollment_id]:
            r.save(update_fields=["status", "updated_at"])
    _file_minutes(found, group, rows, students)
    changes = {
        str(r.enrollment_id): [before[r.enrollment_id], str(r.status)]
        for r in students.values() if r.status != before[r.enrollment_id]
    }  # fmt: skip
    record(
        AuditAction.UPDATE, entity_type=ClassCouncil._meta.label, entity_id=found.id, unit_id=item.unit_id,
        changes={"held_on": [None, str(held_on)], **changes},
    )  # fmt: skip
    return found


def _file_minutes(
    council: ClassCouncil,
    group: ClassGroupInfo,
    decisions: list[CouncilDecision],
    students: dict[uuid.UUID, EnrollmentResult],
) -> None:
    infos = student_infos({r.student_id for r in students.values()})
    rows = []
    for d in decisions:
        student = infos.get(students[d.enrollment_id].student_id)
        rows.append(
            [
                student.name if student else "",
                Outcome(d.previous_status).label,
                Choice(d.choice).label,
                Outcome(students[d.enrollment_id].status).label,
                d.reason,
            ]
        )
    rows.sort(key=lambda r: r[0].casefold())
    period = period_names([group.academic_period_id]).get(group.academic_period_id, "")
    unit = unit_names([group.unit_id]).get(group.unit_id, "")
    content = pdf.council_minutes(
        head=[
            ("Unidade", unit), ("Turma", f"{group.name} · {group.level_name}"), ("Período letivo", period),
            ("Data da reunião", f"{council.held_on:%d/%m/%Y}"),
        ],
        participants=council.participants, notes=council.notes, rows=rows,
    )  # fmt: skip
    upload = UploadedFile(f"ata-conselho-{council.held_on:%Y-%m-%d}.pdf", content)
    if council.document_id:
        add_version(council.document_id, upload)
        return
    document = create_document(
        owner_type=ClassCouncil._meta.label, owner_id=council.id, category="council_minutes",
        title=f"Ata do conselho de classe · {group.name} · {period}", upload=upload, data_class=DataClass.SENSITIVE,
    )  # fmt: skip
    council.document_id = document.id
    council.save(update_fields=["document_id", "updated_at"])
