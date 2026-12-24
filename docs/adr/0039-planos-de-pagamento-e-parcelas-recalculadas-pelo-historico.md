# ADR-0039: Gerar as parcelas na efetivação da matrícula e recalculá-las pelo histórico de movimentações

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-24 |
| Decisores | Arquitetura, Product Owner, Financeiro |
| Requisitos relacionados | RF-FIN-001, RF-FIN-002, RF-FIN-014, RN-FIN-001, RN-FIN-002, RN-FIN-008, RN-MAT-005, HU-FIN-001, ADR-0005, ADR-0032, ADR-0035 |

## Contexto

A matrícula efetivada precisa virar cobrança sem trabalho manual, e a cobrança precisa acompanhar transferência, trancamento, reingresso e cancelamento. Os eventos chegam pelo outbox (ADR-0005), que pode reentregá-los ou entregá-los fora de ordem. As condições vendidas à família não podem mudar depois da matrícula. As regras de cobrança na saída dependem do contrato da escola e da assessoria jurídica (AV-08).

## Decisão

1. **O plano de pagamento** (`PaymentPlan`) vale para uma unidade, um período e uma ou mais séries. **Cada série tem um só plano ativo** por unidade e período, garantido por restrição no banco.
2. **As condições travam** na primeira matrícula que usa o plano (RN-FIN-001). Depois disso, só mudam o nome, a situação e as séries. Para outras condições, cria-se outro plano.
3. **As parcelas nascem do evento `EnrollmentConfirmed`**, uma única vez por matrícula (`EnrollmentAccount` com matrícula única). O responsável financeiro é copiado nesse momento.
4. **A diferença do arredondamento vai para a última parcela** (RN-FIN-008): R$ 10.000,00 em 12 vezes dá 11 de R$ 833,33 e uma de R$ 833,37.
5. **Nenhuma parcela nasce vencida**: o vencimento nunca é anterior ao dia da geração.
6. **As regras de entrada e saída ficam no plano**, e não em parâmetro geral: quem entra depois do início paga só as restantes (padrão) ou todas; na saída definitiva e no trancamento, as parcelas dos meses seguintes são canceladas (padrão), o mês é cobrado pelos dias ou tudo é mantido.
7. **A cada movimentação, as parcelas são recalculadas a partir de todo o histórico**, por uma função pura. O resultado não depende da ordem nem da repetição dos eventos.
8. **O que o Financeiro cancelou à mão não é refeito** pelo recálculo.
9. **Sem plano, a matrícula não falha**: entra na lista "Matrículas sem parcelas", com geração individual ou em lote e escolha do primeiro mês cobrado.
10. **O valor da parcela não é editável.** Mudam o vencimento e o cancelamento, sempre com motivo. Descontos entram na C6.2.

```mermaid
flowchart LR
    M[Matrícula efetivada] -- EnrollmentConfirmed --> G{Há plano ativo<br/>para a série?}
    G -- sim --> P[Conta e parcelas]
    G -- não --> F[Matrículas sem parcelas]
    F -- plano criado e<br/>Financeiro gera --> P
    V[Trancamento, retorno,<br/>transferência, cancelamento] -- eventos --> R[Recalcular pelo<br/>histórico completo]
    R --> P
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Recalcular pelo histórico (escolhida)** | Mesmo resultado com eventos repetidos ou fora de ordem; fácil de testar | Lê todas as movimentações da matrícula a cada evento |
| Aplicar o efeito de cada evento | Menos leitura | Evento repetido ou atrasado deixa valor errado |
| Regra de saída em parâmetro da instituição | Um só lugar | Mudar o parâmetro alteraria contratos já assinados |
| Vários planos ativos por série, à escolha da família | Flexível | Exige escolher o plano na matrícula e no portal; fica A VALIDAR |
| Gerar parcelas na própria transação da matrícula | Resultado imediato | Matrícula passaria a depender do Financeiro |

## Consequências

- Uma matrícula feita antes do plano, ou antes de contratar o módulo, precisa da geração manual; o painel de início avisa.
- Na troca de unidade, os valores são mantidos e só a unidade da conta muda.
- Enquanto não houver baixa (C6.2), toda parcela vencida aparece em aberto, mesmo se a família pagou.
- **A VALIDAR:** um só plano ativo por série; regra de quem entra depois do início; regras de cancelamento, transferência e trancamento frente ao contrato e à Lei 9.870/1999 (AV-08, Jurídico); valor na troca de unidade; vencimento em fim de semana ou feriado (hoje não é deslocado); primeira parcela no ato (UX-Q05); permissões do Administrador no Financeiro.
- **Fora desta entrega:** descontos, encargos e baixa (C6.2); boleto, PIX e portal (C6.3); régua de cobrança e saldos importados (C6.4).
