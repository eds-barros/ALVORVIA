<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `documents`

Schema: **tenant** · App: `apps.documents`

## `documents_document` — Document

Documentos (arquivos versionados)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `owner_type` | `owner_type` | CharField(120) | não | não | — | Não pessoal | não | app_label.Model do dono |
| `owner_id` | `owner_id` | UUIDField | não | não | — | Pessoal | não | Identificador do registro dono |
| `category` | `category` | CharField(40) | não | não | — | Não pessoal | não | Ex.: person_document, photo |
| `data_class` | `data_class` | CharField(15) | não | não | `DataClass.PERSONAL` | Não pessoal | não | Classe LGPD do conteúdo |
| `title` | `title` | CharField(200) | não | não | — | Pessoal | não | Título exibido |
| `current_version` | `current_version_id` | FK → documents.DocumentVersion | sim | não | — | Pessoal | não | Versão vigente |

**Restrições e índices**

- Índice `document_owner_idx`: owner_type, owner_id

## `documents_document_template` — DocumentTemplate

Modelos versionados de documentos emitidos

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `code` | `code` | CharField(60) | não | não | — | Não pessoal | não | Identificador do modelo, ex.: enrollment_contract |
| `version` | `version` | PositiveIntegerField | não | não | — | Não pessoal | não | Número da versão |
| `title` | `title` | CharField(150) | não | não | — | Não pessoal | não | Título impresso no documento |
| `body` | `body` | TextField | não | não | — | Não pessoal | não | Texto com campos {{nome_do_campo}} |
| `is_active` | `is_active` | BooleanField | não | não | `False` | Não pessoal | não | Versão em uso |
| `published_by` | `published_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que publicou |

**Restrições e índices**

- Restrição `template_code_version_uniq` (UniqueConstraint): code, version
- Restrição `template_one_active` (UniqueConstraint): code — condição: `(AND: ('is_active', True))`

## `documents_document_version` — DocumentVersion

Versões dos documentos

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `document` | `document_id` | FK → documents.Document | não | não | — | Pessoal | não | Documento |
| `version` | `version` | PositiveIntegerField | não | não | — | Não pessoal | não | Número da versão |
| `storage_key` | `storage_key` | CharField(400) | não | sim | — | Não pessoal | não | tenants/<tenant>/<categoria>/<uuid> no bucket |
| `original_filename` | `original_filename` | CharField(255) | não | não | — | Pessoal | não | Nome do arquivo enviado |
| `content_type` | `content_type` | CharField(100) | não | não | — | Não pessoal | não | Tipo detectado pelo conteúdo |
| `size_bytes` | `size_bytes` | PositiveBigIntegerField | não | não | — | Não pessoal | não | Tamanho em bytes |
| `sha256` | `sha256` | CharField(64) | não | não | — | Não pessoal | não | Hash do conteúdo |
| `scan_status` | `scan_status` | CharField(10) | não | não | `DocumentVersion.ScanStatus.PENDING` | Não pessoal | não | Antimalware |

**Restrições e índices**

- Restrição `document_version_uniq` (UniqueConstraint): document, version
