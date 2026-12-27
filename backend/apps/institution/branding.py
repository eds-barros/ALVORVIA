"""Logotipo da escola (HU-PLT-004): um documento do próprio tenant, público como o nome e a cor.

Só JPEG, PNG e WEBP: um SVG pode levar código. Aparece depois da varredura antimalware; enquanto ela não termina, vale
o anterior.
"""

from __future__ import annotations

import uuid

from apps.core.data_classification import DataClass
from apps.core.exceptions import DomainError, NotFoundError
from apps.documents.interfaces import (
    DocumentVersion,
    UploadedFile,
    add_version,
    create_document,
    delete_document,
    find_document,
    read_document,
    versions_of,
)

OWNER, CATEGORY = "institution.branding", "logo"
MAX_LOGO_BYTES = 1024 * 1024


def current_logo(tenant_id: uuid.UUID) -> DocumentVersion | None:
    """Versão mais recente já liberada pela varredura."""
    document = find_document(OWNER, tenant_id, CATEGORY)
    if document is None:
        return None
    clean = DocumentVersion.ScanStatus.CLEAN
    return next((v for v in versions_of(document.id) if v.scan_status == clean), None)


def save_logo(tenant_id: uuid.UUID, upload: UploadedFile) -> bool:
    """Grava o logotipo. Devolve se já pode ser exibido (``False``: ainda em verificação)."""
    if len(upload.data) > MAX_LOGO_BYTES:
        message = "O logotipo passa do limite de 1 MB."
        raise DomainError(message, code="file_too_large", errors={"file": [message]})
    document = find_document(OWNER, tenant_id, CATEGORY)
    if document is None:
        document = create_document(
            owner_type=OWNER, owner_id=tenant_id, category=CATEGORY, title="Logotipo da escola", upload=upload,
            data_class=DataClass.NON_PERSONAL, images_only=True,
        )  # fmt: skip
        version = document.current_version
    else:
        version = add_version(document.id, upload, images_only=True)
    return version is not None and version.scan_status == DocumentVersion.ScanStatus.CLEAN


def delete_logo(tenant_id: uuid.UUID, *, actor_id: uuid.UUID | None) -> None:
    document = find_document(OWNER, tenant_id, CATEGORY)
    if document is None:
        raise NotFoundError("A escola não tem logotipo.", code="logo_not_found")
    delete_document(document.id, actor_id=actor_id)


def logo_file(tenant_id: uuid.UUID) -> tuple[bytes, str]:
    version = current_logo(tenant_id)
    if version is None:
        raise NotFoundError("A escola não tem logotipo.", code="logo_not_found")
    return read_document(version.document_id, version=version.version), version.content_type
