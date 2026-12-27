"""Regras da importação de cadastros legados (HU-IMP-001; ADR-0031).

Fluxo: envio → leitura e validação (staging) → prévia e relatório → confirmação → gravação
assíncrona pelos services de ``people`` → conclusão. Nada é gravado nos cadastros antes da
confirmação. Cada linha é gravada na própria transação: uma falha não desfaz as demais.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.imports import balances, enrollments
from apps.imports.models import ExternalReference, ImportJob, ImportRow
from apps.imports.spreadsheet import COLUMNS_BY_KIND, Sheet, read_sheet
from apps.imports.validation import RowResult, validate
from apps.people.interfaces import PersonData, import_guardianship, import_person, import_student, persons_by_cpf

SOURCE_MAX = 60
READY = (ImportRow.Status.VALID, ImportRow.Status.WARNING)


def _invalid(field_name: str, message: str, code: str = "validation_error") -> DomainError:
    return DomainError(message, code=code, errors={field_name: [message]})


def _audit(action: str, job: ImportJob, changes: dict[str, Any] | None = None, reason: str = "") -> None:
    record(action, entity_type=ImportJob._meta.label, entity_id=job.id, changes=changes, reason=reason)


def get_job(job_id: uuid.UUID) -> ImportJob:
    job: ImportJob | None = ImportJob.objects.filter(id=job_id).first()
    if job is None:
        raise NotFoundError("Lote de importação não encontrado.", code="import_job_not_found")
    return job


@dataclass(frozen=True)
class Upload:
    name: str
    data: bytes


def _validate(kind: str, sheet: Sheet, source: str, unit_ids: set[uuid.UUID] | None) -> list[RowResult]:
    if kind == ImportJob.Kind.BALANCES:
        return balances.validate(sheet, source, unit_ids)
    if kind == ImportJob.Kind.ENROLLMENTS:
        return enrollments.validate(sheet, source, unit_ids)
    return validate(sheet, source)


def create_job(
    upload: Upload, source_system: str, *, kind: str = ImportJob.Kind.STUDENTS, unit_ids: set[uuid.UUID] | None = None,
    actor_id: uuid.UUID | None = None,
) -> ImportJob:  # fmt: skip
    """Lê e valida a planilha e grava o lote na área de staging (situação ``validated``).

    ``unit_ids``: unidades que o ator alcança nos saldos e nas matrículas; ``None`` = todas.
    """
    source = " ".join(source_system.split())
    if not source:
        raise _invalid("source_system", "Informe o sistema de origem.")
    if len(source) > SOURCE_MAX:
        raise _invalid("source_system", "Nome do sistema de origem longo demais.")
    if len(upload.data) > settings.IMPORTS_MAX_BYTES:
        mb = settings.IMPORTS_MAX_BYTES // (1024 * 1024)
        raise _invalid("file", f"O arquivo passa de {mb} MB.", code="import_file_too_large")
    sheet = read_sheet(upload.name, upload.data, max_rows=settings.IMPORTS_MAX_ROWS, columns=COLUMNS_BY_KIND[kind])
    results = _validate(kind, sheet, source, unit_ids)
    counts = {status: 0 for status in ImportRow.Status.values}
    for row in results:
        counts[row.status] += 1
    with transaction.atomic():
        job = ImportJob.objects.create(
            kind=kind,
            created_by=actor_id,
            source_system=source,
            file_name=upload.name[-200:],
            file_sha256=hashlib.sha256(upload.data).hexdigest(),
            total_rows=len(results),
            valid_rows=counts[ImportRow.Status.VALID],
            warning_rows=counts[ImportRow.Status.WARNING],
            invalid_rows=counts[ImportRow.Status.INVALID],
        )
        ImportRow.objects.bulk_create(
            [
                ImportRow(
                    job=job, row_number=r.row_number, raw=r.raw, normalized=r.normalized, issues=r.issues,
                    status=r.status,
                )
                for r in results
            ],
            batch_size=500,
        )  # fmt: skip
        _audit(AuditAction.CREATE, job, {"total_rows": {"from": None, "to": job.total_rows}})
    return job


def confirm(job_id: uuid.UUID, actor: uuid.UUID | None) -> ImportJob:
    """Confirma o lote e agenda a gravação das linhas válidas e com aviso."""
    with transaction.atomic():
        job = ImportJob.objects.select_for_update().filter(id=job_id).first()
        if job is None:
            raise NotFoundError("Lote de importação não encontrado.", code="import_job_not_found")
        if job.status != ImportJob.Status.VALIDATED:
            raise ConflictError("Este lote já foi confirmado ou cancelado.", code="import_job_not_pending")
        if job.valid_rows + job.warning_rows == 0:
            raise DomainError("Não há linhas válidas para importar.", code="import_nothing_to_import")
        job.status = ImportJob.Status.IMPORTING
        job.confirmed_by = actor
        job.confirmed_at = timezone.now()
        job.save(update_fields=["status", "confirmed_by", "confirmed_at", "updated_at"])
        _audit(AuditAction.UPDATE, job, {"status": {"from": "validated", "to": "importing"}})
        from apps.imports.tasks import run_import

        transaction.on_commit(lambda: run_import.delay(str(job.id)))
    return job


def cancel(job_id: uuid.UUID) -> ImportJob:
    """Cancela um lote ainda não confirmado e descarta o conteúdo das linhas."""
    with transaction.atomic():
        job = ImportJob.objects.select_for_update().filter(id=job_id).first()
        if job is None:
            raise NotFoundError("Lote de importação não encontrado.", code="import_job_not_found")
        if job.status != ImportJob.Status.VALIDATED:
            raise ConflictError("Só é possível cancelar lotes não confirmados.", code="import_job_not_pending")
        job.status = ImportJob.Status.CANCELLED
        job.save(update_fields=["status", "updated_at"])
        _purge(job)
        _audit(AuditAction.UPDATE, job, {"status": {"from": "validated", "to": "cancelled"}})
    return job


# ------------------------------------------------------------------ Gravação


def _person_data(data: dict[str, Any]) -> PersonData:
    birth = data.get("birth_date")
    return PersonData(
        full_name=data["full_name"],
        birth_date=date.fromisoformat(birth) if birth else None,
        cpf=data.get("cpf"),
        social_name=data.get("social_name", ""),
        sex=data.get("sex", "not_informed"),
        mother_name=data.get("mother_name", ""),
        father_name=data.get("father_name", ""),
        email=data.get("email", ""),
        phone=data.get("phone", ""),
    )


def _reference(job: ImportJob, entity_type: str, entity_id: uuid.UUID, external_id: str) -> None:
    if external_id:
        ExternalReference.objects.create(
            source_system=job.source_system,
            entity_type=entity_type,
            entity_id=entity_id,
            external_id=external_id,
            job=job,
        )


def _referenced(job: ImportJob, entity_type: str, external_id: str) -> uuid.UUID | None:
    if not external_id:
        return None
    ref = ExternalReference.objects.filter(
        source_system=job.source_system, entity_type=entity_type, external_id=external_id
    ).first()
    return ref.entity_id if ref else None


def _guardian_id(job: ImportJob, data: dict[str, Any]) -> tuple[uuid.UUID, bool]:
    """Responsável já importado (origem), já cadastrado (CPF) ou novo. Retorna (id, criado)."""
    existing = _referenced(job, ExternalReference.EntityType.PERSON, data["external_id"])
    if existing is None and data.get("cpf"):
        existing = persons_by_cpf([data["cpf"]]).get(data["cpf"])
        if existing is not None:
            _reference(job, ExternalReference.EntityType.PERSON, existing, data["external_id"])
    if existing is not None:
        return existing, False
    person_id = import_person(_person_data(data))
    _reference(job, ExternalReference.EntityType.PERSON, person_id, data["external_id"])
    return person_id, True


def _import_balance(job: ImportJob, row: ImportRow) -> dict[str, Any]:
    external_id = row.normalized["external_id"]
    if _referenced(job, ExternalReference.EntityType.RECEIVABLE, external_id):
        raise ConflictError("Título já importado deste sistema de origem.", code="import_already_imported")
    installment_id = balances.save(row.normalized)
    _reference(job, ExternalReference.EntityType.RECEIVABLE, installment_id, external_id)
    return {"installment_id": str(installment_id)}


def _import_row(job: ImportJob, row: ImportRow) -> dict[str, Any]:
    if job.kind == ImportJob.Kind.BALANCES:
        return _import_balance(job, row)
    if job.kind == ImportJob.Kind.ENROLLMENTS:
        # A matrícula em vigor no período barra a repetição; não precisa de ``ExternalReference``.
        return {"enrollment_id": str(enrollments.save(row.normalized, job.source_system, job.confirmed_by))}
    student = row.normalized["student"]
    if _referenced(job, ExternalReference.EntityType.STUDENT, student["external_id"]):
        raise ConflictError("Aluno já importado deste sistema de origem.", code="import_already_imported")
    person_id = (
        uuid.UUID(student["existing_person_id"])
        if student.get("existing_person_id")
        else import_person(_person_data(student))
    )
    student_id = import_student(person_id, uuid.UUID(student["unit_id"]))
    _reference(job, ExternalReference.EntityType.STUDENT, student_id, student["external_id"])
    guardians = []
    for data in row.normalized["guardians"]:
        guardian_id, created = _guardian_id(job, data)
        import_guardianship(
            student_id, guardian_id, relationship=data["relationship"], legal=data["legal"],
            financial=data["financial"],
        )  # fmt: skip
        guardians.append({"person_id": str(guardian_id), "created": created})
    return {"student_id": str(student_id), "person_id": str(person_id), "guardians": guardians}


def _error_message(exc: Exception) -> str:
    if isinstance(exc, DomainError):
        return exc.detail
    return "Erro inesperado ao gravar a linha."


def run_import(job_id: uuid.UUID) -> ImportJob:
    """Grava as linhas prontas, uma transação por linha. Chamado pela tarefa ``run_import``."""
    job = get_job(job_id)
    if job.status != ImportJob.Status.IMPORTING:
        return job
    imported = failed = 0
    for row in ImportRow.objects.filter(job=job, status__in=READY).order_by("row_number"):
        try:
            with transaction.atomic():
                row.result = _import_row(job, row)
                row.status = ImportRow.Status.IMPORTED
                row.save(update_fields=["result", "status"])
            imported += 1
        except (DomainError, IntegrityError, KeyError, ValueError) as exc:
            row.status = ImportRow.Status.FAILED
            row.issues = [*row.issues, {"field": "", "severity": "error", "message": _error_message(exc)}]
            row.save(update_fields=["status", "issues"])
            failed += 1
    job.imported_rows = imported
    job.failed_rows = failed
    job.status = ImportJob.Status.COMPLETED
    job.completed_at = timezone.now()
    job.save(update_fields=["imported_rows", "failed_rows", "status", "completed_at", "updated_at"])
    _audit(AuditAction.UPDATE, job, {"status": {"from": "importing", "to": "completed"}})
    return job


def mark_failed(job_id: uuid.UUID) -> None:
    """Falha inesperada na tarefa: o lote fica ``failed`` (as linhas já gravadas permanecem)."""
    ImportJob.objects.filter(id=job_id, status=ImportJob.Status.IMPORTING).update(
        status=ImportJob.Status.FAILED, completed_at=timezone.now()
    )


# ------------------------------------------------------------------ Expurgo (RN-LGPD-001)


def _purge(job: ImportJob) -> None:
    ImportRow.objects.filter(job=job).update(raw={}, normalized={})
    job.purged_at = timezone.now()
    job.save(update_fields=["purged_at", "updated_at"])


def purge_expired() -> int:
    """Expurga o conteúdo das linhas após o prazo; lotes nunca confirmados também são cancelados."""
    limit = timezone.now() - timedelta(days=settings.IMPORTS_RETENTION_DAYS)
    count = 0
    stale = ImportJob.objects.filter(purged_at__isnull=True, created_at__lt=limit)
    for job in stale.filter(status=ImportJob.Status.VALIDATED):
        job.status = ImportJob.Status.CANCELLED
        job.save(update_fields=["status", "updated_at"])
        _purge(job)
        count += 1
    for job in stale.filter(
        status__in=[ImportJob.Status.COMPLETED, ImportJob.Status.FAILED, ImportJob.Status.CANCELLED]
    ):
        _purge(job)
        count += 1
    return count
