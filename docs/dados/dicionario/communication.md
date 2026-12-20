<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `communication`

Schema: **tenant** · App: `apps.communication`

## `communication_announcement` — Announcement

Comunicados institucionais segmentados

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `title` | `title` | CharField(160) | não | não | — | Não pessoal | não | — |
| `body` | `body` | TextField | não | não | — | Não pessoal | não | — |
| `status` | `status` | CharField(10) | não | não | `Announcement.Status.DRAFT` | Não pessoal | não | — |
| `unit_ids` | `unit_ids` | ArrayField | não | não | `list()` | Não pessoal | não | institution.Unit; vazio = todas as unidades |
| `role_codes` | `role_codes` | ArrayField | não | não | `list()` | Não pessoal | não | access.Role.code; vazio = todos |
| `class_group_ids` | `class_group_ids` | ArrayField | não | não | `list()` | Não pessoal | não | curriculum.ClassGroup; restringe aos docentes |
| `requires_ack` | `requires_ack` | BooleanField | não | não | `False` | Não pessoal | não | Exige confirmação de leitura |
| `send_email` | `send_email` | BooleanField | não | não | `True` | Não pessoal | não | Notificar por e-mail na publicação |
| `published_at` | `published_at` | DateTimeField | sim | não | — | Não pessoal | não | — |
| `published_by` | `published_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que publicou |
| `expires_on` | `expires_on` | DateField | sim | não | — | Não pessoal | não | Some da caixa de entrada após a data |
| `recipients_total` | `recipients_total` | PositiveIntegerField | não | não | `0` | Não pessoal | não | — |

**Restrições e índices**

- Índice `announcement_status_idx`: status, -published_at

## `communication_announcement_recipient` — AnnouncementRecipient

Destinatários dos comunicados e confirmações de leitura

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | BigAutoField | não | sim | — | Não pessoal | não | — |
| `announcement` | `announcement_id` | FK → communication.Announcement | não | não | — | Pessoal | não | — |
| `user_id` | `user_id` | UUIDField | não | não | — | Pessoal | não | identity.User |
| `delivered_at` | `delivered_at` | DateTimeField | não | não | — | Pessoal | não | — |
| `read_at` | `read_at` | DateTimeField | sim | não | — | Pessoal | não | — |
| `acknowledged_at` | `acknowledged_at` | DateTimeField | sim | não | — | Pessoal | não | — |

**Restrições e índices**

- Restrição `announcement_recipient_uniq` (UniqueConstraint): announcement, user_id
- Índice `ann_recipient_user_idx`: user_id, -delivered_at

## `communication_email_delivery` — EmailDelivery

Fila e histórico de e-mails de notificação

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `user_id` | `user_id` | UUIDField | não | não | — | Pessoal | não | identity.User destinatário |
| `category` | `category` | CharField(30) | não | não | — | Pessoal | não | — |
| `source_type` | `source_type` | CharField(60) | não | não | — | Pessoal | não | Entidade de origem (ex.: communication.Announcement) |
| `source_id` | `source_id` | UUIDField | não | não | — | Pessoal | não | — |
| `subject` | `subject` | CharField(200) | não | não | — | Pessoal | não | — |
| `body` | `body` | TextField | não | não | — | Pessoal | não | — |
| `status` | `status` | CharField(10) | não | não | `EmailDelivery.Status.PENDING` | Pessoal | não | — |
| `attempts` | `attempts` | PositiveSmallIntegerField | não | não | `0` | Pessoal | não | — |
| `sent_at` | `sent_at` | DateTimeField | sim | não | — | Pessoal | não | — |
| `provider_message_id` | `provider_message_id` | CharField(200) | não | não | — | Pessoal | não | — |
| `last_error` | `last_error` | CharField(500) | não | não | — | Pessoal | não | — |

**Restrições e índices**

- Restrição `email_delivery_uniq` (UniqueConstraint): source_type, source_id, user_id
- Índice `email_delivery_pending_idx`: created_at — parcial: `(AND: ('status', 'pending'))`

## `communication_message_template` — MessageTemplate

Modelos de mensagem de e-mail e push

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `code` | `code` | CharField(60) | não | sim | — | Não pessoal | não | Código estável usado pelo sistema |
| `name` | `name` | CharField(120) | não | não | — | Não pessoal | não | — |
| `channel` | `channel` | CharField(10) | não | não | `Channel.EMAIL` | Não pessoal | não | — |
| `subject` | `subject` | CharField(200) | não | não | — | Não pessoal | não | Assunto (e-mail) ou título (push) |
| `body` | `body` | TextField | não | não | — | Não pessoal | não | Corpo em texto com variáveis ${nome} |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | — |

## `communication_notification_preference` — NotificationPreference

Preferências de notificação por usuário, categoria e canal

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | BigAutoField | não | sim | — | Não pessoal | não | — |
| `user_id` | `user_id` | UUIDField | não | não | — | Pessoal | não | identity.User |
| `category` | `category` | CharField(30) | não | não | — | Pessoal | não | — |
| `channel` | `channel` | CharField(10) | não | não | — | Pessoal | não | — |
| `enabled` | `enabled` | BooleanField | não | não | `True` | Pessoal | não | — |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | — |

**Restrições e índices**

- Restrição `notification_preference_uniq` (UniqueConstraint): user_id, category, channel

## `communication_push_delivery` — PushDelivery

Fila e histórico de notificações push

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `user_id` | `user_id` | UUIDField | não | não | — | Pessoal | não | identity.User destinatário |
| `category` | `category` | CharField(30) | não | não | — | Pessoal | não | — |
| `source_type` | `source_type` | CharField(60) | não | não | — | Pessoal | não | — |
| `source_id` | `source_id` | UUIDField | não | não | — | Pessoal | não | — |
| `title` | `title` | CharField(120) | não | não | — | Pessoal | não | — |
| `body` | `body` | CharField(240) | não | não | — | Pessoal | não | Resumo curto, sem dados sensíveis |
| `url` | `url` | CharField(200) | não | não | — | Pessoal | não | Caminho aberto ao tocar a notificação |
| `status` | `status` | CharField(10) | não | não | `PushDelivery.Status.PENDING` | Pessoal | não | — |
| `attempts` | `attempts` | PositiveSmallIntegerField | não | não | `0` | Pessoal | não | — |
| `sent_at` | `sent_at` | DateTimeField | sim | não | — | Pessoal | não | — |
| `last_error` | `last_error` | CharField(500) | não | não | — | Pessoal | não | — |

**Restrições e índices**

- Restrição `push_delivery_uniq` (UniqueConstraint): source_type, source_id, user_id
- Índice `push_delivery_pending_idx`: created_at — parcial: `(AND: ('status', 'pending'))`

## `communication_push_subscription` — PushSubscription

Assinaturas Web Push dos navegadores

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `user_id` | `user_id` | UUIDField | não | não | — | Pessoal | não | identity.User |
| `endpoint` | `endpoint` | CharField(1000) | não | sim | — | Pessoal | não | URL do serviço de push do navegador |
| `p256dh` | `p256dh` | CharField(200) | não | não | — | Pessoal | não | Chave pública do navegador (base64url) |
| `auth` | `auth` | CharField(60) | não | não | — | Pessoal restrito | não | Segredo de autenticação (base64url) |
| `user_agent` | `user_agent` | CharField(200) | não | não | — | Pessoal | não | — |
| `last_success_at` | `last_success_at` | DateTimeField | sim | não | — | Pessoal | não | — |

**Restrições e índices**

- Índice `push_subscription_user_idx`: user_id
