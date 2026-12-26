# ADR-0047: Manter um plano principal por série e oferecer outros como opção na rematrícula

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-26) |
| Data | 2026-12-26 |
| Decisores | Arquitetura, Product Owner, Financeiro |
| Requisitos relacionados | RF-POR-005, RF-MAT-007, HU-MAT-004, RN-FIN-001, RN-FIN-002, ADR-0024, ADR-0033, ADR-0039 |

## Contexto

Na tela T-422, a família escolhe o plano de pagamento da rematrícula. O ADR-0039 permite um só plano ativo por série, então não havia o que escolher, e a família pedia a rematrícula sem ver os valores. A escolha acontece semanas antes da efetivação, que é quando as parcelas nascem. Nesse intervalo, o plano não pode mudar.

## Decisão

1. **O plano principal continua único por série, unidade e período,** garantido pelo banco. Ele vale quando ninguém escolhe: matrícula pela Secretaria e pré-matrícula.
2. **Um plano pode ser marcado como opção** (`is_option`). As opções não têm limite, aparecem ao lado do principal na rematrícula pelo portal e só valem se forem escolhidas.
3. **A escolha fica na matrícula** (`payment_plan_id`). Com plano para a série, escolher é obrigatório; com um só, a tela mostra os valores e não pede escolha.
4. **O plano escolhido trava como o plano com parcelas.** Mudam só o nome, o uso, a situação e as séries. Se for desativado depois, ainda vale para quem o escolheu. O cancelamento da matrícula o libera.
5. **O pedido leva a versão do plano que a família viu.** Se o Financeiro o alterou nesse meio-tempo, o pedido é recusado (`payment_plan_changed`), e a tela mostra os valores novos.
6. **Os valores mostrados saem da mesma conta que gera as parcelas,** como se a matrícula fosse efetivada hoje, sem bolsas e descontos.
7. **O contrato pode citar o plano** (`plano_nome`, `plano_valor_total`, `plano_parcelas` e `plano_vencimentos`). Usar um desses campos fixa o plano principal na matrícula que ainda não tem escolha.
8. **`enrollment` consulta os planos por uma porta** (`PaymentPlanPort`), porque `finance` já depende de `enrollment`. Sem o módulo Financeiro, a rematrícula segue como antes.

```mermaid
sequenceDiagram
    participant R as Responsável
    participant E as enrollment
    participant F as finance
    R->>E: abre a rematrícula
    E->>F: planos da série (porta)
    F-->>R: principal e opções, com parcelas e versão
    R->>E: turma, plano e versão
    E->>F: trava o plano e confere a versão
    E->>E: matrícula pendente com o plano
    Note over F: condições travadas
    E->>F: EnrollmentConfirmed
    F->>F: parcelas pelo plano escolhido
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Principal único e opções (escolhida)** | A Secretaria não precisa escolher; o que existe continua igual | Dois conceitos na tela do plano |
| Vários planos ativos, sem principal | Um conceito só | Toda matrícula passaria a exigir escolha; os planos atuais ficariam ambíguos |
| Uma variação de parcelas dentro do plano | Menos cadastros | Desconto à vista, multa e regras de saída também mudam por plano |
| Copiar as condições para a matrícula | O plano nunca trava | Duplica o plano e a conta das parcelas |

**Recomendação:** manter a escolhida.

## Consequências

- Todo plano ativo da série passa a mostrar os valores às famílias durante a campanha.
- Para trocar o plano depois do pedido, a Secretaria cancela a matrícula pendente e a família pede de novo.
- A Secretaria não escolhe opção ao matricular pelo backoffice.
- Se a escola demorar a efetivar, os primeiros vencimentos mudam, e os meses anteriores podem deixar de ser cobrados, conforme o plano. O contrato cita as datas do dia em que foi gerado. **A VALIDAR — Jurídico.**
- Quais planos oferecer e se a família deve escolher são decisões da escola (**A VALIDAR — Product Owner e Financeiro**).
