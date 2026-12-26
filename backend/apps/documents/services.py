"""Upload, versões, varredura e download de documentos (ADR-0012, HU-CAD-006).

O tipo do arquivo é detectado pelo conteúdo (assinatura inicial), nunca pela extensão ou pelo
``Content-Type`` do cliente. Só PDF, JPEG, PNG e WEBP são aceitos; executáveis e demais tipos são
recusados. O download só é liberado depois da varredura antimalware (``scan_status=clean``).
"""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.data_classification import DataClass
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.documents.models import Document, DocumentTemplate, DocumentVersion
from apps.documents.storage import get_storage

IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
_FILENAME = re.compile(r"[^\w.\- ]+", re.UNICODE)
MIN_SIGNATURE = 12


def detect_content_type(head: bytes) -> str | None:
    """Tipo pelo conteúdo (magic bytes); ``None`` se não for um tipo aceito."""
    if head.startswith(b"%PDF-"):
        return "application/pdf"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(head) >= MIN_SIGNATURE and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def _clean_filename(name: str) -> str:
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    return (_FILENAME.sub("_", base).strip(" .") or "arquivo")[:200]


@dataclass(frozen=True, slots=True)
class UploadedFile:
    filename: str
    data: bytes


def _validate(upload: UploadedFile, *, images_only: bool) -> str:
    size = len(upload.data)
    if size == 0:
        raise DomainError("O arquivo está vazio.", code="file_empty", errors={"file": ["Arquivo vazio."]})
    if size > settings.DOCUMENTS_MAX_BYTES:
        limit = settings.DOCUMENTS_MAX_BYTES // (1024 * 1024)
        raise DomainError(
            f"O arquivo passa do limite de {limit} MB.",
            code="file_too_large",
            errors={"file": ["Arquivo grande demais."]},
        )
    content_type = detect_content_type(upload.data[:16])
    if content_type is None or (images_only and content_type not in IMAGE_TYPES):
        allowed = "JPEG, PNG ou WEBP" if images_only else "PDF, JPEG, PNG ou WEBP"
        raise DomainError(
            f"Tipo de arquivo não permitido. Envie {allowed}.",
            code="file_type_not_allowed",
            errors={"file": ["Tipo não permitido."]},
        )
    return content_type


def _tenant_prefix() -> str:
    tenant = getattr(connection, "tenant", None)
    return str(getattr(tenant, "id", None) or getattr(connection, "schema_name", "public"))


def _store(document: Document, upload: UploadedFile, content_type: str, number: int) -> DocumentVersion:
    key = f"tenants/{_tenant_prefix()}/{document.category}/{uuid.uuid4()}"
    get_storage().put(key, upload.data, content_type)
    version = DocumentVersion.objects.create(
        document=document,
        version=number,
        storage_key=key,
        original_filename=_clean_filename(upload.filename),
        content_type=content_type,
        size_bytes=len(upload.data),
        sha256=hashlib.sha256(upload.data).hexdigest(),
    )
    Document.objects.filter(id=document.id).update(current_version=version, updated_at=timezone.now())
    document.current_version = version
    if settings.DOCUMENTS_SCAN_INLINE:
        version.scan_status = refresh_scan(version.id)
    else:
        transaction.on_commit(lambda: _schedule_scan(version.id))
    return version


def _schedule_scan(version_id: uuid.UUID) -> None:
    from apps.documents.tasks import scan_version

    scan_version.apply_async(args=[str(version_id)], countdown=10)


@transaction.atomic
def create_document(
    *,
    owner_type: str,
    owner_id: uuid.UUID,
    category: str,
    title: str,
    upload: UploadedFile,
    data_class: str = DataClass.PERSONAL,
    images_only: bool = False,
    generated_type: str = "",
) -> Document:
    """``generated_type``: tipo de um arquivo gerado pelo próprio sistema, fora da lista aceita nos envios."""
    content_type = generated_type or _validate(upload, images_only=images_only)
    document: Document = Document.objects.create(
        owner_type=owner_type, owner_id=owner_id, category=category, title=title[:200], data_class=data_class
    )
    _store(document, upload, content_type, 1)
    record(
        AuditAction.CREATE,
        entity_type=Document._meta.label,
        entity_id=document.id,
        changes={"version": {"from": None, "to": 1}, "category": {"from": None, "to": category}},
    )
    return document


@transaction.atomic
def add_version(document_id: uuid.UUID, upload: UploadedFile, *, images_only: bool = False) -> DocumentVersion:
    """Nova versão; as anteriores ficam preservadas no histórico (HU-CAD-006)."""
    document = Document.objects.select_for_update().filter(id=document_id).first()
    if document is None:
        raise NotFoundError("Documento não encontrado.", code="document_not_found")
    content_type = _validate(upload, images_only=images_only)
    last = document.versions.order_by("-version").values_list("version", flat=True).first() or 0
    version = _store(document, upload, content_type, last + 1)
    record(
        AuditAction.UPDATE,
        entity_type=Document._meta.label,
        entity_id=document.id,
        changes={"version": {"from": last, "to": last + 1}},
    )
    return version


def refresh_scan(version_id: uuid.UUID) -> str:
    """Consulta o resultado da varredura e atualiza a versão; devolve o status."""
    version = DocumentVersion.objects.filter(id=version_id).first()
    if version is None or version.scan_status != DocumentVersion.ScanStatus.PENDING:
        return version.scan_status if version else "missing"
    verdict = get_storage().scan_verdict(version.storage_key)
    if verdict is not None:
        DocumentVersion.objects.filter(id=version.id).update(scan_status=verdict, updated_at=timezone.now())
        return verdict
    return DocumentVersion.ScanStatus.PENDING


@dataclass(frozen=True, slots=True)
class Download:
    url: str
    expires_in: int
    filename: str


def download_url(document_id: uuid.UUID, *, version_id: uuid.UUID | None = None, reason: str = "") -> Download:
    """URL temporária da versão (vigente por padrão). Documento sensível: a consulta é auditada."""
    from apps.documents.storage import DOWNLOAD_TTL_SECONDS

    document = Document.objects.select_related("current_version").filter(id=document_id).first()
    if document is None:
        raise NotFoundError("Documento não encontrado.", code="document_not_found")
    version = document.versions.filter(id=version_id).first() if version_id is not None else document.current_version
    if version is None:
        raise NotFoundError("Versão não encontrada.", code="document_version_not_found")
    if version.scan_status == DocumentVersion.ScanStatus.PENDING:
        refresh_scan(version.id)
        version.refresh_from_db()
    if version.scan_status == DocumentVersion.ScanStatus.INFECTED:
        raise ConflictError("O arquivo foi bloqueado pela verificação antimalware.", code="document_infected")
    if version.scan_status != DocumentVersion.ScanStatus.CLEAN:
        raise ConflictError("O arquivo ainda está em verificação. Tente em instantes.", code="document_scan_pending")
    if document.data_class in (DataClass.SENSITIVE, DataClass.RESTRICTED):
        record(
            AuditAction.VIEW_SENSITIVE,
            entity_type=Document._meta.label,
            entity_id=document.id,
            fields_viewed=[f"version.{version.version}"],
            reason=reason.strip(),
        )
    url = get_storage().download_url(version.storage_key, version.original_filename, version.content_type)
    return Download(url=url, expires_in=DOWNLOAD_TTL_SECONDS, filename=version.original_filename)


def delete_document(document_id: uuid.UUID, *, actor_id: uuid.UUID | None) -> None:
    """Exclusão lógica; os arquivos seguem no bucket versionado até a política de retenção (AV-09)."""
    updated = Document.objects.filter(id=document_id).update(
        deleted_at=timezone.now(), deleted_by=actor_id, updated_at=timezone.now()
    )
    if not updated:
        raise NotFoundError("Documento não encontrado.", code="document_not_found")
    record(AuditAction.DELETE, entity_type=Document._meta.label, entity_id=document_id)


@transaction.atomic
def purge_document(document_id: uuid.UUID) -> None:
    """Elimina os arquivos do armazenamento após o commit (RN-LGPD-004). O registro fica, sem o título e o nome."""
    document = Document.all_objects.select_for_update().filter(id=document_id).first()
    if document is None:
        return
    versions = DocumentVersion.objects.filter(document=document)
    keys = list(versions.values_list("storage_key", flat=True))
    now = timezone.now()
    versions.update(original_filename="eliminado", updated_at=now)
    document.title, document.deleted_at = "Arquivo eliminado", document.deleted_at or now
    document.save(update_fields=["title", "deleted_at", "updated_at"])
    record(AuditAction.DELETE, entity_type=Document._meta.label, entity_id=document_id, reason="Eliminação do arquivo")

    def remove() -> None:
        storage = get_storage()
        for key in keys:
            storage.delete(key)

    transaction.on_commit(remove)


@transaction.atomic
def transfer_document(
    document_id: uuid.UUID, *, owner_type: str, owner_id: uuid.UUID, category: str, title: str, data_class: str
) -> None:
    """Passa o documento a outro dono, com as versões e o resultado da varredura preservados."""
    updated = Document.objects.filter(id=document_id).update(
        owner_type=owner_type, owner_id=owner_id, category=category, title=title[:200], data_class=data_class,
        updated_at=timezone.now(),
    )  # fmt: skip
    if not updated:
        raise NotFoundError("Documento não encontrado.", code="document_not_found")
    record(
        AuditAction.UPDATE,
        entity_type=Document._meta.label,
        entity_id=document_id,
        changes={"owner_type": {"from": None, "to": owner_type}},
    )


def read_document(document_id: uuid.UUID, *, version: int) -> bytes:
    """Conteúdo de uma versão, para envio a um provedor externo pelo módulo dono."""
    row = DocumentVersion.objects.filter(document_id=document_id, version=version).first()
    if row is None:
        raise NotFoundError("Versão não encontrada.", code="document_version_not_found")
    return get_storage().read(row.storage_key)


def active_template(code: str) -> DocumentTemplate | None:
    template: DocumentTemplate | None = DocumentTemplate.objects.filter(code=code, is_active=True).first()
    return template


@transaction.atomic
def publish_template(code: str, *, title: str, body: str, actor_id: uuid.UUID | None) -> DocumentTemplate:
    """Publica uma nova versão do modelo e aposenta a anterior."""
    versions = list(DocumentTemplate.objects.select_for_update().filter(code=code).order_by("-version"))
    last = versions[0].version if versions else 0
    DocumentTemplate.objects.filter(code=code, is_active=True).update(is_active=False, updated_at=timezone.now())
    template: DocumentTemplate = DocumentTemplate.objects.create(
        code=code, version=last + 1, title=title, body=body, is_active=True, published_by=actor_id
    )
    record(
        AuditAction.CREATE,
        entity_type=DocumentTemplate._meta.label,
        entity_id=template.id,
        changes={"code": {"from": None, "to": code}, "version": {"from": last or None, "to": last + 1}},
    )
    return template
