# Financeiro essencial (C6)

Planos de pagamento, parcelas e cobrança. Decisões: [ADR-0039](../adr/0039-planos-de-pagamento-e-parcelas-recalculadas-pelo-historico.md) e [ADR-0040](../adr/0040-descontos-com-alcada-encargos-e-baixa-por-lancamento.md). Dados: [finance](../dados/modulos/finance.md).

## 1. Entregas do C6

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C6.1** | App `finance`: planos, geração de parcelas e ajuste nas movimentações; telas | RF-FIN-001, RF-FIN-002, RF-FIN-014, RN-FIN-001, RN-FIN-002, RN-FIN-008, RN-MAT-005 — **Aprovado** |
| **C6.2** | Descontos e bolsas com alçada, encargos de atraso, baixa manual e estorno; bloqueio da rematrícula por débito | RF-FIN-003, RF-FIN-006, RF-MAT-011, RN-FIN-003 a 005, RN-FIN-007, RN-MAT-003 — **Em revisão** |
| **C6.3** | Gateway (boleto, PIX e webhook) e Financeiro no portal | RF-FIN-004, RF-FIN-005, RN-FIN-006, RN-FIN-010, ADR-0017 |
| **C6.4** | Régua de cobrança, saldos em aberto importados e inadimplência no painel | RF-FIN-008, RF-IMP-003 |

## 2. Fluxo

```mermaid
sequenceDiagram
    participant S as Secretaria
    participant E as enrollment
    participant F as finance
    participant U as Financeiro
    U->>F: cria o plano da série
    S->>E: efetiva a matrícula
    E->>F: EnrollmentConfirmed (outbox)
    F->>F: gera conta e parcelas (uma vez)
    S->>E: registra trancamento, retorno ou saída
    E->>F: evento da movimentação
    F->>E: histórico de movimentações
    F->>F: recalcula as parcelas
```

## 3. Regras

| Regra | Comportamento |
|---|---|
| RN-FIN-001 | Com parcelas geradas, as condições do plano travam (`plan_in_use`). |
| Um plano por série | Outro plano ativo na mesma unidade, período e série é recusado (`plan_level_conflict`). |
| RN-FIN-002 | Uma conta por matrícula. Só matrícula ativa gera parcelas. |
| RN-FIN-008 | A diferença do arredondamento fica na última parcela. |
| Vencimento | Em mês mais curto, vale o último dia. Nunca antes do dia da geração. |
| Entrada depois do início | Só as parcelas a partir do mês da matrícula (padrão) ou todas. Na geração manual, o Financeiro pode escolher o primeiro mês. |
| Saída e trancamento (RN-MAT-005) | `cancel_future` cancela os meses seguintes; `prorate` também cobra o mês por dias corridos, até a véspera; `keep` mantém tudo. |
| Retorno | As parcelas do mês do retorno em diante voltam, com vencimento a partir dessa data. |
| Transferência interna | Mantém os valores; a conta passa para a nova unidade. |
| Mudança manual | Vencimento e cancelamento exigem motivo e ficam na auditoria. Parcela cancelada à mão não volta sozinha. |
| Vencida | É a parcela em aberto com vencimento passado; não há situação própria no banco. |

### Descontos, encargos e baixa (C6.2)

| Regra | Comportamento |
|---|---|
| RN-FIN-003, alçada | Se o total de descontos da matrícula passar de `finance.discount_approval_limit_pct` (20%), o novo desconto espera a Direção. Quem pediu não aprova (`own_request`). |
| Acumulação | Definida no plano: vale só o maior (padrão), soma ou um sobre o resultado do outro. Nunca passa de 100%. |
| Bolsa integral | A parcela fica "Isenta". |
| Encerrar | Vale a partir de um mês. Parcelas pagas não mudam. |
| RN-FIN-004 | O desconto de pontualidade vale até o vencimento, depois dos outros descontos. |
| RN-FIN-005 | Multa única e juros por dia corrido (mês de 30 dias), sobre a parcela já com descontos. |
| Baixa | Só integral. O total confirmado precisa ser o calculado pelo servidor (`amount_changed`). Dispensar encargos exige motivo. |
| RN-FIN-007 | O estorno é um lançamento negativo, com motivo. A parcela volta a ficar em aberto. |
| Saída depois do pagamento | A parcela paga fica como "Revisar devolução". O sistema não devolve dinheiro. |
| RN-MAT-003 | Com `enrollment.block_re_enrollment_with_debt` ligado, qualquer parcela vencida em aberto do aluno bloqueia a rematrícula online. |

Exemplo: parcela de R$ 1.000,00 paga 10 dias depois do vencimento, com multa de 2% e juros de 1% ao mês, custa R$ 1.023,33. Os percentuais são exemplo, e não limite legal (AV-08).

## 4. API (`/api/v1/finance/`)

| Rota | Permissão | O que faz |
|---|---|---|
| `GET options/` | `finance.plan.manage` | Unidades, períodos e séries para o plano |
| `GET`, `POST plans/`; `GET`, `PUT`, `DELETE plans/{id}/` | `finance.plan.manage` | Planos de pagamento |
| `POST plans/preview/` | `finance.plan.manage` | Simula as parcelas |
| `GET installments/` | `finance.installment.view` | Parcelas paginadas, com totais do filtro (`q`, `unit`, `status`, `due_from`, `due_to`) |
| `POST installments/{id}/due-date/`, `POST installments/{id}/cancel/` | `finance.installment.manage` | Muda o vencimento; cancela |
| `GET pending/` | `finance.installment.view` | Matrículas ativas sem parcelas |
| `POST generate/` | `finance.installment.manage` | Gera parcelas (até 200 matrículas, `start_month` opcional) |
| `GET enrollments/{id}/` | `finance.installment.view` | Parcelas e descontos da matrícula |
| `GET installments/{id}/quote/?on=` | `finance.payment.manage` | Valor da parcela em uma data |
| `POST installments/{id}/payment/`, `POST installments/{id}/reversal/` | `finance.payment.manage` | Registra o pagamento; estorna |
| `GET`, `POST discount-types/`; `PUT discount-types/{id}/` | `finance.plan.manage` | Tipos de desconto |
| `POST enrollments/{id}/discounts/`; `POST discounts/{id}/revoke/` | `finance.discount.grant` | Concede; encerra |
| `GET discounts/` | `finance.installment.view` ou `finance.discount.approve` | Descontos, com filtro `status` |
| `POST discounts/{id}/decision/` | `finance.discount.approve` | Aprova ou recusa |

Tudo exige o módulo `finance` contratado e respeita as unidades do perfil.

## 5. Telas

| Rota | Conteúdo |
|---|---|
| `/app/financeiro` | Parcelas com filtros, totais e ações (T-150); registrar pagamento e estornar (T-153) |
| `/app/financeiro/descontos` | Descontos concedidos e aprovação (T-154). A Direção chega pelo item "Aprovar descontos" |
| `/app/financeiro/descontos/tipos` | Tipos de desconto |
| `/app/financeiro/planos` | Planos, com simulação (T-152) |
| `/app/financeiro/pendentes` | Matrículas sem parcelas e geração em lote |
| `/app/matriculas/{id}` | Quadros "Bolsas e descontos" e "Parcelas" |
| `/app` | Pendências "matrículas sem parcelas" e "descontos aguardando aprovação" |

O item Financeiro do portal volta ao menu na C6.3, junto com a tela.
