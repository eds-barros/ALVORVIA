"""Importação de cadastros e saldos legados (RF-IMP-001 a RF-IMP-004; ADR-0031, ADR-0043).

- ``ImportJob``: lote enviado. A planilha é lida e validada no envio; o arquivo não é guardado.
- ``ImportRow``: linha na área de staging, com o conteúdo original, os valores normalizados e os
  problemas encontrados. Nada é gravado nos cadastros antes da confirmação do lote.
- ``ExternalReference``: origem (sistema e identificador legado) de cada registro criado, o que
  torna a reimportação idempotente.
"""

from __future__ import annotations

from typing import ClassVar

from django.db import models

from apps.core.data_classification import DataClass
from apps.core.models import BaseModel


class ImportJob(BaseModel):
    """Lote de importação."""

    class Kind(models.TextChoices):
        STUDENTS = "students_guardians", "Alunos e responsáveis"
        BALANCES = "open_balances", "Saldos em aberto"
        ENROLLMENTS = "current_enrollments", "Matrículas em vigor"

    class Status(models.TextChoices):
        VALIDATED = "validated", "Validado"
        IMPORTING = "importing", "Importando"
        COMPLETED = "completed", "Concluído"
        FAILED = "failed", "Falhou"
        CANCELLED = "cancelled", "Cancelado"

    kind = models.CharField(max_length=30, choices=Kind.choices, default=Kind.STUDENTS)
    source_system = models.CharField(max_length=60, db_comment="Sistema de origem informado no envio")
    file_name = models.CharField(max_length=200)
    file_sha256 = models.CharField(max_length=64, db_comment="Hash do arquivo enviado (o arquivo não é guardado)")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.VALIDATED)
    total_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    warning_rows = models.PositiveIntegerField(default=0)
    invalid_rows = models.PositiveIntegerField(default=0)
    imported_rows = models.PositiveIntegerField(default=0)
    failed_rows = models.PositiveIntegerField(default=0)
    confirmed_by = models.UUIDField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    purged_at = models.DateTimeField(null=True, blank=True, db_comment="Expurgo do conteúdo das linhas")

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "kind": DataClass.NON_PERSONAL,
        "source_system": DataClass.NON_PERSONAL,
        "file_name": DataClass.PERSONAL,
        "file_sha256": DataClass.NON_PERSONAL,
        "status": DataClass.NON_PERSONAL,
        "total_rows": DataClass.NON_PERSONAL,
        "valid_rows": DataClass.NON_PERSONAL,
        "warning_rows": DataClass.NON_PERSONAL,
        "invalid_rows": DataClass.NON_PERSONAL,
        "imported_rows": DataClass.NON_PERSONAL,
        "failed_rows": DataClass.NON_PERSONAL,
        "confirmed_by": DataClass.PERSONAL,
        "confirmed_at": DataClass.NON_PERSONAL,
        "completed_at": DataClass.NON_PERSONAL,
        "purged_at": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "imports_job"
        db_table_comment = "Lotes de importação de cadastros legados"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.file_name} ({self.status})"


class ImportRow(models.Model):
    """Linha da planilha na área de staging."""

    class Status(models.TextChoices):
        VALID = "valid", "Válida"
        WARNING = "warning", "Com aviso"
        INVALID = "invalid", "Rejeitada"
        IMPORTED = "imported", "Importada"
        FAILED = "failed", "Falhou na gravação"

    id = models.BigAutoField(primary_key=True)
    job = models.ForeignKey(ImportJob, on_delete=models.CASCADE, related_name="rows")
    row_number = models.PositiveIntegerField(db_comment="Linha na planilha (o cabeçalho é a linha 1)")
    raw = models.JSONField(default=dict, db_comment="Conteúdo original; expurgado após o prazo de guarda")
    normalized = models.JSONField(default=dict, db_comment="Valores limpos; expurgados com o conteúdo original")
    issues = models.JSONField(default=list, db_comment="Problemas: campo, gravidade e mensagem (sem dado pessoal)")
    status = models.CharField(max_length=10, choices=Status.choices)
    result = models.JSONField(default=dict, db_comment="Ids criados ou reaproveitados na gravação")

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "job": DataClass.NON_PERSONAL,
        "row_number": DataClass.NON_PERSONAL,
        "raw": DataClass.RESTRICTED,
        "normalized": DataClass.RESTRICTED,
        "issues": DataClass.NON_PERSONAL,
        "status": DataClass.NON_PERSONAL,
        "result": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "imports_row"
        db_table_comment = "Linhas dos lotes de importação (área de staging)"
        ordering = ["row_number"]
        constraints = [models.UniqueConstraint(fields=["job", "row_number"], name="import_row_uniq")]
        indexes = [models.Index(fields=["job", "status"], name="import_row_status_idx")]

    def __str__(self) -> str:
        return f"{self.job_id}:{self.row_number}"


class ExternalReference(BaseModel):
    """Origem de um registro importado (RF-IMP-004)."""

    class EntityType(models.TextChoices):
        STUDENT = "student", "Aluno"
        PERSON = "person", "Pessoa (responsável)"
        RECEIVABLE = "receivable", "Saldo em aberto"

    source_system = models.CharField(max_length=60)
    entity_type = models.CharField(max_length=10, choices=EntityType.choices)
    entity_id = models.UUIDField()
    external_id = models.CharField(max_length=80, db_comment="Identificador no sistema de origem")
    job = models.ForeignKey(ImportJob, on_delete=models.SET_NULL, null=True, blank=True, related_name="references")

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "source_system": DataClass.NON_PERSONAL,
        "entity_type": DataClass.NON_PERSONAL,
        "entity_id": DataClass.PERSONAL,
        "external_id": DataClass.PERSONAL,
        "job": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "imports_external_reference"
        db_table_comment = "Origem dos registros importados (sistema e identificador legado)"
        constraints = [
            models.UniqueConstraint(
                fields=["source_system", "entity_type", "external_id"], name="external_reference_uniq"
            )
        ]
        indexes = [models.Index(fields=["entity_type", "entity_id"], name="external_reference_entity_idx")]

    def __str__(self) -> str:
        return f"{self.source_system}:{self.entity_type}:{self.external_id}"
