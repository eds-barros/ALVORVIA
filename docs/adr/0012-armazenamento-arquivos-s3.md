# ADR-0012: Armazenar arquivos em S3 com prefixo por tenant e URLs pré-assinadas

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RF-CAD-011; RNF-SEG-02 |

## Contexto

Documentos de alunos (RG, laudos, contratos) são dados pessoais, às vezes sensíveis, e exigem versionamento e criptografia.

## Decisão

Bucket privado com versionamento e SSE-KMS; chave de objeto `tenants/<tenant_id>/<modulo>/<uuid>`; metadados e controle de acesso no app `documents`. Download e upload apenas por **URLs pré-assinadas de curta duração** (≤ 5 min) emitidas após verificação de permissão e registro de auditoria quando o documento é sensível. Validação de tipo (magic bytes) e tamanho; varredura antimalware assíncrona antes de liberar o arquivo.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Arquivos no banco (bytea) | Transacional | Banco inchado, backups lentos |
| Bucket por tenant | Isolamento físico | Limites de buckets por conta; operação |
| **Bucket único com prefixo + URL pré-assinada** | Simples, escalável, acesso controlado pela aplicação | Isolamento depende do serviço `documents` (testado) |

## Consequências

**Positivas**

- Banco enxuto
- Acesso sempre mediado e auditável

**Negativas / custos**

- Necessário job de limpeza de uploads órfãos

**Ações decorrentes**

- MinIO no Docker Compose local

## Referências

- [Multi-tenancy §6](../arquitetura/multi-tenancy.md)
