"""Exigências para efetivar a matrícula: documentos e contrato (RN-MAT-006)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.interfaces import program_exists
from apps.enrollment.models import Contract, DocumentRequirement, Enrollment, EnrollmentDocumentCheck, Holder
from apps.institution.interfaces import resolve_parameter
from apps.people.interfaces import (
    ENROLLMENT_DOCUMENT_KINDS,
    DocumentSituation,
    document_situations,
    person_names,
    student_info,
)

KIND_LABELS = dict(ENROLLMENT_DOCUMENT_KINDS)
WAIVED = EnrollmentDocumentCheck.Status.WAIVED.value
VERIFIED = EnrollmentDocumentCheck.Status.VERIFIED.value
MIN_REASON = 5
REASON_MAX = 1000


@dataclass(frozen=True, slots=True)
class DocumentStatus:
    requirement_id: uuid.UUID
    kind: str
    kind_label: str
    holder: str
    person_id: uuid.UUID
    person_name: str
    status: str
    reason: str
    person_document_id: uuid.UUID | None

    @property
    def is_met(self) -> bool:
        return self.status in (VERIFIED, WAIVED)


@dataclass(frozen=True, slots=True)
class Situation:
    documents_required: bool
    contract_required: bool
    documents: list[DocumentStatus]
    contract_signed: bool

    @property
    def pending(self) -> list[str]:
        """Pendências que impedem a efetivação, em texto para a secretaria."""
        items = []
        if self.documents_required:
            items += [f"{d.kind_label} ({d.person_name})" for d in self.documents if not d.is_met]
        if self.contract_required and not self.contract_signed:
            items.append("Assinatura do contrato")
        return items


def _applicable(enrollment: Enrollment) -> list[tuple[DocumentRequirement, uuid.UUID]]:
    """Exigências do curso com o titular; a mesma pessoa e tipo aparece uma vez só."""
    student = student_info(enrollment.student_id)
    if student is None:  # pragma: no cover - o aluno não é excluído com matrícula
        return []
    holders = {
        Holder.STUDENT.value: student.person_id,
        Holder.FINANCIAL_GUARDIAN.value: enrollment.financial_guardian_id,
    }
    rows: dict[tuple[uuid.UUID, str], tuple[DocumentRequirement, uuid.UUID]] = {}
    for req in DocumentRequirement.objects.filter(is_active=True).order_by("-holder", "kind", "created_at"):
        if req.program_id is None or req.program_id == enrollment.program_id:
            person_id = holders[req.holder]
            rows.setdefault((person_id, req.kind), (req, person_id))
    return list(rows.values())


def document_statuses(enrollment: Enrollment) -> list[DocumentStatus]:
    checks = {c.requirement_id: c for c in enrollment.document_checks.select_related("requirement")}
    if enrollment.status == Enrollment.Status.PENDING:
        applicable = _applicable(enrollment)
    else:  # depois da efetivação vale o retrato, não a configuração de hoje
        applicable = [(c.requirement, c.person_id) for c in checks.values()]
    names = person_names({person_id for _, person_id in applicable})
    found = document_situations({person_id for _, person_id in applicable}, timezone.localdate())
    rows = []
    for req, person_id in applicable:
        check = checks.get(req.id)
        if check is not None:
            status, document_id, reason = check.status, check.person_document_id, check.reason
        else:
            situation, document_id = found.get((person_id, req.kind), (DocumentSituation.MISSING, None))
            status, reason = situation.value, ""
        rows.append(
            DocumentStatus(
                requirement_id=req.id, kind=req.kind, kind_label=KIND_LABELS.get(req.kind, req.kind),
                holder=req.holder, person_id=person_id, person_name=names.get(person_id, ""),
                status=status, reason=reason, person_document_id=document_id,
            )
        )  # fmt: skip
    return rows


def situation(enrollment: Enrollment) -> Situation:
    return Situation(
        documents_required=bool(resolve_parameter("enrollment.require_documents", enrollment.unit_id)),
        contract_required=bool(resolve_parameter("enrollment.require_contract", enrollment.unit_id)),
        documents=document_statuses(enrollment),
        contract_signed=enrollment.contracts.filter(status=Contract.Status.SIGNED).exists(),
    )


def ensure_met(enrollment: Enrollment, actor: uuid.UUID | None) -> None:
    """Barra a efetivação com pendências e grava o retrato dos documentos conferidos (RN-MAT-006)."""
    current = situation(enrollment)
    if current.pending:
        raise ConflictError(
            "Faltam exigências para efetivar: " + "; ".join(current.pending) + ".",
            code="enrollment_requirements_pending",
            errors={"requirements": current.pending},
        )
    EnrollmentDocumentCheck.objects.bulk_create(
        EnrollmentDocumentCheck(
            enrollment=enrollment, requirement_id=d.requirement_id, person_id=d.person_id, status=VERIFIED,
            person_document_id=d.person_document_id, checked_by=actor,
        )
        for d in current.documents
        if d.status == VERIFIED
    )  # fmt: skip


def _pending_enrollment(enrollment_id: uuid.UUID) -> Enrollment:
    enrollment: Enrollment | None = Enrollment.objects.select_for_update().filter(id=enrollment_id).first()
    if enrollment is None:
        raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
    if enrollment.status != Enrollment.Status.PENDING:
        raise ConflictError("A matrícula não está mais pendente.", code="enrollment_not_pending")
    return enrollment


@transaction.atomic
def waive_document(enrollment_id: uuid.UUID, requirement_id: uuid.UUID, reason: str, actor: uuid.UUID | None) -> None:
    """Dispensa um documento exigido, com justificativa auditada."""
    reason = reason.strip()
    if not MIN_REASON <= len(reason) <= REASON_MAX:
        message = f"Informe a justificativa ({MIN_REASON} a {REASON_MAX} caracteres)."
        raise DomainError(message, code="validation_error", errors={"reason": [message]})
    enrollment = _pending_enrollment(enrollment_id)
    row = next((d for d in document_statuses(enrollment) if d.requirement_id == requirement_id), None)
    if row is None:
        raise NotFoundError("Exigência não encontrada nesta matrícula.", code="requirement_not_found")
    if row.is_met:
        raise ConflictError("O documento já está conferido ou dispensado.", code="requirement_already_met")
    EnrollmentDocumentCheck.objects.create(
        enrollment=enrollment, requirement_id=requirement_id, person_id=row.person_id, status=WAIVED,
        reason=reason, checked_by=actor,
    )  # fmt: skip
    _audit(enrollment, {row.kind: [row.status, WAIVED]}, reason)


@transaction.atomic
def undo_waiver(enrollment_id: uuid.UUID, requirement_id: uuid.UUID) -> None:
    enrollment = _pending_enrollment(enrollment_id)
    check = enrollment.document_checks.filter(requirement_id=requirement_id, status=WAIVED).first()
    if check is None:
        raise NotFoundError("Dispensa não encontrada.", code="waiver_not_found")
    kind = check.requirement.kind
    check.delete()
    _audit(enrollment, {kind: [WAIVED, None]}, "")


def _audit(enrollment: Enrollment, changes: dict[str, list[str | None]], reason: str) -> None:
    record(
        AuditAction.UPDATE, entity_type=Enrollment._meta.label, entity_id=enrollment.id,
        unit_id=enrollment.unit_id, changes={"documents": changes}, reason=reason,
    )  # fmt: skip


# ------------------------------------------------------------------ configuração


@transaction.atomic
def add_requirement(kind: str, holder: str, program_id: uuid.UUID | None) -> DocumentRequirement:
    if kind not in KIND_LABELS:
        raise DomainError("Tipo inválido.", code="validation_error", errors={"kind": ["Tipo de documento inválido."]})
    if program_id is not None and not program_exists(program_id):
        raise DomainError("Curso inválido.", code="validation_error", errors={"program_id": ["Curso não encontrado."]})
    try:
        with transaction.atomic():
            requirement: DocumentRequirement = DocumentRequirement.objects.create(
                kind=kind, holder=holder, program_id=program_id
            )
    except IntegrityError as exc:
        raise ConflictError("Este documento já é exigido.", code="requirement_duplicate") from exc
    record(
        AuditAction.CREATE, entity_type=DocumentRequirement._meta.label, entity_id=requirement.id,
        changes={"kind": [None, kind], "holder": [None, holder]},
    )  # fmt: skip
    return requirement


@transaction.atomic
def remove_requirement(requirement_id: uuid.UUID) -> None:
    """Deixa de exigir (a linha fica para o histórico das matrículas já efetivadas)."""
    if not DocumentRequirement.objects.filter(id=requirement_id, is_active=True).update(
        is_active=False, updated_at=timezone.now()
    ):
        raise NotFoundError("Exigência não encontrada.", code="requirement_not_found")
    record(
        AuditAction.UPDATE, entity_type=DocumentRequirement._meta.label, entity_id=requirement_id,
        changes={"is_active": [True, False]},
    )  # fmt: skip
