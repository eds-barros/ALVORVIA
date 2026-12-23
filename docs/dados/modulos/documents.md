# Módulo `documents` — Arquivos, versões e modelos

Schema: **tenant**. Requisitos: RF-CAD-011, RF-MAT-006, RF-ACA-009, RF-ACA-015. Decisão: [ADR-0012](../../adr/0012-armazenamento-arquivos-s3.md). No ciclo 1, atende aos documentos e fotos de pessoas; GED completo no R2 (`secretariat`).

## ER

```mermaid
erDiagram
    DOCUMENT ||--o{ DOCUMENT_VERSION : versões
    DOCUMENT ||--o| DOCUMENT_VERSION : "versão atual"
    DOCUMENT_TEMPLATE
    DOCUMENT { uuid id PK
        string owner_type
        uuid owner_id
        string category
        string data_class
        uuid current_version_id FK }
    DOCUMENT_VERSION { uuid id PK
        uuid document_id FK
        int version
        string storage_key UK
        string content_type
        bigint size_bytes
        string sha256
        string scan_status }
    DOCUMENT_TEMPLATE { uuid id PK
        string code
        int version
        string kind
        text body_html
        bool is_active }
```

## Justificativas

- **Dono genérico** (`owner_type` + `owner_id`) sem FK: `documents` é serviço de suporte usado por vários módulos; o módulo dono guarda `document_id` e decide a autorização (via política própria), e `documents` aplica a classe de dado para auditoria.
- `data_class` no documento define auditoria de download (ex.: laudo → `sensitive`).
- Versões imutáveis; nova versão atualiza `current_version` (HU-CAD-006). `sha256` permite verificar integridade e deduplicar.
- `scan_status` (`pending`, `clean`, `infected`): o arquivo só é liberado para download quando `clean`.
- `DocumentTemplate`: modelo versionado, para reproduzir documentos emitidos. Implementado na C4.2 em texto simples com reportlab, e não em HTML com WeasyPrint ([ADR-0033](../../adr/0033-contrato-por-modelo-e-assinatura-assincrona.md)).

## Desvios no C1C.3

- `DocumentTemplate` não foi criado: entra com a emissão de documentos.
- O documento da pessoa (tipo, número, validade, conferência) fica em `people.PersonDocument`, que guarda `document_id`.
- O upload passa pela API ([ADR-0029](../../adr/0029-upload-pelo-backend-e-download-pre-assinado.md)).

## Desvios na C4.2

- `DocumentTemplate` tem `code`, `version`, `title`, `body`, `is_active` e `published_by`. Não tem `kind` nem `unit`: há um modelo em uso por código, para toda a instituição.
- O código abaixo é o desenho original; o vigente está no [dicionário](../dicionario/documents.md).

## Código

```python
# apps/documents/models.py
"""Documentos armazenados em S3 e modelos de documentos (ADR-0012)."""
from __future__ import annotations

from django.db import models
from django.db.models import Q

from apps.core.data_classification import DataClass
from apps.core.models.base import BaseModel, SoftDeleteModel


class Document(SoftDeleteModel):
    """Documento lógico, com histórico de versões."""

    owner_type = models.CharField(max_length=120, db_comment="app_label.Model do dono")
    owner_id = models.UUIDField()
    category = models.CharField(max_length=40, db_comment="Ex.: person_document, photo, contract, report_card")
    data_class = models.CharField(max_length=15, choices=DataClass.choices, default=DataClass.PERSONAL)
    title = models.CharField(max_length=200)
    current_version = models.ForeignKey("DocumentVersion", on_delete=models.PROTECT, null=True, blank=True,
                                        related_name="+")

    class Meta:
        db_table = "documents_document"
        indexes = [models.Index(fields=["owner_type", "owner_id"], name="document_owner_idx")]


class DocumentVersion(BaseModel):
    """Versão imutável de um documento armazenada no S3."""

    class ScanStatus(models.TextChoices):
        PENDING = "pending", "Pendente"
        CLEAN = "clean", "Limpo"
        INFECTED = "infected", "Infectado"

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=400, unique=True, db_comment="tenants/<tenant_id>/<categoria>/<uuid>")
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    scan_status = models.CharField(max_length=10, choices=ScanStatus.choices, default=ScanStatus.PENDING)

    class Meta:
        db_table = "documents_document_version"
        constraints = [models.UniqueConstraint(fields=["document", "version"], name="document_version_uniq")]


class DocumentTemplate(BaseModel):
    """Modelo versionado para geração de PDF."""

    class Kind(models.TextChoices):
        CONTRACT = "contract", "Contrato"
        REPORT_CARD = "report_card", "Boletim"
        TRANSCRIPT = "transcript", "Histórico"
        DECLARATION = "declaration", "Declaração"
        OTHER = "other", "Outro"

    code = models.SlugField(max_length=60)
    kind = models.CharField(max_length=15, choices=Kind.choices)
    version = models.PositiveIntegerField()
    title = models.CharField(max_length=150)
    body_html = models.TextField()
    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    is_active = models.BooleanField(default=False)

    class Meta:
        db_table = "documents_document_template"
        constraints = [
            models.UniqueConstraint(fields=["code", "version"], name="template_code_version_uniq"),
            models.UniqueConstraint(fields=["code", "unit"], condition=Q(is_active=True), nulls_distinct=False,
                                    name="template_one_active"),
        ]
```
