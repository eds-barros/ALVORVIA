<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `privacy`

Schema: **tenant** · App: `apps.privacy`

## `privacy_consent` — Consent

Consentimentos dados e revogados

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `term` | `term_id` | FK → privacy.ConsentTerm | não | não | — | Pessoal | não | Termo |
| `subject_person_id` | `subject_person_id` | UUIDField | não | não | — | Pessoal | não | people.Person titular |
| `granted_by_person_id` | `granted_by_person_id` | UUIDField | não | não | — | Pessoal | não | people.Person que aceitou: o titular ou o responsável legal |
| `granted_at` | `granted_at` | DateTimeField | não | não | — | Pessoal | não | Aceite |
| `revoked_at` | `revoked_at` | DateTimeField | sim | não | — | Pessoal | não | Revogação |
| `revoked_by_user_id` | `revoked_by_user_id` | UUIDField | sim | não | — | Não pessoal | não | identity.User que revogou |
| `revoke_reason` | `revoke_reason` | CharField(300) | não | não | — | Pessoal | não | Motivo, na revogação feita pela escola |
| `evidence` | `evidence` | JSONField | não | não | `dict()` | Pessoal restrito | não | Canal, IP, navegador e hash do texto aceito |

**Restrições e índices**

- Restrição `consent_one_active` (UniqueConstraint): term, subject_person_id — condição: `(AND: ('revoked_at__isnull', True))`

## `privacy_consent_term` — ConsentTerm

Termos de consentimento, por finalidade e versão

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `purpose` | `purpose` | CharField(80) | não | não | — | Não pessoal | não | Finalidade, ex.: Uso de imagem |
| `version` | `version` | PositiveIntegerField | não | não | — | Não pessoal | não | Número da versão |
| `body` | `body` | TextField | não | não | — | Não pessoal | não | Texto apresentado ao titular ou ao responsável legal |
| `published_at` | `published_at` | DateTimeField | não | não | — | Não pessoal | não | Publicação |
| `published_by` | `published_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que publicou |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Versão oferecida no portal |

**Restrições e índices**

- Restrição `consent_term_version_uniq` (UniqueConstraint): purpose, version
- Restrição `consent_term_one_active` (UniqueConstraint): purpose — condição: `(AND: ('is_active', True))`

## `privacy_data_subject_request` — DataSubjectRequest

Pedidos dos titulares

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `protocol` | `protocol` | CharField(16) | não | sim | — | Pessoal | não | Protocolo informado ao titular |
| `subject_person_id` | `subject_person_id` | UUIDField | não | não | — | Pessoal | não | people.Person titular |
| `requester_person_id` | `requester_person_id` | UUIDField | sim | não | — | Pessoal | não | people.Person que pediu no portal: o titular ou o responsável legal |
| `requester_user_id` | `requester_user_id` | UUIDField | sim | não | — | Pessoal | não | identity.User que acompanha o pedido no portal |
| `channel` | `channel` | CharField(10) | não | não | — | Não pessoal | não | Por onde o pedido chegou |
| `kind` | `kind` | CharField(12) | não | não | — | Pessoal | não | Tipo de pedido |
| `status` | `status` | CharField(12) | não | não | `DataSubjectRequest.Status.OPEN` | Pessoal | não | Situação |
| `details` | `details` | TextField | não | não | — | Pessoal restrito | não | O que foi pedido, nas palavras do titular ou da escola |
| `due_date` | `due_date` | DateField | não | não | — | Pessoal | não | Prazo de resposta (privacy.request_days) |
| `resolution` | `resolution` | TextField | não | não | — | Pessoal restrito | não | Resposta ao titular |
| `closed_at` | `closed_at` | DateTimeField | sim | não | — | Pessoal | não | Resposta ou recusa |
| `closed_by` | `closed_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que respondeu |
| `result_document_id` | `result_document_id` | UUIDField | sim | não | — | Pessoal | não | documents.Document: relatório em PDF |
| `data_document_id` | `data_document_id` | UUIDField | sim | não | — | Pessoal | não | documents.Document: dados em JSON |
| `result_expires_at` | `result_expires_at` | DateTimeField | sim | não | — | Não pessoal | não | Eliminação dos arquivos |
| `erased_at` | `erased_at` | DateTimeField | sim | não | — | Pessoal | não | Eliminação dos dados aprovada e feita |
| `erasure_summary` | `erasure_summary` | JSONField | não | não | `dict()` | Pessoal | não | O que foi eliminado e o que foi mantido |

**Restrições e índices**

- Restrição `request_one_running_per_kind` (UniqueConstraint): subject_person_id, kind — condição: `(AND: ('status__in', ('open', 'in_progress')))`
- Índice `request_status_due_idx`: status, due_date

## `privacy_data_subject_request_event` — DataSubjectRequestEvent

Histórico imutável dos pedidos dos titulares

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `request` | `request_id` | FK → privacy.DataSubjectRequest | não | não | — | Pessoal | não | Pedido |
| `kind` | `kind` | CharField(15) | não | não | — | Não pessoal | não | Passo |
| `note` | `note` | TextField | não | não | — | Pessoal restrito | não | Observação interna |
| `actor_user_id` | `actor_user_id` | UUIDField | sim | não | — | Não pessoal | não | identity.User; nulo para o sistema |
