# Migração do sistema anterior

| Campo | Valor |
|---|---|
| Requisitos | RF-IMP-001 a 004, RF-IMP-006, RF-IMP-007 |
| Decisões | [ADR-0031](../adr/0031-importacao-com-staging-e-gravacao-por-linha.md), [ADR-0043](../adr/0043-saldos-importados-como-parcelas-sem-matricula.md), [ADR-0050](../adr/0050-matriculas-em-vigor-importadas-sem-contrato.md) |
| Planilhas e regras | [Módulo de importação](../modulos/importacao.md) |

## 1. O que vem e o que não vem

| Dado | Vem? | Como |
|---|---|---|
| Alunos, responsáveis e vínculos | Sim | Importação |
| Matrículas do ano em curso | Sim | Importar matrículas |
| Títulos em aberto | Sim | Importar saldos |
| Unidades, períodos, matrizes e turmas | Não | Cadastro na tela, antes de tudo |
| Professores e equipe | Não | Convite de usuário |
| Notas, faltas e histórico de anos anteriores | Não | RF-IMP-005, previsto para a R2. Mantenha o acesso ao sistema anterior |
| Contratos assinados e parcelas pagas | Não | Ficam no arquivo do sistema anterior |
| Fichas de saúde | Não | Digitadas pela Orientação. Não envie por planilha |
| Fotos e documentos digitalizados | Não | Anexados na ficha, quando necessários |

!!! warning "Data de corte"
    Migrar no meio do ano deixa notas e faltas em dois sistemas, e o resultado final fica incompleto. Prefira a virada do ano letivo. A data é decisão da escola (**A VALIDAR** com o piloto).

## 2. Cuidado com as planilhas

As planilhas têm nome, CPF e dívida de famílias, inclusive de menores.

- Gere-as no computador da escola e envie direto pela tela. Não mande por e-mail nem por aplicativo de mensagem.
- Apague os arquivos locais depois do aceite. O ALVORVIA não guarda a planilha e apaga o conteúdo das linhas em 90 dias.
- Não use dados reais em ambiente de desenvolvimento. O ensaio roda em staging, com o contrato de tratamento de dados já assinado.

## 3. Ordem

1. **Estrutura:** unidades, período letivo aberto, matriz e turmas com capacidade.
2. **Alunos e responsáveis** (`Escola > Importação`).
3. **Matrículas em vigor** (`Escola > Importar matrículas`). Só o Administrador.
4. **Saldos em aberto** (`Financeiro > Importar saldos`).
5. **Conferência** (seção 5).

Use o mesmo nome de **sistema de origem** nos três envios. É por ele que o identificador antigo encontra o aluno.

## 4. Ensaios

| Ensaio | Quando | Onde | Objetivo |
|---|---|---|---|
| Nº 1 | Ao fim dos cadastros (M3) | Staging | Descobrir a qualidade dos dados. Rejeições são esperadas |
| Nº 2 | Duas semanas antes do go-live | Staging, escola vazia | Repetir a virada inteira, com tempo medido e 0 rejeição sem explicação |

Entre os dois, corrija na origem e não na planilha: a planilha será gerada de novo.

Anote em cada ensaio: linhas por tipo, rejeições por motivo, duração de cada etapa e quem fez.

## 5. Conferência

Peça à escola, **do sistema anterior**, quatro totais: alunos ativos, matrículas em vigor, títulos em aberto e a soma deles. Depois, em tarefa avulsa `migrate`:

```bash
python manage.py migration_report --schema <schema> --source "<sistema de origem>" \
  --students 842 --enrollments 838 --balances 1204 --amount 356120.75
```

O comando só lê. Mostra o que entrou, cada linha que ficou de fora com o motivo e os problemas. Sai com erro se:

- um total não bater;
- houver linha rejeitada sem correção nem explicação;
- houver lote parado, ou lote já apagado com rejeições;
- um registro importado não existir mais.

Uma linha que ficou de fora de propósito recebe a explicação. O lote e a linha estão na própria saída:

```bash
  --explain "4f1c09ab:17=aluno transferido antes da virada"
```

Linha corrigida e reenviada em outro arquivo sai da lista sozinha. A saída não traz nomes nem documentos e pode ser anexada à ata de aceite, com as explicações.

Além dos totais, a escola confere **vinte alunos sorteados**, na tela: responsáveis, turma e valor devido.

## 6. Se algo der errado

| Situação | O que fazer |
|---|---|
| Muitas rejeições antes de confirmar | Cancele o lote, corrija e reenvie. Nada foi gravado |
| Lote interrompido | Reenvie o mesmo arquivo. O que já entrou é reconhecido |
| Matrícula na turma errada | Registre a movimentação na página da matrícula |
| Saldo errado | Cancele o saldo na lista de parcelas |
| Importação inteira errada | Antes de abrir o acesso às famílias, restaure o banco ao instante anterior ([backup](backup-e-restauracao.md)). A restauração atinge todas as escolas do ambiente: com outra escola em uso, corrija registro a registro |

## 7. O que ainda falta medir

Os testes cobrem as regras e a conferência com dados fictícios. **Nenhum dado real de escola foi importado.** Os ensaios nº 1 e nº 2 dependem do piloto, do staging e do contrato de tratamento de dados (AV-01).
