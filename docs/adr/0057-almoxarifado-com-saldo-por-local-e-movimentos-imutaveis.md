# ADR-0057: Controlar o almoxarifado por saldo em cada local, com movimentos que não se alteram

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-29 |
| Decisores | Arquitetura, Product Owner, Direção e Secretaria da escola piloto |
| Requisitos relacionados | RF-SUP-001; ADR-0006, ADR-0052 |

## Contexto

O almoxarifado estava previsto para a R3 e foi antecipado pelo Product Owner. O requisito pede itens, estoque por local, entradas, saídas, requisições e estoque mínimo. Nem toda escola vai usar o recurso, e quem pede material não é quem cuida do estoque.

## Decisão

1. **App próprio, `supplies`, e módulo contratável à parte,** "Almoxarifado". Não vem ligado para nenhuma escola.
2. **O item é da escola; o saldo é de cada local.** O local pertence a uma unidade e segue o escopo dela.
3. **O saldo só muda junto com um movimento,** na mesma transação. O movimento guarda o saldo resultante e não pode ser alterado nem excluído pelo sistema.
4. **Erro se corrige com uma contagem,** com motivo. A contagem é recusada se o saldo mudou enquanto a pessoa contava.
5. **O saldo nunca fica negativo.** A regra vale no serviço e no banco, inclusive com duas saídas ao mesmo tempo.
6. **A requisição não tem etapa de aprovação.** Quem cuida do estoque entrega ou recusa, com motivo.
7. **A entrega parcial encerra a requisição.** O que faltou é pedido de novo.
8. **Vendas ficam fora.** Não há requisito aprovado; as regras estão em [proposta](../requisitos/proposta-vendas.md).

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Saldo por local, com movimento imutável (recomendada)** | Saldo rápido de consultar e histórico confiável | Corrigir exige um movimento a mais |
| Calcular o saldo somando os movimentos | Uma só fonte | Lento com volume; difícil impedir saldo negativo |
| Permitir editar ou excluir movimentos | Correção simples | Perde-se o histórico, e o saldo antigo deixa de bater |
| Manter a requisição aberta até entregar tudo | Quem pediu não pede de novo | Acumula pedidos antigos que ninguém encerra |

## Consequências

**Positivas**

- Cada variação do saldo tem autor, data, motivo e, quando houver, a requisição atendida.
- A equipe pede material sem ver o estoque.

**Negativas / custos**

- A compra é lançada duas vezes: a entrada aqui e a conta em Contas a pagar. As compras (RF-SUP-002) não foram feitas.
- Quem cuida do estoque pode atender o próprio pedido. Fica registrado, mas não é bloqueado.
- Ninguém é avisado quando um item chega ao mínimo ou quando há requisição nova (DT-21).

**A VALIDAR:** quem cuida, consulta e pede (Product Owner); atender o próprio pedido e a falta de aprovação (Direção); Secretaria de uma só unidade alterar os itens da escola inteira (Product Owner); valor e guarda contábil do estoque (Contabilidade).

## Referências

- [Módulo de almoxarifado](../modulos/almoxarifado.md)
