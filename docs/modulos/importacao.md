# Importação de cadastros legados (C3.3)

Importa alunos e responsáveis de outro sistema por planilha, com área de staging, prévia, relatório de rejeições e confirmação (RF-IMP-001, RF-IMP-002, RF-IMP-004; HU-IMP-001). Decisão de base: [ADR-0031](../adr/0031-importacao-com-staging-e-gravacao-por-linha.md). O saldo financeiro em aberto (RF-IMP-003) fica para o C6.

## 1. Fluxo (F-09)

```mermaid
flowchart TD
    A[T-180 Importação] --> B[Baixar modelo XLSX ou CSV]
    B --> C[Enviar planilha + sistema de origem]
    C --> D[Leitura e validação no envio]
    D --> E[T-181 Relatório<br/>válidas · com aviso · rejeitadas]
    E -->|corrigir| C
    E -->|cancelar| X[Lote cancelado e conteúdo apagado]
    E --> F[Confirmar: importa válidas e com aviso]
    F --> G[Gravação assíncrona, uma transação por linha]
    G --> H[Concluída: importadas e falhas por linha]
```

Nada é gravado nos cadastros antes da confirmação. Quem tem acesso: Administrador e Secretaria (`imports.job.manage`), com o módulo `imports` contratado.

## 2. Planilha

Uma linha por aluno, com até dois responsáveis. A primeira linha é o cabeçalho. Colunas fora do modelo são ignoradas; linhas vazias, também.

| Coluna | Obrigatória | Conteúdo |
|---|---|---|
| `aluno_id_legado` | Sim | Identificador do aluno no sistema de origem |
| `aluno_nome` | Sim | Nome civil |
| `aluno_nome_social` | | Nome social |
| `aluno_data_nascimento` | Sim | `DD/MM/AAAA`, `AAAA-MM-DD` ou data do Excel |
| `aluno_cpf` | | CPF (com ou sem pontuação; zeros à esquerda perdidos pelo Excel são repostos) |
| `aluno_sexo` | | `F`, `M` ou vazio |
| `aluno_email`, `aluno_telefone` | | Contatos do aluno |
| `aluno_mae`, `aluno_pai` | | Filiação |
| `unidade_codigo` | Sim | Código da unidade ativa no ALVORVIA |
| `responsavel{1,2}_id_legado` | Um dos dois | Identificador do responsável na origem |
| `responsavel{1,2}_cpf` | Um dos dois | CPF do responsável |
| `responsavel{1,2}_nome` | Se houver responsável | Nome civil |
| `responsavel{1,2}_parentesco` | Se houver responsável | `mae`, `pai`, `tutor`, `avo`, `irmao`, `padrasto`, `madrasta` ou `outro` (com ou sem acento) |
| `responsavel{1,2}_legal`, `_financeiro` | | `S` ou `N` (vazio = N) |
| `responsavel{1,2}_email`, `_telefone` | | Contatos do responsável |

Formatos: CSV com `;` ou `,`, em UTF-8 ou Windows-1252 (Excel brasileiro), ou XLSX (primeira aba). Limites: 5 MB e 5.000 linhas (**A VALIDAR**).

## 3. Validação

| Gravidade | Regra |
|---|---|
| Rejeita | Campo obrigatório vazio; data inválida, futura ou anterior a 1900 |
| Rejeita | CPF com dígito verificador inválido; CPF repetido na planilha para outra pessoa; aluno e responsável com o mesmo CPF |
| Rejeita | Aluno já cadastrado com o CPF; aluno repetido na planilha; aluno já importado do mesmo sistema de origem |
| Rejeita | Unidade inexistente ou inativa; sexo, parentesco ou S/N não reconhecidos; e-mail ou telefone inválidos |
| Rejeita | Aluno menor sem responsável legal (RN-CAD-004) |
| Rejeita | Responsável sem nome, sem parentesco ou sem identificador e CPF |
| Aviso | Pessoa já cadastrada com o CPF (aluno ou responsável): o cadastro existente é reaproveitado |
| Aviso | Responsável já importado do mesmo sistema: o cadastro é reaproveitado |
| Aviso | Possível duplicidade de aluno sem CPF: mesmo nome, nascimento e mãe (RN-CAD-001) |

As mensagens não repetem o conteúdo da célula.

## 4. Gravação

Para cada linha válida ou com aviso, em uma transação própria:

1. cria a pessoa do aluno (ou reaproveita a do CPF) com e-mail e celular;
2. torna a pessoa aluno da unidade, com RA gerado e situação "candidato"; a matrícula vem no C4;
3. cria ou reaproveita cada responsável e o vincula com parentesco, responsabilidade legal e financeira;
4. grava a origem em `ExternalReference`: `student` para o aluno e `person` para o responsável com identificador.

Se uma linha falhar (por exemplo, o CPF foi cadastrado por outra pessoa depois da validação), ela fica `failed` com o motivo e as demais seguem. Uma falha inesperada da tarefa deixa o lote `failed`; reenviar o arquivo reconhece os alunos já importados.

## 5. Proteção de dados

- O arquivo não é guardado: só o nome e o hash SHA-256.
- O conteúdo das linhas (`raw`, `normalized`) é apagado ao cancelar e 90 dias após o envio (`IMPORTS_RETENTION_DAYS`), pela tarefa diária `imports-purge-expired`. Lotes nunca confirmados nesse prazo são cancelados.
- O download das rejeitadas é auditado (`export`) e neutraliza fórmulas nas células.

## 6. API (`/api/v1/imports/`)

| Rota | Métodos | Uso |
|---|---|---|
| `template/?file_format=xlsx\|csv` | GET | Modelo da planilha com uma linha de exemplo fictícia |
| `jobs/` | GET, POST | Lotes recentes; envio multipart (`file`, `source_system`) |
| `jobs/{id}/` | GET | Resumo do lote |
| `jobs/{id}/rows/?status=&page=` | GET | Linhas com problemas e prévia, 100 por página |
| `jobs/{id}/rejections/?file_format=` | GET | Rejeitadas e falhas com o motivo |
| `jobs/{id}/confirm/` | POST | 202; agenda a gravação |
| `jobs/{id}/cancel/` | POST | Cancela e apaga o conteúdo |

| Código | Situação |
|---|---|
| `import_file_type` | Arquivo que não é `.csv` nem `.xlsx` |
| `import_unreadable` | Arquivo corrompido ou XLSX inválido |
| `import_missing_columns` | Falta coluna obrigatória |
| `import_empty` / `import_too_many_rows` / `import_file_too_large` | Sem linhas / acima dos limites |
| `import_nothing_to_import` | Confirmação sem linhas válidas |
| `import_job_not_pending` | Confirmar ou cancelar lote já confirmado ou cancelado |
