"""Contrato público do módulo documents. O módulo dono autoriza; este módulo armazena e audita."""

from __future__ import annotations

import uuid

from apps.documents.models import Document, DocumentVersion
from apps.documents.services import (
    Download,
    UploadedFile,
    add_version,
    create_document,
    delete_document,
    download_url,
)


def document_owned_by(document_id: uuid.UUID, owner_type: str, owner_id: uuid.UUID) -> bool:
    """O documento existe e pertence ao dono informado?"""
    return Document.objects.filter(id=document_id, owner_type=owner_type, owner_id=owner_id).exists()


def document_exists(document_id: uuid.UUID) -> bool:
    return Document.objects.filter(id=document_id).exists()


def versions_of(document_id: uuid.UUID) -> list[DocumentVersion]:
    """Histórico de versões, da mais recente para a mais antiga."""
    return list(DocumentVersion.objects.filter(document_id=document_id).order_by("-version"))


def current_versions(document_ids: list[uuid.UUID]) -> dict[uuid.UUID, DocumentVersion]:
    docs = Document.objects.filter(id__in=document_ids).select_related("current_version")
    return {d.id: d.current_version for d in docs if d.current_version is not None}


__all__ = [
    "Document",
    "DocumentVersion",
    "Download",
    "UploadedFile",
    "add_version",
    "create_document",
    "current_versions",
    "delete_document",
    "document_exists",
    "document_owned_by",
    "download_url",
    "versions_of",
]
