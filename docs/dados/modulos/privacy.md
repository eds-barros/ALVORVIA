# Módulo `privacy` — LGPD: consentimentos e pedidos do titular (R1)

Schema: **tenant**. Nível de detalhe: ER. Requisitos: RF-POR-011, RF-CAD-016, RN-LGPD-002 a 007. Implementado no C7.1 ([privacidade.md](../../modulos/privacidade.md), [ADR-0044](../../adr/0044-direitos-do-titular-por-registro-de-fontes.md)); campos completos no [dicionário](../dicionario/privacy.md).

## ER

```mermaid
erDiagram
    CONSENT_TERM ||--o{ CONSENT : ""
    DATA_SUBJECT_REQUEST ||--o{ DATA_SUBJECT_REQUEST_EVENT : histórico
    CONSENT_TERM { uuid id PK
        string purpose
        int version
        text body
        timestamptz published_at
        bool is_active }
    CONSENT { uuid id PK
        uuid term_id FK
        uuid subject_person_id
        uuid granted_by_person_id
        timestamptz granted_at
        timestamptz revoked_at
        uuid revoked_by_user_id
        string revoke_reason
        jsonb evidence }
    DATA_SUBJECT_REQUEST { uuid id PK
        string protocol UK
        uuid subject_person_id
        uuid requester_person_id
        uuid requester_user_id
        string channel
        string kind
        string status
        date due_date
        text resolution
        uuid result_document_id
        uuid data_document_id
        timestamptz result_expires_at
        timestamptz erased_at
        jsonb erasure_summary }
    DATA_SUBJECT_REQUEST_EVENT { uuid id PK
        uuid request_id FK
        string kind
        text note
        uuid actor_user_id }
```

## Entidades e justificativas

| Entidade | Finalidade | Observações |
|---|---|---|
| `ConsentTerm` | Termo versionado por finalidade (ex.: uso de imagem) | Novo texto = nova versão; consentimentos antigos continuam ligados à versão aceita (RN-LGPD-003) |
| `Consent` | Consentimento do titular ou do responsável legal | `granted_by_person_id` ≠ `subject_person_id` quando titular menor (RN-LGPD-002, **A VALIDAR — AV-01**); `evidence` guarda IP, canal e data; revogação preserva o registro |
| `DataSubjectRequest` | Pedido do titular: acesso, correção, portabilidade, eliminação, informação (RN-LGPD-007) | Status `open`, `in_progress`, `answered`, `rejected`; prazo (`due_date`) parametrizado pelo controlador |
| `DataSubjectRequestEvent` | Histórico de tratamento do pedido | Imutável |

Restrições no banco: uma versão ativa por finalidade, um aceite vigente por termo e titular e um pedido em andamento por titular e tipo.

A eliminação aprovada roda em todos os módulos na mesma transação, pelo registro `core.personal_data`, e o resultado fica em `erasure_summary` (RN-LGPD-004). Os relatórios são documentos de `documents` e são apagados em `result_expires_at`.
