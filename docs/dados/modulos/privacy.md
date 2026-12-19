# Módulo `privacy` — LGPD: consentimentos e pedidos do titular (R1)

Schema: **tenant**. Nível de detalhe: ER. Requisitos: RF-POR-011, RF-CAD-016, RN-LGPD-002 a 007.

## ER

```mermaid
erDiagram
    CONSENT_TERM ||--o{ CONSENT : ""
    DATA_SUBJECT_REQUEST ||--o{ DATA_SUBJECT_REQUEST_EVENT : histórico
    CONSENT_TERM { uuid id PK
        string purpose
        int version
        text text
        timestamptz published_at
        bool is_active }
    CONSENT { uuid id PK
        uuid term_id FK
        uuid subject_person_id
        uuid granted_by_person_id
        timestamptz granted_at
        timestamptz revoked_at
        jsonb evidence }
    DATA_SUBJECT_REQUEST { uuid id PK
        string protocol UK
        uuid subject_person_id
        uuid requester_person_id
        string kind
        string status
        date due_date
        text resolution
        uuid result_document_id }
```

## Entidades e justificativas

| Entidade | Finalidade | Observações |
|---|---|---|
| `ConsentTerm` | Termo versionado por finalidade (ex.: uso de imagem) | Novo texto = nova versão; consentimentos antigos continuam ligados à versão aceita (RN-LGPD-003) |
| `Consent` | Consentimento do titular ou do responsável legal | `granted_by_person_id` ≠ `subject_person_id` quando titular menor (RN-LGPD-002, **A VALIDAR — AV-01**); `evidence` guarda IP, canal e data; revogação preserva o registro |
| `DataSubjectRequest` | Pedido do titular: acesso, correção, portabilidade, eliminação, informação (RN-LGPD-007) | Status `open`, `in_progress`, `answered`, `rejected`; prazo (`due_date`) parametrizado pelo controlador |
| `DataSubjectRequestEvent` | Histórico de tratamento do pedido | Imutável |

A eliminação aprovada publica `DataSubjectErasureApproved`; cada módulo dono anonimiza seus dados (RN-LGPD-004), e o `privacy` consolida o resultado.
