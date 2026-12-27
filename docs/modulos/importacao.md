# Importação de dados legados (C3.3, C6.4 e C9.4)

Importa alunos e responsáveis de outro sistema por planilha, com área de staging, prévia, relatório de rejeições e confirmação (RF-IMP-001, RF-IMP-002, RF-IMP-004; HU-IMP-001). Decisão de base: [ADR-0031](../adr/0031-importacao-com-staging-e-gravacao-por-linha.md). Os saldos financeiros em aberto (RF-IMP-003) usam o mesmo fluxo e estão no [§7](#7-saldos-em-aberto-c64); as matrículas em vigor (RF-IMP-006), no [§8](#8-matriculas-em-vigor-c94).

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

Nada é gravado nos cadastros antes da confirmação. Quem tem acesso aos cadastros: Administrador e Secretaria (`imports.job.manage`), com o módulo `imports` contratado.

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
2. torna a pessoa aluno da unidade, com RA gerado e situação "candidato"; a matrícula em vigor vem no §8;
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
| `template/?file_format=xlsx\|csv&kind=` | GET | Modelo da planilha com uma linha de exemplo fictícia |
| `jobs/` | GET, POST | Lotes recentes; envio multipart (`file`, `source_system`, `kind`) |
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

`kind` é `students_guardians` (padrão), `current_enrollments` ou `open_balances`. A permissão exigida segue o tipo do lote.

## 7. Saldos em aberto (C6.4)

Traz as dívidas do sistema anterior para o Financeiro (RF-IMP-003, HU-IMP-002; [ADR-0043](../adr/0043-saldos-importados-como-parcelas-sem-matricula.md)). Tela `/app/financeiro/saldos`. Acesso: Administrador e Financeiro (`imports.balance.manage`, **A VALIDAR**), com os módulos `imports` e `finance`. Importe os alunos antes.

| Coluna | Obrigatória | Conteúdo |
|---|---|---|
| `titulo_id_legado` | Sim | Identificador do título na origem; impede importar duas vezes |
| `aluno_id_legado`, `aluno_ra`, `aluno_cpf` | Um dos três | Se houver mais de um, todos precisam ser do mesmo aluno |
| `responsavel_id_legado`, `responsavel_cpf` | | Quem paga; vazio usa o responsável financeiro do aluno |
| `descricao` | Sim | Texto que a família vê no portal, até 120 caracteres |
| `vencimento` | Sim | Vencimento original |
| `valor_em_aberto` | Sim | `1.234,56`, `1234,56` ou `1234.56` |

| Gravidade | Regra |
|---|---|
| Rejeita | Título repetido na planilha ou já importado da mesma origem |
| Rejeita | Aluno não encontrado, ou de unidade fora do perfil de quem importa (mesma mensagem) |
| Rejeita | Responsável sem vínculo com o aluno; aluno sem responsável financeiro e coluna vazia |
| Rejeita | Vencimento antes de 2000 ou a mais de 2 anos; valor zero, negativo ou com texto |
| Aviso | Vencido há mais de 5 anos: consultar o Jurídico antes de cobrar |

Quem tem o perfil só em algumas unidades vê apenas os lotes de saldos que enviou. Para desfazer, cancele o saldo na lista de parcelas.

## 8. Matrículas em vigor (C9.4)

Põe os alunos importados nas turmas em que estudam hoje, para a rematrícula, os diários e as listas funcionarem desde o primeiro dia (RF-IMP-006, HU-IMP-003; [ADR-0050](../adr/0050-matriculas-em-vigor-importadas-sem-contrato.md)). Tela `/app/importacao/matriculas`. Acesso: só o Administrador (`imports.enrollment.manage`), com os módulos `imports` e `enrollment`.

| Coluna | Obrigatória | Conteúdo |
|---|---|---|
| `aluno_id_legado`, `aluno_ra`, `aluno_cpf` | Um dos três | Se houver mais de um, todos precisam ser do mesmo aluno |
| `periodo` | Sim | Nome do período letivo aberto, na unidade do aluno |
| `turma` | Sim | Nome da turma aberta nesse período |
| `responsavel_id_legado`, `responsavel_cpf` | | Quem paga; vazio usa o responsável financeiro do aluno |

Maiúsculas e espaços a mais não atrapalham.

| Gravidade | Regra |
|---|---|
| Rejeita | Aluno não encontrado ou de unidade fora do perfil de quem importa (mesma mensagem) |
| Rejeita | Cadastro do aluno incompleto |
| Rejeita | Período ou turma inexistente ou fechada |
| Rejeita | Aluno já matriculado no período, inclusive por linha anterior da planilha |
| Rejeita | Turma sem vaga, contando as linhas anteriores |
| Rejeita | Aluno sem responsável financeiro e coluna vazia |

A matrícula entra **ativa** e marcada como importada. Não pede documentos nem contrato e não gera parcelas; por isso, também não aparece em "matrículas sem parcelas". A frequência conta a partir da data da importação. Para desfazer, registre o cancelamento na página da matrícula.

## 9. Conferência da migração (C9.4)

`manage.py migration_report` compara os totais do sistema anterior com o que existe no ALVORVIA e falha se houver rejeição sem explicação (RF-IMP-007). Uso e exemplo: [migração do legado §5](../operacao/migracao-do-legado.md#5-conferencia).

As planilhas de treino passaram pelos três envios na escola fictícia em 2026-12-27: 4 alunos, 4 matrículas, 3 saldos e R$ 2.020,50. A conferência acusou só as duas rejeições propositais.
