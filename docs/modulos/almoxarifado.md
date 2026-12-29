# Almoxarifado (ciclo C10.5)

App `apps.supplies`, no schema do tenant. Módulo contratável `supplies` ("Almoxarifado"), desligado até a plataforma habilitar.

- Requisito: RF-SUP-001.
- Decisão: [ADR-0057](../adr/0057-almoxarifado-com-saldo-por-local-e-movimentos-imutaveis.md) (Proposto).
- Modelo de dados: [dados/modulos/supplies.md](../dados/modulos/supplies.md). Dicionário: [dados/dicionario/supplies.md](../dados/dicionario/supplies.md).
- Vendas: não implementadas. Ver a [proposta de regras](../requisitos/proposta-vendas.md).

## 1. O que foi entregue

| Entrega | API (`/api/v1/supplies/`) | Tela |
|---|---|---|
| Saldo por item e local, com totais | `stock/` | `/app/almoxarifado` |
| Estoque mínimo | `stock/minimum/` | `/app/almoxarifado` |
| Entrada, saída, transferência e contagem | `movements/` | `/app/almoxarifado` e `/app/almoxarifado/movimentos` |
| Itens e locais | `items/`, `items/{id}/`, `locations/`, `locations/{id}/` | `/app/almoxarifado/itens` e `/app/almoxarifado/locais` |
| Atender requisições | `requests/`, `requests/{id}/deliver/`, `requests/{id}/reject/` | `/app/almoxarifado/requisicoes` |
| Pedir material | `my-requests/`, `my-requests/options/`, `my-requests/{id}/cancel/` | `/app/almoxarifado/pedidos` e `/app/professor/material` |

## 2. Situações da requisição

```mermaid
stateDiagram-v2
    [*] --> Aguardando
    Aguardando --> Entregue: entregar tudo ou parte
    Aguardando --> Recusada: recusar com motivo
    Aguardando --> Cancelada: quem pediu desiste
```

## 3. Regras

- **Quantidade:** número inteiro, salvo em quilograma, litro e metro, que aceitam até três casas.
- **Saída e contagem** exigem destino ou motivo. **Transferência** gera dois movimentos, um em cada local.
- **Contagem:** informa-se o que foi contado, e o sistema calcula o ajuste.
- **Unidade de medida** não muda depois do primeiro movimento.
- **Item ou local com saldo** não pode ser desativado. Não há exclusão.
- **Repor:** o item aparece quando o saldo fica igual ou abaixo do mínimo. Mínimo zero desliga o alerta.
- **Requisição:** de 1 a 30 itens, para uma unidade que tenha local de estoque. O saldo só é conferido na entrega, e quem pede não o vê.
- **Entrega:** sai de um só local da unidade e encerra a requisição, mesmo parcial.
- **Auditoria:** cadastros, mínimos, movimentos e situação das requisições.

## 4. Códigos de erro

| Código | Quando |
|---|---|
| `insufficient_stock` | Saída, transferência ou entrega maior que o saldo |
| `stock_changed` | O saldo mudou durante a contagem |
| `request_closed` | Requisição já entregue, recusada ou cancelada |
| `item_not_found`, `location_not_found`, `request_not_found` | Registro inexistente ou de outra pessoa |
| `unit_out_of_scope` | Unidade fora do perfil |
| `validation_error` | Campo inválido, com a mensagem no campo |

## 5. Limitações

- Sem vendas e sem compras (RF-SUP-002). A entrada não gera conta a pagar nem usa o cadastro de fornecedores.
- O custo por unidade é só informativo: o sistema não calcula o valor do estoque.
- A data do movimento é a do registro; não há lançamento retroativo.
- Sem lote, validade, código de barras, exportação ou impressão.
- Sem aviso de estoque mínimo ou de requisição nova (DT-21), e sem resumo no Início.

## 6. Testes

`apps/supplies/tests/test_stock_api.py`, `frontend/src/components/__tests__/supplies.test.tsx` e `e2e/aparencia.spec.ts`.
