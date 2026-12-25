# Módulo `imports` — Importação de dados legados (R1)

Schema: **tenant**. Nível de detalhe: ER. Requisitos: RF-IMP-001, RF-IMP-002 e RF-IMP-004 (C3.3); RF-IMP-003 (C6.4). Decisões: Q-06, [ADR-0043](../../adr/0043-saldos-importados-como-parcelas-sem-matricula.md) e [ADR-0031](../../adr/0031-importacao-com-staging-e-gravacao-por-linha.md). Dicionário gerado: [dicionario/imports.md](../dicionario/imports.md).

## ER

```mermaid
erDiagram
    IMPORT_JOB ||--o{ IMPORT_ROW : ""
    IMPORT_JOB ||--o{ EXTERNAL_REFERENCE : ""
    IMPORT_JOB { uuid id PK
        string kind
        string source_system
        string file_name
        string file_sha256
        string status
        int total_rows
        int valid_rows
        int warning_rows
        int invalid_rows
        int imported_rows
        int failed_rows
        uuid confirmed_by
        timestamptz confirmed_at
        timestamptz completed_at
        timestamptz purged_at }
    IMPORT_ROW { bigint id PK
        uuid job_id FK
        int row_number
        jsonb raw
        jsonb normalized
        jsonb issues
        string status
        jsonb result }
    EXTERNAL_REFERENCE { uuid id PK
        string source_system
        string entity_type
        uuid entity_id
        string external_id
        uuid job_id FK }
```

## Entidades e justificativas

| Entidade | Finalidade | Observações |
|---|---|---|
| `ImportJob` | Lote de importação de cadastros ou de saldos (`kind`) | Situações `validated`, `importing`, `completed`, `failed` e `cancelled`; nada é gravado nos cadastros antes de `confirmed_at` (HU-IMP-001). O arquivo não é guardado: só nome e hash |
| `ImportRow` | Linha da planilha na área de staging | `raw` (como veio) e `normalized` (após limpeza) são **restritos** e expurgados; `issues` lista campo, gravidade e mensagem, sem dado pessoal; situações `valid`, `warning`, `invalid`, `imported` e `failed`; índice `(job, status)` |
| `ExternalReference` | Origem de registros importados (RF-IMP-004) | Única por (`source_system`, `entity_type`, `external_id`); `entity_type` é `student`, `person` ou `receivable` (título importado); torna a reimportação idempotente |

Justificativas:

- **Staging separado:** valida e pré-visualiza sem tocar nos dados oficiais. A gravação usa a interface pública de `people` (mesmas regras, RA e auditoria do cadastro manual).
- **Minimização (RN-LGPD-001):** `raw` e `normalized` são apagados ao cancelar e 90 dias após o envio (`IMPORTS_RETENTION_DAYS`, **A VALIDAR**).
- **Uma transação por linha** na tarefa Celery `run_import`, no lugar dos lotes de 500 linhas previstos antes: uma linha com erro não desfaz as demais.
- O anexo `source_document_id` previsto antes não foi criado: o arquivo não é guardado (ADR-0031).
