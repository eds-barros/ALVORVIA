# ADR-0029: Upload de documentos pelo backend, download por URL pré-assinada e verificação antimalware antes da liberação

| Campo | Valor |
|---|---|
| Status | Aceito (2026-12-19) |
| Data | 2026-12-19 |
| Decisores | Arquitetura |
| Requisitos relacionados | RF-CAD-011, HU-CAD-006, RN-LGPD-003; ADR-0012, ADR-0025 |

## Contexto

O ADR-0012 previa upload direto do navegador ao S3 por URL pré-assinada. No C1C.3, os documentos de pessoas têm regras que dependem do conteúdo do arquivo:

- o tipo vem dos bytes iniciais (PDF, JPEG, PNG e WebP), não da extensão nem do `Content-Type` informado;
- o limite de tamanho, hoje 8 MB, vale antes de gravar;
- o laudo médico é dado sensível e só entra para quem tem `people.health.manage`.

Com upload direto, essas verificações só aconteceriam depois de o objeto existir no bucket, e o sistema precisaria de um passo de confirmação e de limpeza de objetos órfãos.

## Decisão

1. **Upload pelo backend.** O navegador envia `multipart/form-data` ao BFF (limite de 10 MB), que repassa à API. A API valida tipo, tamanho e permissão, calcula o SHA-256 e grava no S3 com SSE-KMS.
2. **Download por URL pré-assinada** com validade de 300 s, emitida só quando a versão está `clean`. A leitura de documento sensível ou restrito gera auditoria (`VIEW_SENSITIVE`).
3. **Antimalware pelo GuardDuty Malware Protection for S3.** A tarefa `scan_version` lê a etiqueta `GuardDutyMalwareScanStatus` do objeto e repete enquanto o resultado está pendente. Versão `infected` fica bloqueada.
4. **Ambiente local e testes:** armazenamento em disco (`DOCUMENTS_STORAGE=local`), com token assinado servido por `/api/v1/documents/files/<token>/` e verificação marcada como `clean` na hora.

```mermaid
sequenceDiagram
    participant N as Navegador
    participant B as BFF (Next.js)
    participant A as API
    participant S as S3 (SSE-KMS)
    participant G as GuardDuty
    N->>B: multipart (até 10 MB)
    B->>A: repassa com sessão
    A->>A: tipo por bytes, tamanho, permissão, SHA-256
    A->>S: PutObject
    G-->>S: etiqueta de verificação
    A->>S: lê etiqueta (tarefa scan_version)
    N->>B: pede download
    B->>A: GET .../download/
    A-->>N: URL pré-assinada (300 s), só se clean
```

## Alternativas consideradas

- **Upload direto ao S3 por URL pré-assinada (ADR-0012).** Tira a carga da API, mas valida depois de gravar e exige confirmação e limpeza de órfãos. Fica para arquivos grandes, quando surgirem.
- **Antivírus próprio (ClamAV) em contêiner.** Dá mais controle, mas exige manter assinaturas e uma fila própria. Rejeitada para o ciclo 1.

## Consequências

- A API trafega o arquivo. Com 8 MB por envio, o custo é aceitável; o limite é A VALIDAR.
- Este ADR complementa o ADR-0012 no upload. O download continua como lá.
- O bucket e a chave KMS já existiam no módulo `storage`. O plano do GuardDuty Malware Protection for S3 entrou no mesmo módulo, com papel IAM próprio e etiquetagem ativa.
