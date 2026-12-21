<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `imports`

Schema: **tenant** · App: `apps.imports`

## `imports_external_reference` — ExternalReference

Origem dos registros importados (sistema e identificador legado)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `source_system` | `source_system` | CharField(60) | não | não | — | Não pessoal | não | — |
| `entity_type` | `entity_type` | CharField(10) | não | não | — | Não pessoal | não | — |
| `entity_id` | `entity_id` | UUIDField | não | não | — | Pessoal | não | — |
| `external_id` | `external_id` | CharField(80) | não | não | — | Pessoal | não | Identificador no sistema de origem |
| `job` | `job_id` | FK → imports.ImportJob | sim | não | — | Não pessoal | não | — |

**Restrições e índices**

- Restrição `external_reference_uniq` (UniqueConstraint): source_system, entity_type, external_id
- Índice `external_reference_entity_idx`: entity_type, entity_id

## `imports_job` — ImportJob

Lotes de importação de cadastros legados

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `kind` | `kind` | CharField(30) | não | não | `ImportJob.Kind.STUDENTS` | Não pessoal | não | — |
| `source_system` | `source_system` | CharField(60) | não | não | — | Não pessoal | não | Sistema de origem informado no envio |
| `file_name` | `file_name` | CharField(200) | não | não | — | Pessoal | não | — |
| `file_sha256` | `file_sha256` | CharField(64) | não | não | — | Não pessoal | não | Hash do arquivo enviado (o arquivo não é guardado) |
| `status` | `status` | CharField(12) | não | não | `ImportJob.Status.VALIDATED` | Não pessoal | não | — |
| `total_rows` | `total_rows` | PositiveIntegerField | não | não | `0` | Não pessoal | não | — |
| `valid_rows` | `valid_rows` | PositiveIntegerField | não | não | `0` | Não pessoal | não | — |
| `warning_rows` | `warning_rows` | PositiveIntegerField | não | não | `0` | Não pessoal | não | — |
| `invalid_rows` | `invalid_rows` | PositiveIntegerField | não | não | `0` | Não pessoal | não | — |
| `imported_rows` | `imported_rows` | PositiveIntegerField | não | não | `0` | Não pessoal | não | — |
| `failed_rows` | `failed_rows` | PositiveIntegerField | não | não | `0` | Não pessoal | não | — |
| `confirmed_by` | `confirmed_by` | UUIDField | sim | não | — | Pessoal | não | — |
| `confirmed_at` | `confirmed_at` | DateTimeField | sim | não | — | Não pessoal | não | — |
| `completed_at` | `completed_at` | DateTimeField | sim | não | — | Não pessoal | não | — |
| `purged_at` | `purged_at` | DateTimeField | sim | não | — | Não pessoal | não | Expurgo do conteúdo das linhas |

## `imports_row` — ImportRow

Linhas dos lotes de importação (área de staging)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | BigAutoField | não | sim | — | Não pessoal | não | — |
| `job` | `job_id` | FK → imports.ImportJob | não | não | — | Não pessoal | não | — |
| `row_number` | `row_number` | PositiveIntegerField | não | não | — | Não pessoal | não | Linha na planilha (o cabeçalho é a linha 1) |
| `raw` | `raw` | JSONField | não | não | `dict()` | Pessoal restrito | não | Conteúdo original; expurgado após o prazo de guarda |
| `normalized` | `normalized` | JSONField | não | não | `dict()` | Pessoal restrito | não | Valores limpos; expurgados com o conteúdo original |
| `issues` | `issues` | JSONField | não | não | `list()` | Não pessoal | não | Problemas: campo, gravidade e mensagem (sem dado pessoal) |
| `status` | `status` | CharField(10) | não | não | — | Não pessoal | não | — |
| `result` | `result` | JSONField | não | não | `dict()` | Pessoal | não | Ids criados ou reaproveitados na gravação |

**Restrições e índices**

- Restrição `import_row_uniq` (UniqueConstraint): job, row_number
- Índice `import_row_status_idx`: job, status
