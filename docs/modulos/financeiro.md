# Financeiro

Planos de pagamento, parcelas e cobrança. Decisões: [ADR-0039](../adr/0039-planos-de-pagamento-e-parcelas-recalculadas-pelo-historico.md), [ADR-0040](../adr/0040-descontos-com-alcada-encargos-e-baixa-por-lancamento.md), [ADR-0041](../adr/0041-cobranca-no-gateway-acompanha-a-parcela.md), [ADR-0042](../adr/0042-regua-de-cobranca-por-responsavel-e-etapa.md), [ADR-0043](../adr/0043-saldos-importados-como-parcelas-sem-matricula.md), [ADR-0047](../adr/0047-plano-principal-e-opcoes-escolhidas-na-rematricula.md) e [ADR-0052](../adr/0052-contas-a-pagar-com-alcada-por-lancamento.md). Integração: [Asaas](../arquitetura/integracoes/asaas.md). Dados: [finance](../dados/modulos/finance.md).

## 1. Entregas

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C6.1** | App `finance`: planos, geração de parcelas e ajuste nas movimentações; telas | RF-FIN-001, RF-FIN-002, RF-FIN-014, RN-FIN-001, RN-FIN-002, RN-FIN-008, RN-MAT-005 — **Aprovado** |
| **C6.2** | Descontos e bolsas com alçada, encargos de atraso, baixa manual e estorno; bloqueio da rematrícula por débito | RF-FIN-003, RF-FIN-006, RF-MAT-011, RN-FIN-003 a 005, RN-FIN-007, RN-MAT-003 — **Aprovado** |
| **C6.3** | Gateway (boleto, PIX e webhook) e Financeiro no portal | RF-FIN-004, RF-FIN-005, RN-FIN-006, RN-FIN-010, RF-POR-003, ADR-0017, ADR-0041 — **Aprovado** |
| **C6.4** | Régua de cobrança, saldos em aberto importados e inadimplência no painel | RF-FIN-008, RF-IMP-003, RN-FIN-009, ADR-0042, ADR-0043 — **Aprovado** |
| **C10.1** | Contas a pagar, fornecedores, categorias de despesa e fluxo de caixa | RF-FIN-010 em parte, RN-FIN-007, ADR-0052 — aguardando aprovação |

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
| RN-FIN-001 | Com parcelas geradas ou escolhido por uma família, as condições do plano travam (`plan_in_use`). |
| Um plano principal por série | Outro plano principal ativo na mesma unidade, período e série é recusado (`plan_level_conflict`). |
| Opções (C8.2) | O plano marcado como opção aparece ao lado do principal na rematrícula pelo portal e só vale se for escolhido ([ADR-0047](../adr/0047-plano-principal-e-opcoes-escolhidas-na-rematricula.md)). |
| Plano da matrícula | O escolhido, mesmo que já desativado; sem escolha, o principal da série. |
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

### Cobrança no gateway (C6.3)

| Situação | Comportamento |
|---|---|
| Emissão | Automática, `finance.charge_lead_days` dias antes do vencimento (10), ou a pedido do Financeiro e da família. |
| A parcela muda | A cobrança antiga é cancelada no gateway e outra é emitida. |
| Parcela vencida sem cobrança | Só PIX, com o valor de hoje. Vale no mesmo dia. |
| Pagamento com o valor certo | Baixa automática e aviso a quem paga. |
| Valor diferente, parcela fechada ou devolução | "Pagamento a conferir": o Financeiro aceita ou dispensa, com motivo. |
| Valor menor que o devido | Não vira baixa parcial. |
| Aviso perdido | A consulta diária ao gateway encontra o pagamento. |
| Pagador sem CPF | A emissão falha e aparece em "Cobranças a resolver". |

As rotinas `finance-process-charges` (60 s) e `finance-issue-charges` (1 h) rodam no Celery beat. O gateway "Demonstração" só existe fora de produção e permite simular o pagamento.

### Régua de cobrança (C6.4)

| Situação | Comportamento |
|---|---|
| Etapas | Até 10, de 30 dias antes a 90 dias depois do vencimento. A sugerida nasce desligada. |
| Agrupamento | Uma mensagem por responsável e etapa, com todas as parcelas dela. |
| Horário (RN-FIN-009) | `finance.dunning_start_hour` (9), `finance.dunning_end_hour` (18) e `finance.dunning_weekdays_only` (sim). **A VALIDAR** |
| Fim de semana | O aviso de vencimento sai antes; o de atraso, na segunda-feira. |
| Etapa perdida | Ainda sai por 3 dias, se nenhuma etapa mais nova saiu. |
| Vencimento alterado | A régua recomeça para a parcela. |
| Pagamento em conferência | A parcela fica fora da régua. |
| Sem acesso ao portal ou lembretes desligados | Nada é enviado, e o motivo aparece na tela. |
| Lembrete manual | Só para quem tem parcela vencida; um por dia; no horário de contato. |

A rotina `finance-send-reminders` roda a cada hora no Celery beat. A notificação no celular não cita cobrança nem aluno.

### Inadimplência (C6.4)

| Medida | Como é calculada |
|---|---|
| Total vencido e faixas | Parcelas em aberto com vencimento passado, já com descontos, sem multa e juros: 1 a 30, 31 a 60, 61 a 90 e mais de 90 dias. |
| Com multa e juros | O mesmo cálculo da baixa, na data de hoje. |
| Taxa | Valor vencido e não pago ÷ valor que venceu nos últimos 12 meses, sem os saldos importados. Definição **A VALIDAR** com o Financeiro. |

### Saldos importados (C6.4)

O saldo de outro sistema vira uma parcela sem matrícula, pelo valor informado e sem encargos novos. Recebe, estorna, cobra, aparece no portal e conta para o bloqueio da rematrícula como as demais. Planilha e validação: [importacao.md](importacao.md#7-saldos-em-aberto-c64).

### Contas a pagar e fluxo de caixa (C10.1)

| Situação | Comportamento |
|---|---|
| Lançamento | Uma conta, o mesmo valor repetido por até 24 meses ou um valor dividido em parcelas mensais. |
| Alçada | Se o total do lançamento passar de `finance.payable_approval_limit` (R$ 1.000), as contas esperam a Direção. **A VALIDAR** |
| Quem decide | Nunca quem lançou (`own_request`). A decisão vale para as contas pendentes do lançamento na mesma unidade. |
| O valor mudou na tela | A decisão e o pagamento são recusados (`amount_changed`). |
| Alteração | Só enquanto a conta não foi paga. Mudar valor, fornecedor ou unidade refaz a análise da alçada. |
| Conta recusada | Pode ser corrigida e volta para a análise. |
| Documento repetido | A mesma nota do mesmo fornecedor pede confirmação (`duplicate_document`). |
| Pagamento | Integral, com desconto, multa e juros informados. O sistema não movimenta dinheiro. |
| Estorno | Lançamento negativo, com motivo. A conta volta a ficar em aberto. |
| Cancelamento | Com motivo; pode alcançar as contas seguintes do lançamento. As pagas não mudam. |
| Fornecedor | Vale para a escola inteira. CNPJ ou CPF é opcional e único. Dados bancários não são guardados. |

No fluxo de caixa, o realizado usa a data do pagamento e o previsto, o vencimento do que segue em aberto, inclusive as contas que aguardam aprovação. O saldo é o do mês e não inclui o dinheiro que já estava no banco. O que venceu antes dos seis meses mostrados não aparece. Nas despesas por categoria vale o valor da conta, pelo mês da despesa.

Conciliação bancária (OFX e CNAB), centros de custo, orçamento e DRE seguem na R2.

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
| `POST installments/{id}/charge/` | `finance.payment.manage` | Emite boleto e PIX |
| `GET charges/attention/`; `POST charges/{id}/resolution/` | `finance.payment.manage` | Cobranças a resolver; aceita ou dispensa |
| `POST charges/{id}/simulate/` | `finance.payment.manage` | Simula o pagamento (só no gateway de demonstração) |
| `GET`, `PUT gateway/` | `finance.gateway.manage` | Conta do gateway. A chave nunca é devolvida |
| `GET delinquency/` | `finance.delinquency.view` | Inadimplência por responsável, com faixas e taxa (`q`, `unit`) |
| `GET monthly/` | `finance.delinquency.view` | Previsto (vencimento no mês) e recebido (pagamento menos estorno) dos últimos seis meses, para o gráfico do Início |
| `POST delinquency/{payer_id}/reminder/` | `finance.dunning.manage` | Envia o lembrete manual |
| `GET dunning/`; `POST dunning/steps/`; `PUT`, `DELETE dunning/steps/{id}/`; `POST dunning/suggested/` | `finance.dunning.manage` | Régua, horário e resultado de 30 dias; etapas; régua sugerida |
| `GET portal/students/{id}/installments/`; `GET portal/installments/{id}/`; `POST portal/installments/{id}/charge/` | Ser o responsável financeiro | Parcelas no portal; gera PIX e boleto |
| `GET`, `POST payables/`; `PUT payables/{id}/` | `finance.payable.view`; `finance.payable.manage` | Contas, com totais do filtro (`q`, `unit`, `category`, `status`, `due_from`, `due_to`); lança; altera |
| `GET payables/options/` | `finance.payable.manage` | Unidades com o limite, fornecedores e categorias ativos |
| `POST payables/{id}/decision/` | `finance.payable.approve` | Aprova ou recusa |
| `POST payables/{id}/payment/`, `.../reversal/`, `.../cancel/` | `finance.payable.manage` | Registra o pagamento; estorna; cancela |
| `GET`, `POST suppliers/`; `PUT suppliers/{id}/`; o mesmo em `expense-categories/` | `finance.payable.view`; `finance.payable.manage` | Fornecedores e categorias |
| `GET cash-flow/` | `finance.cashflow.view` | Fluxo de caixa de seis meses (`unit`) |
| `GET reports/payables/` | `finance.report.export` e `finance.payable.view` | Exporta as contas em Excel ou PDF |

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
| `/app` | Pendências "matrículas sem parcelas", "descontos aguardando aprovação" "parcelas vencidas há mais de 30 dias", "contas aguardando aprovação" e "contas a pagar vencidas"; indicador "Em atraso" |
| `/app/financeiro/cobrancas` | Cobranças a resolver |
| `/app/financeiro/gateway` | Conta do gateway |
| `/app/financeiro/inadimplencia` | Responsáveis em atraso, faixas, taxa e lembrete (T-151) |
| `/app/financeiro/regua` | Etapas da régua e resultado dos últimos 30 dias (T-157) |
| `/app/financeiro/saldos` | Importação de saldos (T-158); o relatório do lote é o mesmo da T-181 |
| `/app/financeiro/contas-a-pagar` | Contas com filtros, totais, aprovação, pagamento e exportação |
| `/app/financeiro/contas-a-pagar/fornecedores`, `/app/financeiro/contas-a-pagar/categorias` | Cadastros |
| `/app/financeiro/fluxo-de-caixa` | Gráfico, tabela por mês e despesas por categoria |
| `/portal/financeiro`, `/portal/financeiro/{id}` | Parcelas de quem paga; PIX e boleto com botão de copiar (T-410, T-411) |
