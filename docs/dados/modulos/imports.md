# Módulo `imports` — Importação de dados legados (R1)

Schema: **tenant**. Nível de detalhe: ER. Requisitos: RF-IMP-001 a 004. Decisão de escopo: Q-06.

## ER

```mermaid
erDiagram
    IMPORT_JOB ||--o{ IMPORT_ROW : ""
    IMPORT_JOB { uuid id PK
        string kind
        uuid source_document_id
        string source_system
        string status
        int total_rows
        int valid_rows
        int invalid_rows
        timestamptz confirmed_at }
    IMPORT_ROW { uuid id PK
        uuid job_id FK
        int row_number
        jsonb raw
        jsonb normalized
        jsonb errors
        string status
        uuid target_entity_id }
    EXTERNAL_REFERENCE { uuid id PK
        string source_system
        string entity_type
        uuid entity_id
        string external_id }
```

## Entidades e justificativas

| Entidade | Finalidade | Observações |
|---|---|---|
| `ImportJob` | Lote de importação (pessoas/alunos/responsáveis/vínculos ou saldo financeiro) | Status `uploaded`, `validating`, `validated`, `importing`, `completed`, `failed`, `cancelled`; nada é gravado nos módulos de destino antes de `confirmed_at` (HU-IMP-001) |
| `ImportRow` | Linha da planilha na área de staging | `raw` (como veio), `normalized` (após limpeza), `errors` (lista por campo); índice `(job, status)` |
| `ExternalReference` | Origem de registros importados (RF-IMP-004) | Única por (`source_system`, `entity_type`, `external_id`); permite reimportação idempotente e conciliação com o legado |

Justificativas:

- **Staging separado**: valida e pré-visualiza sem tocar nos dados oficiais; a gravação usa os **services públicos** de `people` e `finance` (mesmas regras e auditoria do cadastro manual).
- `raw` contém dados pessoais e fica sujeito a expurgo automático 90 dias após a conclusão do lote (prazo parametrizável), por minimização (RN-LGPD-001).
- A importação ocorre em tarefas Celery com lotes de 500 linhas por transação.
