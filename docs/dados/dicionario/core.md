<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `core`

Schema: **public e tenant** · App: `apps.core`

## `core_inbox_record` — InboxRecord

Eventos já processados por handler (idempotência)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | — |
| `event_id` | `event_id` | UUIDField | não | não | — | Não pessoal | não | — |
| `handler` | `handler` | CharField(200) | não | não | — | Não pessoal | não | Caminho do handler, ex.: finance.events.handlers.generate_installments |
| `processed_at` | `processed_at` | DateTimeField | não | não | — | Não pessoal | não | — |

**Restrições e índices**

- Restrição `inbox_event_handler_uniq` (UniqueConstraint): event_id, handler

## `core_integration_config` — IntegrationConfig

Integrações externas configuradas pelo tenant

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `kind` | `kind` | CharField(30) | não | não | — | Não pessoal | não | — |
| `provider` | `provider` | CharField(60) | não | não | — | Não pessoal | não | Identificador do adaptador, ex.: fake, gateway_x |
| `encrypted_credentials` | `encrypted_credentials` | EncryptedTextField | não | não | — | Não pessoal | sim | Credenciais em JSON, criptografadas (ADR-0013) |
| `settings` | `settings` | JSONField | não | não | `dict()` | Não pessoal | não | Configurações não secretas |
| `webhook_token` | `webhook_token` | CharField(64) | não | sim | — | Não pessoal | não | Token opaco usado na URL de webhook |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | — |
| `is_sandbox` | `is_sandbox` | BooleanField | não | não | `False` | Não pessoal | não | — |

**Restrições e índices**

- Restrição `integration_one_active_per_kind` (UniqueConstraint): kind — condição: `(AND: ('is_active', True))`

## `core_outbox_event` — OutboxEvent

Outbox transacional de eventos de domínio

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | — |
| `event_type` | `event_type` | CharField(120) | não | não | — | Não pessoal | não | Nome do evento, ex.: EnrollmentConfirmed |
| `version` | `version` | PositiveSmallIntegerField | não | não | `1` | Não pessoal | não | — |
| `aggregate_type` | `aggregate_type` | CharField(120) | não | não | — | Não pessoal | não | — |
| `aggregate_id` | `aggregate_id` | UUIDField | não | não | — | Não pessoal | não | — |
| `payload` | `payload` | JSONField | não | não | — | Não pessoal | não | Dados mínimos do evento, sem dados sensíveis |
| `actor_id` | `actor_id` | UUIDField | sim | não | — | Não pessoal | não | — |
| `correlation_id` | `correlation_id` | CharField(64) | não | não | — | Não pessoal | não | — |
| `occurred_at` | `occurred_at` | DateTimeField | não | não | — | Não pessoal | não | — |
| `status` | `status` | CharField(12) | não | não | `OutboxEvent.Status.PENDING` | Não pessoal | não | — |
| `attempts` | `attempts` | PositiveSmallIntegerField | não | não | `0` | Não pessoal | não | — |
| `last_error` | `last_error` | TextField | não | não | — | Não pessoal | não | — |
| `dispatched_at` | `dispatched_at` | DateTimeField | sim | não | — | Não pessoal | não | — |

**Restrições e índices**

- Restrição `outbox_status_valid` (CheckConstraint):  — condição: `(AND: ('status__in', ['pending', 'dispatched', 'failed']))`
- Índice `outbox_status_occurred_idx`: status, occurred_at — parcial: `(AND: ('status', 'pending'))`
- Índice `outbox_aggregate_idx`: aggregate_type, aggregate_id
