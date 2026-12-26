# ADR-0043: Importar saldos de outro sistema como parcelas sem matrícula e sem encargos novos

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-25) |
| Data | 2026-12-25 |
| Decisores | Arquitetura, Product Owner, Financeiro, Jurídico |
| Requisitos relacionados | RF-IMP-003, RF-IMP-004, RN-FIN-007, HU-IMP-002, ADR-0031, ADR-0039, ADR-0041 |

## Contexto

Na implantação, a escola traz dívidas abertas no sistema antigo. Elas não têm plano nem matrícula no ALVORVIA, mas precisam ser recebidas, lembradas e contadas na inadimplência. O sistema não sabe quais condições de multa e juros foram contratadas na origem.

## Decisão

1. **O saldo vira uma parcela comum,** em uma conta sem matrícula e sem plano. Há uma conta por aluno, responsável e unidade.
2. **O valor importado é o valor devido.** O ALVORVIA não soma multa nem juros a ele.
3. **O saldo segue o fluxo das demais parcelas:** baixa, estorno, boleto e PIX, mudança de vencimento, cancelamento, portal, régua e bloqueio da rematrícula.
4. **Aluno e responsável precisam estar cadastrados e vinculados.** Na dúvida, a linha é rejeitada, e não importada com aviso.
5. **A importação usa o mesmo staging dos cadastros** (ADR-0031): validação, prévia, confirmação e uma transação por linha. O identificador do título impede importar a mesma dívida duas vezes.
6. **Permissão própria,** `imports.balance.manage`, para o Financeiro. A Secretaria não importa saldos.
7. **O gateway recebe só "Saldo anterior".** A descrição da planilha pode trazer dado pessoal e não sai do sistema.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Parcela em conta sem matrícula (escolhida)** | Reaproveita baixa, cobrança, portal e régua | `enrollment_id` e `plan` passam a aceitar nulo |
| Tabela separada de dívidas antigas | Não mexe na conta | Duplica baixa, estorno, cobrança e telas |
| Criar matrícula e plano fictícios | Nenhuma mudança nos dados | Suja relatórios, vagas e histórico do aluno |

## Consequências

- Os saldos ficam fora da taxa de inadimplência: só trazem o que não foi pago e inflariam o percentual. Entram nos valores vencidos.
- Desfazer uma importação é cancelar os saldos na lista de parcelas, um a um.
- Vencidos há mais de 5 anos entram com aviso, para a escola consultar o Jurídico.
- **A VALIDAR (Jurídico, AV-08):** cobrar sem encargos novos; prazo a partir do qual a dívida não pode mais ser cobrada. **A VALIDAR (Financeiro):** quem pode importar.
