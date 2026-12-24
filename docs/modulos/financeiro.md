# Financeiro essencial (C6)

Planos de pagamento, parcelas e cobrança. Decisão: [ADR-0039](../adr/0039-planos-de-pagamento-e-parcelas-recalculadas-pelo-historico.md). Dados: [finance](../dados/modulos/finance.md).

## 1. Entregas do C6

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C6.1** | App `finance`: planos, geração de parcelas e ajuste nas movimentações; telas | RF-FIN-001, RF-FIN-002, RF-FIN-014, RN-FIN-001, RN-FIN-002, RN-FIN-008, RN-MAT-005 — **Em revisão** |
| **C6.2** | Descontos e bolsas com alçada, encargos de atraso, baixa manual e estorno; bloqueio da rematrícula por débito | RF-FIN-003, RF-FIN-006, RF-MAT-011, RN-FIN-003 a 005, RN-FIN-007, RN-MAT-003 |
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
| `GET enrollments/{id}/` | `finance.installment.view` | Parcelas da matrícula |

Tudo exige o módulo `finance` contratado e respeita as unidades do perfil.

## 5. Telas

| Rota | Conteúdo |
|---|---|
| `/app/financeiro` | Parcelas com filtros, totais e ações (T-150) |
| `/app/financeiro/planos` | Planos, com simulação (T-152) |
| `/app/financeiro/pendentes` | Matrículas sem parcelas e geração em lote |
| `/app/matriculas/{id}` | Quadro "Parcelas" |
| `/app` | Pendência "matrículas sem parcelas" |

O item Financeiro do portal volta ao menu na C6.3, junto com a tela.
