# ADR-0052: Registrar contas a pagar com alçada sobre o lançamento inteiro e pagamento por lançamento imutável

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-27 |
| Decisores | Arquitetura, Product Owner, Direção e Financeiro da escola piloto |
| Requisitos relacionados | RF-FIN-010 (em parte), RN-FIN-007, RNF-AUD; ADR-0010, ADR-0040, ADR-0045 |

## Contexto

O RF-FIN-010 reúne contas a pagar, fluxo de caixa, conciliação bancária, centros de custo, orçamento e DRE, e estava previsto para a R2. O Product Owner antecipou as contas a pagar em 2026-12-27.

Dois riscos orientam o desenho: pagar duas vezes a mesma nota e dividir uma despesa grande em partes pequenas para fugir da aprovação.

## Decisão

1. **Tudo fica no app `finance`,** com quatro entidades: `Supplier`, `ExpenseCategory`, `Payable` e `PayablePayment`.
2. **O sistema registra, não paga.** O dinheiro sai pelo banco; o Financeiro informa a data, a forma, o desconto e a multa. Dados bancários do fornecedor não são guardados.
3. **A alçada compara o total do lançamento,** e não cada parcela, com `finance.payable_approval_limit` (R$ 1.000, por escola ou unidade). Acima dele, a Direção aprova antes do pagamento.
4. **Quem lança não decide,** nem o Administrador. Mudar o valor, o fornecedor ou a unidade refaz a análise, e quem mudou passa a ser quem pediu.
5. **A decisão leva o total que estava na tela.** Se ele mudou, a decisão é recusada (`amount_changed`). O pagamento tem a mesma trava.
6. **Pagamento e estorno são lançamentos imutáveis,** como nas parcelas dos alunos. O estorno é negativo e a conta volta a ficar em aberto.
7. **O mesmo documento do mesmo fornecedor pede confirmação** (`duplicate_document`), em vez de ser proibido: há boletos mensais com o mesmo número de contrato.
8. **O fluxo de caixa é calculado na hora,** de dois meses atrás até três à frente. O realizado usa a data do pagamento; o previsto, o vencimento do que segue em aberto.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Alçada sobre o lançamento (recomendada)** | Parcelar não dispensa a aprovação | Lançamentos separados do mesmo fornecedor ainda passam |
| Alçada por conta | Mais simples | Basta parcelar para fugir da aprovação |
| Alçada por fornecedor e mês | Pega lançamentos separados | A aprovação de uma conta mudaria com as outras; difícil de explicar |
| Plano de contas e partida dobrada já agora | Base pronta para o DRE | Muito mais cadastro para a escola; sem requisito aprovado para esta versão |
| Pagar pelo gateway ou por CNAB | Menos digitação | Movimenta dinheiro da escola; exige homologação bancária e outro nível de controle |

## Consequências

**Positivas**

- A Direção vê no Início o que espera a decisão dela, e o Financeiro, o que venceu.
- Entradas e saídas aparecem juntas, sem lançamento em dobro.

**Negativas / custos**

- Lançamentos separados de propósito não são barrados. A lista filtrada por fornecedor e a auditoria permitem conferir.
- O fluxo não conhece o saldo do banco. Isso depende da conciliação (OFX ou CNAB), que segue na R2 com orçamento, centros de custo e DRE.
- Fornecedor e categoria valem para a escola inteira: o Financeiro de uma unidade pode alterá-los para todas. **A VALIDAR**.

**A VALIDAR:** limite de R$ 1.000 (Direção); quem lança, aprova e consulta (Product Owner); retenção de tributos na nota de prestadores e prazo de guarda dos comprovantes (Contabilidade); guarda dos dados do fornecedor pessoa física (DPO).

## Referências

- [Módulo financeiro](../modulos/financeiro.md#contas-a-pagar-e-fluxo-de-caixa-c101)
- [Matriz de permissões](../seguranca/matriz-permissoes.md)
