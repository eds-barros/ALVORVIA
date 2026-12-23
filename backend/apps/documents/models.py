"""Documentos armazenados no S3, com versões imutáveis (ADR-0012, docs/dados/modulos/documents.md).

``DocumentTemplate`` guarda os modelos de texto versionados dos documentos emitidos (C4.2: contrato).
"""

from __future__ import annotations

from typing import ClassVar

from django.db import models

from apps.core.data_classification import DataClass
from apps.core.models.base import BaseModel, SoftDeleteModel


class Document(SoftDeleteModel):
    """Documento lógico, com histórico de versões. O módulo dono decide quem acessa."""

    owner_type = models.CharField(max_length=120, db_comment="app_label.Model do dono")
    owner_id = models.UUIDField(db_comment="Identificador do registro dono")
    category = models.CharField(max_length=40, db_comment="Ex.: person_document, photo")
    data_class = models.CharField(
        max_length=15, choices=DataClass.choices, default=DataClass.PERSONAL, db_comment="Classe LGPD do conteúdo"
    )
    title = models.CharField(max_length=200, db_comment="Título exibido")
    current_version = models.ForeignKey(
        "DocumentVersion",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        db_comment="Versão vigente",
    )

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "owner_type": DataClass.NON_PERSONAL,
        "owner_id": DataClass.PERSONAL,
        "category": DataClass.NON_PERSONAL,
        "data_class": DataClass.NON_PERSONAL,
        "title": DataClass.PERSONAL,
        "current_version": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "documents_document"
        db_table_comment = "Documentos (arquivos versionados)"
        indexes = [models.Index(fields=["owner_type", "owner_id"], name="document_owner_idx")]


class DocumentVersion(BaseModel):
    """Versão imutável de um documento (HU-CAD-006: a anterior fica no histórico)."""

    class ScanStatus(models.TextChoices):
        PENDING = "pending", "Pendente"
        CLEAN = "clean", "Liberado"
        INFECTED = "infected", "Bloqueado"

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="versions", db_comment="Documento")
    version = models.PositiveIntegerField(db_comment="Número da versão")
    storage_key = models.CharField(
        max_length=400, unique=True, db_comment="tenants/<tenant>/<categoria>/<uuid> no bucket"
    )
    original_filename = models.CharField(max_length=255, db_comment="Nome do arquivo enviado")
    content_type = models.CharField(max_length=100, db_comment="Tipo detectado pelo conteúdo")
    size_bytes = models.PositiveBigIntegerField(db_comment="Tamanho em bytes")
    sha256 = models.CharField(max_length=64, db_comment="Hash do conteúdo")
    scan_status = models.CharField(
        max_length=10, choices=ScanStatus.choices, default=ScanStatus.PENDING, db_comment="Antimalware"
    )

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "document": DataClass.PERSONAL,
        "version": DataClass.NON_PERSONAL,
        "storage_key": DataClass.NON_PERSONAL,
        "original_filename": DataClass.PERSONAL,
        "content_type": DataClass.NON_PERSONAL,
        "size_bytes": DataClass.NON_PERSONAL,
        "sha256": DataClass.NON_PERSONAL,
        "scan_status": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "documents_document_version"
        db_table_comment = "Versões dos documentos"
        constraints = [models.UniqueConstraint(fields=["document", "version"], name="document_version_uniq")]


class DocumentTemplate(BaseModel):
    """Modelo de texto versionado. Publicar cria uma versão nova; as anteriores não mudam."""

    code = models.CharField(max_length=60, db_comment="Identificador do modelo, ex.: enrollment_contract")
    version = models.PositiveIntegerField(db_comment="Número da versão")
    title = models.CharField(max_length=150, db_comment="Título impresso no documento")
    body = models.TextField(db_comment="Texto com campos {{nome_do_campo}}")
    is_active = models.BooleanField(default=False, db_comment="Versão em uso")
    published_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que publicou")

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "code": DataClass.NON_PERSONAL,
        "version": DataClass.NON_PERSONAL,
        "title": DataClass.NON_PERSONAL,
        "body": DataClass.NON_PERSONAL,
        "is_active": DataClass.NON_PERSONAL,
        "published_by": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "documents_document_template"
        db_table_comment = "Modelos versionados de documentos emitidos"
        constraints = [
            models.UniqueConstraint(fields=["code", "version"], name="template_code_version_uniq"),
            models.UniqueConstraint(fields=["code"], condition=models.Q(is_active=True), name="template_one_active"),
        ]
