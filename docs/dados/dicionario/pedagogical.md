<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `pedagogical`

Schema: **tenant** · App: `apps.pedagogical`

## `pedagogical_occurrence` — Occurrence

Ocorrências disciplinares

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `type` | `type_id` | FK → pedagogical.OccurrenceType | não | não | — | Pessoal | não | Tipo |
| `student_id` | `student_id` | UUIDField | não | não | — | Pessoal | não | people.Student |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit do aluno no registro |
| `class_group_id` | `class_group_id` | UUIDField | sim | não | — | Pessoal | não | curriculum.ClassGroup no registro |
| `occurred_on` | `occurred_on` | DateField | não | não | — | Pessoal | não | Data do fato |
| `occurred_at_time` | `occurred_at_time` | TimeField | sim | não | — | Pessoal | não | Hora do fato |
| `description` | `description` | TextField | não | não | — | Pessoal restrito | não | Relato interno; não vai ao portal |
| `status` | `status` | CharField(10) | não | não | `Occurrence.Status.OPEN` | Pessoal | não | Situação |
| `recorded_by` | `recorded_by` | UUIDField | não | não | — | Não pessoal | não | identity.User que registrou |
| `measure` | `measure` | CharField(16) | não | não | — | Pessoal | não | Medida adotada |
| `suspension_start` | `suspension_start` | DateField | sim | não | — | Pessoal | não | Primeiro dia da suspensão |
| `suspension_end` | `suspension_end` | DateField | sim | não | — | Pessoal | não | Último dia da suspensão |
| `family_message` | `family_message` | TextField | não | não | — | Pessoal restrito | não | Texto lido pela família no portal |
| `requires_acknowledgement` | `requires_acknowledgement` | BooleanField | não | não | `True` | Não pessoal | não | Pede ciência da família |
| `published_at` | `published_at` | DateTimeField | sim | não | — | Pessoal | não | Comunicação à família |
| `decided_by` | `decided_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que comunicou ou arquivou |
| `closed_reason` | `closed_reason` | CharField(500) | não | não | — | Pessoal restrito | não | Motivo do arquivamento ou cancelamento |
| `cancelled_by` | `cancelled_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que cancelou |

**Restrições e índices**

- Restrição `occurrence_suspension_period` (CheckConstraint):  — condição: `(OR: (NOT (AND: ('measure', 'suspension'))), (AND: ('suspension_end__gte', F(suspension_start)), ('suspension_start__isnull', False)))`
- Restrição `occurrence_published_complete` (CheckConstraint):  — condição: `(OR: (NOT (AND: ('status', 'published'))), (AND: ('published_at__isnull', False), (NOT (AND: ('measure', '')))))`
- Índice `occurrence_queue_idx`: unit_id, status, -occurred_on

## `pedagogical_occurrence_acknowledgement` — OccurrenceAcknowledgement

Ciência da família nas ocorrências

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `occurrence` | `occurrence_id` | FK → pedagogical.Occurrence | não | não | — | Pessoal | não | Ocorrência |
| `channel` | `channel` | CharField(10) | não | não | — | Não pessoal | não | Como foi dada |
| `person_name` | `person_name` | CharField(150) | não | não | — | Pessoal | não | Quem tomou ciência, no nome da época |
| `user_id` | `user_id` | UUIDField | sim | não | — | Pessoal | não | identity.User, quando pelo portal |
| `note` | `note` | CharField(500) | não | não | — | Pessoal | não | Como foi feita a ciência presencial |
| `recorded_by` | `recorded_by` | UUIDField | não | não | — | Não pessoal | não | identity.User que gravou |

**Restrições e índices**

- Restrição `occurrence_ack_once` (UniqueConstraint): occurrence, user_id — condição: `(AND: ('user_id__isnull', False))`

## `pedagogical_occurrence_type` — OccurrenceType

Tipos de ocorrência do regimento

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `name` | `name` | CharField(80) | não | não | — | Não pessoal | não | Nome do tipo, conforme o regimento |
| `severity` | `severity` | CharField(10) | não | não | — | Não pessoal | não | Gravidade |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Disponível para novos registros |

**Restrições e índices**

- Restrição `occurrence_type_name_uniq` (UniqueConstraint): Lower(F(name))
