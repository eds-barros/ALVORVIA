# Módulo `communication` — Comunicados e notificações (R1)

Schema: **tenant**. Nível de detalhe: ER. Requisitos: RF-COM-001 a 003.

> **Implementado no C3.1** com desvios descritos em [modulos/comunicacao.md §7](../../modulos/comunicacao.md#7-desvios-do-modelo-de-dados): `MessageTemplate`, `EmailDelivery` e `PushDelivery` (C3.2) no lugar de `NotificationTemplate` e `Notification`; `PushSubscription` com `endpoint` único; público em arrays. Colunas reais no [dicionário](../dicionario/communication.md).

## ER

```mermaid
erDiagram
    ANNOUNCEMENT ||--o{ ANNOUNCEMENT_RECIPIENT : ""
    NOTIFICATION_TEMPLATE ||--o{ NOTIFICATION : ""
    ANNOUNCEMENT { uuid id PK
        uuid unit_id FK
        string title
        text body
        jsonb audience
        bool requires_read_ack
        string status
        timestamptz published_at }
    ANNOUNCEMENT_RECIPIENT { uuid id PK
        uuid announcement_id FK
        uuid user_id
        uuid student_id
        timestamptz delivered_at
        timestamptz read_at }
    NOTIFICATION { uuid id PK
        uuid user_id
        string category
        string channel
        uuid template_id FK
        jsonb context
        string status
        int attempts
        timestamptz sent_at }
    NOTIFICATION_PREFERENCE { uuid id PK
        uuid user_id
        string category
        string channel
        bool enabled }
    PUSH_SUBSCRIPTION { uuid id PK
        uuid user_id
        text endpoint UK
        text p256dh
        text auth }
```

## Entidades e justificativas

| Entidade | Finalidade | Observações |
|---|---|---|
| `Announcement` | Comunicado segmentado (RF-COM-001) | `audience` descreve o filtro (unidade, programa, nível, turma, perfil); resolvido em destinatários no momento da publicação |
| `AnnouncementRecipient` | Destinatário materializado, com leitura | Única por (`announcement`, `user_id`, `student_id`); permite relatório de confirmação de leitura |
| `NotificationTemplate` | Modelo por categoria e canal | Versionado; textos em pt-BR |
| `Notification` | Envio individual por canal (e-mail, push) | Status `queued`, `sent`, `failed`, `skipped` (preferência desativada); payload sem dados sensíveis |
| `NotificationPreference` | Preferências por categoria/canal (RF-COM-003) | Categorias obrigatórias (ex.: segurança da conta) não podem ser desativadas |
| `PushSubscription` | Assinatura Web Push (VAPID) do dispositivo | Removida quando o endpoint retorna 404/410 |

Destinatários são materializados porque o público de um comunicado muda com o tempo (alunos entram e saem de turmas) e o registro de quem recebeu precisa ser fiel ao momento do envio.
