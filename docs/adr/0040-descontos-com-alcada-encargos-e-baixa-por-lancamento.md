# ADR-0040: Conceder descontos com alçada sobre o total da matrícula, calcular encargos na data do pagamento e estornar por lançamento contrário

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-24) |
| Data | 2026-12-24 |
| Decisores | Arquitetura, Product Owner, Financeiro, Direção |
| Requisitos relacionados | RF-FIN-003, RF-FIN-005 (parte manual), RF-FIN-006, RF-MAT-011, RN-FIN-003, RN-FIN-004, RN-FIN-005, RN-FIN-007, RN-MAT-003, HU-FIN-004, HU-MAT-006, ADR-0034, ADR-0039 |

## Contexto

O Financeiro concede bolsas e descontos, recebe no balcão e corrige erros de baixa. A renúncia de receita precisa de controle, e o valor cobrado precisa ser explicável depois. Os limites legais de multa, juros e bloqueio de rematrícula dependem do Jurídico (AV-08).

## Decisão

1. **O desconto é concedido à matrícula**, por tipo (bolsa, irmãos, convênio ou comercial), em percentual, com período opcional e justificativa. Pode ser concedido antes da efetivação.
2. **A alçada considera o total dos descontos da matrícula**, e não só o novo. Acima de `finance.discount_approval_limit_pct` (20% por padrão), o desconto espera a Direção e não altera nenhuma parcela. O percentual do próprio desconto também é comparado, para que a regra "vale o maior" não esconda um valor alto.
3. **Quem pede não aprova o próprio pedido.**
4. **A acumulação fica no plano de pagamento**: vale só o maior (padrão), soma ou um sobre o resultado do outro. Trava com as demais condições (RN-FIN-001). O total nunca passa de 100%.
5. **Multa, juros e desconto de pontualidade ficam no plano** e são calculados na data do pagamento. Os juros são proporcionais aos dias corridos, sobre mês de 30 dias; multa e juros incidem sobre a parcela já com bolsas e descontos. A pontualidade é aplicada por último e só até o vencimento.
6. **Só há baixa integral.** O usuário confirma o total que viu; se ele mudou, a baixa é recusada (`amount_changed`). Dispensar multa e juros exige motivo.
7. **O pagamento nunca é alterado.** O estorno é um lançamento negativo ligado ao original, com motivo (RN-FIN-007).
8. **Parcela paga não é recalculada.** Se uma movimentação da matrícula reduzir o que era devido, ela fica marcada para revisão. A devolução do dinheiro acontece fora do sistema e é registrada como estorno.
9. **O bloqueio da rematrícula por débito** (RN-MAT-003) passa a consultar as parcelas vencidas em aberto do aluno, pela porta `FinancialStandingPort`. Continua desligado por padrão.

```mermaid
stateDiagram-v2
    [*] --> Pedido
    Pedido --> Aprovado: total até o limite
    Pedido --> Aguardando: total acima do limite
    Aguardando --> Aprovado: outra pessoa da Direção aprova
    Aguardando --> Recusado: com motivo
    Aprovado --> Encerrado: a partir de um mês, com motivo
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Alçada sobre o total da matrícula (escolhida)** | Dividir um desconto grande em vários pequenos não contorna o limite | O segundo desconto pequeno pode exigir aprovação |
| Alçada só sobre o novo desconto | Mais simples | Fácil de contornar |
| Encargos gravados todo dia na parcela | Consulta direta | Tarefa diária, e correção difícil quando a data do pagamento é anterior ao registro |
| Encargos em parâmetro da instituição | Um só lugar | Mudar o parâmetro alteraria contratos em vigor |
| Apagar ou editar a baixa errada | Menos registros | Perde a trilha e contraria a RN-FIN-007 |
| Aceitar pagamento parcial já | Atende acordos informais | Exige regra de abatimento e renegociação, previstas para o R2 (RF-FIN-009) |

## Consequências

- Uma escola em que uma só pessoa concede e aprova precisa de um segundo usuário para descontos acima do limite.
- A Direção decide descontos sem ver as parcelas dos alunos.
- Planos criados na C6.1 ficam sem multa, juros e pontualidade. Se já estiverem em uso, as condições estão travadas: é preciso criar outro plano.
- **A VALIDAR:** percentuais e base de cálculo de multa e juros, e bloqueio da rematrícula por qualquer parcela vencida (AV-08, Jurídico); limite de 20%; aprovação obrigatória por outra pessoa; pontualidade aplicada depois dos outros descontos; juros quando o vencimento cai em fim de semana ou feriado (hoje contam); desconto de irmãos lançado à mão, sem verificação automática.
- **Fora desta entrega:** desconto em valor fixo, correção monetária, pagamento parcial e acordo (R2); boleto, PIX e baixa automática (C6.3); evento `InstallmentOverdue` e régua de cobrança (C6.4).
