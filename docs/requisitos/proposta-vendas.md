# Proposta de regras: vendas da escola

| Campo | Valor |
|---|---|
| Status | **Proposta — nada foi programado** |
| Data | 2026-12-29 |
| Decisores | Product Owner, Direção, Contabilidade e Jurídico |

O ciclo C10.5 previa "estoque e vendas", mas não há requisito aprovado para vendas. Este documento propõe as regras. O código de requisito (sugestão: RF-SUP-007) só será criado após a aprovação.

## 1. Escopo sugerido

A escola vende uniforme, material didático e itens avulsos ao aluno ou ao responsável, no balcão da Secretaria. A venda baixa o estoque e registra o recebimento.

**Fora do escopo:** cantina, que tem requisito próprio (RF-SUP-006); loja no portal; venda a quem não é da escola; cartão pelo sistema.

## 2. Regras propostas

| Nº | Regra | Por quê |
|---|---|---|
| 1 | Só se vende item marcado como "à venda", com preço | Separa o material de consumo do que é vendido |
| 2 | O preço fica gravado na venda | Reajuste não altera o que já foi vendido |
| 3 | A venda baixa o estoque de um local, na mesma operação | Saldo e venda não divergem |
| 4 | Sem saldo, não há venda; encomenda fica para depois | Evita vender o que não existe |
| 5 | Toda venda é ligada a um aluno; paga o responsável financeiro ou quem estiver no balcão | Permite consultar por aluno |
| 6 | Recebimento no ato: dinheiro, PIX ou cartão na máquina da escola, com registro manual | Não depende do gateway |
| 7 | Desconto exige motivo e segue o limite que já vale para as mensalidades | Usa a mesma alçada da Direção |
| 8 | Venda não é alterada: cancela-se, com motivo, e o estoque volta | Mesmo princípio dos movimentos |
| 9 | Troca é cancelamento mais nova venda | Uma regra a menos |
| 10 | As vendas do dia entram no fluxo de caixa, em categoria própria | O caixa fica completo |

## 3. Decisões do Product Owner e da Direção

| Pergunta | Recomendação |
|---|---|
| A família pode pagar junto com a mensalidade? | Não na primeira versão. Mistura a venda com o contrato educacional e afeta multa, juros e inadimplência |
| Quem vende? | Secretaria e Financeiro |
| Quem cancela? | Financeiro. Se a venda for de outro dia, com aprovação da Direção |
| Uniforme tem tamanho? | Sim, como um item para cada tamanho ("Camiseta P", "Camiseta M") |

## 4. Pontos fiscais e legais: A VALIDAR

Nenhum destes pontos foi confirmado. As respostas podem mudar as regras acima.

**Contabilidade**

- A escola pode vender mercadoria com o CNPJ e as atividades registradas hoje?
- Qual documento fiscal é exigido, e quem o emite? O sistema não emite nota.
- Quais tributos incidem, e a venda precisa ser separada da receita de mensalidades?
- Como o estoque para revenda deve ser avaliado e por quanto tempo os documentos são guardados?

**Jurídico**

- Há limites para a escola exigir ou induzir a compra de uniforme e material nela mesma?
- Quais são os direitos de troca e de desistência na venda de balcão?

## 5. Recomendação

Consultar a Contabilidade antes de programar. A exigência de documento fiscal pode tornar necessária a integração com um emissor, e isso muda o tamanho do trabalho. Enquanto isso, a escola pode controlar o uniforme como item de estoque e registrar a saída com o nome do destino.
