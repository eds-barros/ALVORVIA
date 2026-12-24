"""Pré-matrícula online (HU-MAT-001, RF-MAT-004): formulário público, conferência e conversão.

O formulário não exige login. Quem envia recebe um protocolo e um código de acesso; só o hash do
código fica no banco. As respostas públicas nunca dizem se um CPF ou nome já existe no cadastro:
isso aparece apenas para a Secretaria, que decide na conversão.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.data_classification import DataClass
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.core.validators import is_valid_cpf, normalize_cpf
from apps.curriculum.interfaces import ClassGroupInfo, class_groups_for
from apps.documents.interfaces import UploadedFile, add_version, create_document, delete_document
from apps.enrollment import services
from apps.enrollment.models import DocumentRequirement, Enrollment, Holder, PreEnrollment, PreEnrollmentDocument
from apps.enrollment.requirements import KIND_LABELS
from apps.institution.interfaces import PeriodInfo, active_units, resolve_parameter, unit_periods
from apps.people.interfaces import (
    PersonData,
    PersonMatch,
    adopt_document,
    has_guardianship,
    import_guardianship,
    import_person,
    import_student,
    is_minor,
    person_matches,
)

PARAMETER = "enrollment.online_pre_enrollment"
S = PreEnrollment.Status
# Sem 0/O e 1/I/L: o responsável pode precisar digitar o protocolo e o código.
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
PROTOCOL_LENGTH = 8
CODE_LENGTH = 12
PHONE_LENGTHS = (10, 11)
MIN_REASON = 5
DRAFT_DAYS = 7
DECIDED_DAYS = 90


@dataclass(frozen=True, slots=True)
class PreEnrollmentInput:
    unit_id: uuid.UUID
    academic_period_id: uuid.UUID
    level_id: uuid.UUID
    student_name: str
    student_birth_date: date
    guardian_name: str
    guardian_cpf: str
    guardian_email: str
    guardian_phone: str
    relationship: str
    student_cpf: str = ""
    preferred_shift: str = ""


@dataclass(frozen=True, slots=True)
class RequiredDocument:
    kind: str
    kind_label: str
    holder: str
    is_sent: bool


def _invalid(field: str, message: str) -> DomainError:
    return DomainError(message, code="validation_error", errors={field: [message]})


def _audit(action: str, item: PreEnrollment, before: str | None, reason: str = "") -> None:
    record(
        action, entity_type=PreEnrollment._meta.label, entity_id=item.id, unit_id=item.unit_id,
        changes={"status": [before, item.status]}, reason=reason,
    )  # fmt: skip


def _digest(code: str) -> str:
    return hashlib.sha256(code.strip().upper().encode()).hexdigest()


def _token(length: int) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


# ------------------------------------------------------------------ formulário público


def _open_groups(unit_id: uuid.UUID) -> list[tuple[PeriodInfo, list[ClassGroupInfo]]]:
    """Turmas da educação básica que recebem pré-matrícula, por período não encerrado nem terminado."""
    if not resolve_parameter(PARAMETER, unit_id):
        return []
    rows = []
    for period in unit_periods(unit_id):
        if period.end_date < timezone.localdate():
            continue
        groups = [g for g in class_groups_for(unit_id, period.id) if g.education_level == "basic"]
        if groups:
            rows.append((period, groups))
    return rows


def offer() -> list[dict[str, object]]:
    """Unidades, períodos e séries abertos. Não informa vagas: a Secretaria confirma na análise."""
    units: list[dict[str, object]] = []
    for unit_id, unit_name in active_units():
        periods = []
        for period, groups in _open_groups(unit_id):
            levels: dict[uuid.UUID, dict[str, object]] = {}
            for group in sorted(groups, key=lambda g: (g.program_name, g.level_sequence)):
                level = levels.setdefault(
                    group.level_id,
                    {"id": group.level_id, "name": group.level_name, "program_name": group.program_name, "shifts": {}},
                )
                level["shifts"][group.shift] = group.shift_label  # type: ignore[index]
            periods.append(
                {
                    "id": period.id,
                    "name": period.name,
                    "levels": [
                        {**lv, "shifts": [{"value": v, "label": label} for v, label in lv["shifts"].items()]}  # type: ignore[attr-defined]
                        for lv in levels.values()
                    ],
                }
            )
        if periods:
            units.append({"id": unit_id, "name": unit_name, "periods": periods})
    return units


def _clean(data: PreEnrollmentInput) -> tuple[ClassGroupInfo, dict[str, str]]:
    groups = [g for p, gs in _open_groups(data.unit_id) if p.id == data.academic_period_id for g in gs]
    group = next((g for g in groups if g.level_id == data.level_id), None)
    if group is None:
        raise _invalid("level_id", "Esta série não está recebendo pré-matrículas.")
    if data.preferred_shift and data.preferred_shift not in {g.shift for g in groups if g.level_id == data.level_id}:
        raise _invalid("preferred_shift", "Turno indisponível para esta série.")
    today = timezone.localdate()
    if data.student_birth_date > today:
        raise _invalid("student_birth_date", "A data de nascimento não pode ser futura.")
    if not is_minor(data.student_birth_date, today):
        raise _invalid("student_birth_date", "Aluno maior de idade: faça a matrícula com a secretaria.")
    values = {
        "student_name": " ".join(data.student_name.split()),
        "guardian_name": " ".join(data.guardian_name.split()),
        "student_cpf": normalize_cpf(data.student_cpf),
        "guardian_cpf": normalize_cpf(data.guardian_cpf),
        "guardian_phone": normalize_cpf(data.guardian_phone),
        "guardian_email": data.guardian_email.strip(),
    }
    for field in ("student_name", "guardian_name"):
        if " " not in values[field]:
            raise _invalid(field, "Informe o nome completo.")
    if values["student_cpf"] and not is_valid_cpf(values["student_cpf"]):
        raise _invalid("student_cpf", "CPF inválido.")
    if not is_valid_cpf(values["guardian_cpf"]):
        raise _invalid("guardian_cpf", "CPF inválido.")
    if values["student_cpf"] == values["guardian_cpf"]:
        raise _invalid("student_cpf", "O CPF do aluno deve ser diferente do CPF do responsável.")
    if len(values["guardian_phone"]) not in PHONE_LENGTHS:
        raise _invalid("guardian_phone", "Informe o celular com DDD.")
    return group, values


@transaction.atomic
def start(data: PreEnrollmentInput) -> tuple[PreEnrollment, str]:
    """Cria o rascunho e devolve o código de acesso, que não pode ser consultado depois."""
    group, values = _clean(data)
    protocol = _token(PROTOCOL_LENGTH)
    while PreEnrollment.objects.filter(protocol=protocol).exists():  # pragma: no cover - colisão improvável
        protocol = _token(PROTOCOL_LENGTH)
    code = _token(CODE_LENGTH)
    item: PreEnrollment = PreEnrollment.objects.create(
        protocol=protocol, access_code_hash=_digest(code), unit_id=data.unit_id,
        academic_period_id=data.academic_period_id, program_id=group.program_id, level_id=data.level_id,
        preferred_shift=data.preferred_shift, student_birth_date=data.student_birth_date,
        relationship=data.relationship, **values,
    )  # fmt: skip
    _audit(AuditAction.CREATE, item, None)
    return item, code


def authenticate(protocol: str, code: str, *, lock: bool = False) -> PreEnrollment:
    """Localiza pelo protocolo e código; a mesma resposta para protocolo inexistente e código errado."""
    qs = PreEnrollment.objects.select_for_update() if lock else PreEnrollment.objects.all()
    item: PreEnrollment | None = qs.filter(protocol=protocol.strip().upper()).first()
    digest = _digest(code)
    if item is None or not hmac.compare_digest(item.access_code_hash, digest):
        raise NotFoundError("Protocolo ou código de acesso incorreto.", code="pre_enrollment_not_found")
    return item


def required_documents(item: PreEnrollment) -> list[RequiredDocument]:
    """Documentos exigidos para o curso; lista vazia se a unidade não exige documentos (RN-MAT-006)."""
    if not resolve_parameter("enrollment.require_documents", item.unit_id):
        return []
    sent = set(item.documents.values_list("kind", "holder"))
    rows = DocumentRequirement.objects.filter(
        Q(program_id__isnull=True) | Q(program_id=item.program_id), is_active=True
    )
    pairs = dict.fromkeys(rows.order_by("-holder", "kind").values_list("kind", "holder"))
    return [
        RequiredDocument(kind, KIND_LABELS.get(kind, kind), holder, (kind, holder) in sent) for kind, holder in pairs
    ]


@transaction.atomic
def attach(protocol: str, code: str, kind: str, holder: str, upload: UploadedFile) -> PreEnrollment:
    """Recebe um documento exigido enquanto a pré-matrícula é rascunho; reenviar substitui."""
    item = _draft(protocol, code)
    if (kind, holder) not in {(d.kind, d.holder) for d in required_documents(item)}:
        raise _invalid("kind", "Este documento não é exigido.")
    current = item.documents.filter(kind=kind, holder=holder).first()
    if current is not None:
        add_version(current.document_id, upload)
        return item
    document = create_document(
        owner_type=PreEnrollment._meta.label, owner_id=item.id, category="pre_enrollment", title=KIND_LABELS[kind],
        upload=upload, data_class=DataClass.RESTRICTED,
    )  # fmt: skip
    PreEnrollmentDocument.objects.create(pre_enrollment=item, kind=kind, holder=holder, document_id=document.id)
    return item


def _draft(protocol: str, code: str) -> PreEnrollment:
    item = authenticate(protocol, code, lock=True)
    if item.status != S.DRAFT:
        raise ConflictError("A pré-matrícula já foi enviada.", code="pre_enrollment_not_draft")
    return item


@transaction.atomic
def submit(protocol: str, code: str) -> PreEnrollment:
    """Envia para análise da Secretaria; exige todos os documentos obrigatórios (HU-MAT-001)."""
    item = _draft(protocol, code)
    missing = [d.kind_label for d in required_documents(item) if not d.is_sent]
    if missing:
        raise DomainError(
            "Envie os documentos obrigatórios: " + ", ".join(missing) + ".",
            code="pre_enrollment_documents_missing",
            errors={"documents": missing},
        )
    item.status = S.SUBMITTED
    item.submitted_at = timezone.now()
    item.save(update_fields=["status", "submitted_at", "updated_at"])
    _audit(AuditAction.UPDATE, item, S.DRAFT)
    return item


# ------------------------------------------------------------------ Secretaria


def matches(item: PreEnrollment) -> tuple[list[PersonMatch], list[PersonMatch]]:
    """Cadastros existentes que podem ser o aluno e o responsável."""
    return (
        person_matches(item.student_name, item.student_birth_date, item.student_cpf),
        person_matches(item.guardian_name, None, item.guardian_cpf),
    )


def _submitted(pre_enrollment_id: uuid.UUID) -> PreEnrollment:
    item: PreEnrollment | None = PreEnrollment.objects.select_for_update().filter(id=pre_enrollment_id).first()
    if item is None:
        raise NotFoundError("Pré-matrícula não encontrada.", code="pre_enrollment_not_found")
    if item.status != S.SUBMITTED:
        raise ConflictError("A pré-matrícula não está em análise.", code="pre_enrollment_not_submitted")
    return item


def _decide(item: PreEnrollment, status: str, actor: uuid.UUID | None, reason: str = "") -> None:
    item.status = status
    item.decided_at = timezone.now()
    item.decided_by = actor
    item.rejection_reason = reason
    item.save()
    _audit(AuditAction.UPDATE, item, S.SUBMITTED, reason)


@transaction.atomic
def reject(pre_enrollment_id: uuid.UUID, reason: str, actor: uuid.UUID | None) -> PreEnrollment:
    reason = reason.strip()
    if len(reason) < MIN_REASON:
        raise _invalid("reason", f"Informe o motivo (mínimo de {MIN_REASON} caracteres).")
    item = _submitted(pre_enrollment_id)
    _decide(item, S.REJECTED, actor, reason)
    return item


@dataclass(frozen=True, slots=True)
class ConversionInput:
    class_group_id: uuid.UUID
    is_legal_guardian: bool
    confirm_matches: bool = False
    student_person_id: uuid.UUID | None = None
    over_capacity_reason: str = ""


def _student_person(item: PreEnrollment, chosen: uuid.UUID | None, found: list[PersonMatch]) -> uuid.UUID:
    options = {m.person_id: m for m in found}
    if chosen is not None and chosen not in options:
        raise _invalid("student_person_id", "O cadastro escolhido não corresponde ao aluno.")
    by_cpf = next((m.person_id for m in found if m.by_cpf), None)
    if by_cpf is not None and chosen not in (None, by_cpf):
        raise _invalid("student_person_id", "O CPF informado pertence a outro cadastro da lista.")
    existing = chosen or by_cpf
    if existing is not None:
        return existing
    return import_person(
        PersonData(full_name=item.student_name, birth_date=item.student_birth_date, cpf=item.student_cpf or None)
    )


@transaction.atomic
def convert(
    pre_enrollment_id: uuid.UUID,
    data: ConversionInput,
    *,
    actor: uuid.UUID | None,
    can_access: Callable[[uuid.UUID], bool],
    can_override_capacity: bool,
) -> Enrollment:
    """Cria ou reaproveita os cadastros e registra a matrícula pendente, tudo ou nada.

    Cadastro existente não é alterado com o que foi declarado na internet. Os documentos passam
    para as pessoas como pendentes de conferência.
    """
    item = _submitted(pre_enrollment_id)
    group = services.target_class_group(data.class_group_id)
    if group.unit_id != item.unit_id or group.academic_period_id != item.academic_period_id:
        raise _invalid("class_group_id", "Escolha uma turma da unidade e do período solicitados.")
    student_matches, guardian_matches = matches(item)
    if (student_matches or guardian_matches) and not data.confirm_matches:
        raise ConflictError(
            "Há cadastros que podem ser destas pessoas. Confira antes de converter.", code="pre_enrollment_matches"
        )
    student_person = _student_person(item, data.student_person_id, student_matches)
    match = next((m for m in student_matches if m.person_id == student_person), None)
    if match is not None and match.unit_id is not None and not can_access(match.unit_id):
        raise _invalid("student_person_id", "O aluno pertence a uma unidade fora do seu acesso.")
    student_id = match.student_id if match and match.student_id else import_student(student_person, item.unit_id)
    guardian_id = (
        guardian_matches[0].person_id
        if guardian_matches
        else import_person(
            PersonData(
                full_name=item.guardian_name, cpf=item.guardian_cpf, email=item.guardian_email,
                phone=item.guardian_phone,
            )
        )
    )  # fmt: skip
    if not has_guardianship(student_id, guardian_id):
        import_guardianship(
            student_id, guardian_id, relationship=item.relationship, legal=data.is_legal_guardian, financial=True
        )
    owners = {Holder.STUDENT.value: student_person, Holder.FINANCIAL_GUARDIAN.value: guardian_id}
    for document in item.documents.all():
        adopt_document(owners[document.holder], document.kind, document.document_id)
    item.documents.all().delete()
    enrollment = services.create_enrollment(
        services.EnrollmentInput(
            student_id=student_id, class_group_id=group.id, financial_guardian_id=guardian_id,
            over_capacity_reason=data.over_capacity_reason, notes=f"Pré-matrícula online {item.protocol}.",
        ),
        can_override_capacity=can_override_capacity,
    )  # fmt: skip
    item.enrollment = enrollment
    _decide(item, S.CONVERTED, actor)
    return enrollment


def purge_expired() -> int:
    """Apaga rascunhos parados e pré-matrículas decididas há mais tempo que o prazo (A VALIDAR, AV-09)."""
    now = timezone.now()
    due = PreEnrollment.objects.filter(
        Q(status=S.DRAFT, created_at__lt=now - timedelta(days=DRAFT_DAYS))
        | Q(status__in=(S.REJECTED, S.CONVERTED), decided_at__lt=now - timedelta(days=DECIDED_DAYS))
    )
    count = 0
    for item in due:
        with transaction.atomic():
            for document in item.documents.all():
                delete_document(document.document_id, actor_id=None)
            _audit(AuditAction.DELETE, item, item.status)
            item.delete()
        count += 1
    return count
