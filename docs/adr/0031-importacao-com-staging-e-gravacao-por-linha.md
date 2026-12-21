# ADR-0031: Importar cadastros por staging, validando no envio e gravando linha a linha

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-21) |
| Data | 2026-12-20 |
| Decisores | Arquitetura; Product Owner (limites, prazo de guarda e permissões **A VALIDAR**) |
| Requisitos relacionados | RF-IMP-001, RF-IMP-002, RF-IMP-004, HU-IMP-001, RN-CAD-001, RN-CAD-004, RN-LGPD-001, Q-06 |

## Contexto

Na implantação, a instituição traz alunos e responsáveis de outro sistema (Q-06). A HU-IMP-001 pede prévia com as linhas válidas, relatório das rejeitadas e nenhuma gravação antes da confirmação. Cada registro deve guardar o sistema e o identificador de origem. As planilhas trazem dados pessoais de menores, e o modelo de dados previa um anexo (`source_document_id`) e gravação em lotes de 500 linhas por transação.

## Decisão

1. **Uma planilha por aluno.** Modelo único (CSV ou XLSX) com uma linha por aluno e até dois responsáveis, identificados por `aluno_id_legado` e `responsavel{n}_id_legado`. Irmãos com o mesmo responsável repetem o identificador do responsável, e o cadastro dele é criado uma vez só.
2. **Validação no envio.** A API lê o arquivo e valida as linhas na mesma requisição, até 5 MB e 5.000 linhas. O lote nasce `validated`, com as linhas em `ImportRow` (conteúdo original, valores limpos e problemas). As consultas ao banco são feitas em bloco: CPFs, unidades e origens já importadas.
3. **O arquivo não é guardado.** Só o nome e o hash SHA-256. O conteúdo das linhas é apagado no cancelamento e, nos demais casos, 90 dias após o envio (`IMPORTS_RETENTION_DAYS`), por uma tarefa diária. O resumo e os problemas, que não repetem o conteúdo das células, ficam.
4. **Gravação assíncrona, uma transação por linha.** A confirmação agenda a tarefa `run_import`. Cada linha válida ou com aviso é gravada pelos services de `people`, pela interface pública: as mesmas regras, o mesmo RA e a mesma auditoria do cadastro manual. Uma falha marca só aquela linha como `failed`.
5. **Origem rastreada e reimportação idempotente.** `ExternalReference` é única por (sistema, tipo, identificador). Um aluno já importado do mesmo sistema é rejeitado na validação; um responsável já importado ou já cadastrado com o mesmo CPF é reaproveitado.
6. **Biblioteca `openpyxl`** para ler e gerar XLSX, só no modo somente leitura. Células exportadas que começam com `= + - @` recebem apóstrofo (injeção de fórmula).

```mermaid
sequenceDiagram
    participant S as Secretaria
    participant API as API (imports)
    participant DB as Schema do tenant
    participant W as Worker Celery
    participant P as people (interfaces)
    S->>API: POST /imports/jobs/ (arquivo + sistema de origem)
    API->>DB: ImportJob (validated) + ImportRow
    API-->>S: 201 com o resumo
    S->>API: GET /jobs/{id}/rows/, /rejections/
    S->>API: POST /jobs/{id}/confirm/
    API->>W: run_import (on_commit)
    loop cada linha pronta
        W->>P: import_person, import_student, import_guardianship
        W->>DB: ExternalReference, linha imported ou failed
    end
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Validar no envio e gravar linha a linha (escolhida)** | Relatório imediato; uma linha ruim não derruba o lote | Requisição de envio mais longa (5.000 linhas em poucos segundos) |
| Validar também em tarefa assíncrona | Sem limite prático de tamanho | Tela de espera a mais; mais estados para o usuário acompanhar |
| Lotes de 500 linhas por transação (modelo de dados) | Menos transações | Um erro desfaz 499 linhas corretas |
| Guardar o arquivo no módulo de documentos | Reprocessamento a partir do original | Mais um lugar com dados pessoais de menores; o staging já guarda o necessário |
| Ler XLSX no navegador e enviar JSON | Sem dependência no backend | Validação dividida entre cliente e servidor; mais código no frontend |

## Consequências

**Positivas**

- A Secretaria vê o problema por linha e campo antes de gravar, e pode baixar só as rejeitadas com o motivo.
- Reenviar a mesma planilha não duplica alunos.

**Negativas / custos**

- Nova dependência (`openpyxl`, licença MIT).
- Cadastros gravados não são desfeitos automaticamente; um lote errado exige correção manual.
- Em produção, a auditoria de cada cadastro criado registra o sistema como ator; quem confirmou fica no lote (`confirmed_by`).

**Ações decorrentes**

- Saldo financeiro em aberto (RF-IMP-003) no C6, com o mesmo staging.
- Histórico acadêmico (RF-IMP-005) no R2.

## Referências

- [docs/modulos/importacao.md](../modulos/importacao.md)
- [docs/dados/modulos/imports.md](../dados/modulos/imports.md)
