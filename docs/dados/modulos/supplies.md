# Módulo `supplies` — almoxarifado

Schema: **tenant**. Nível de detalhe: ER. Requisito: RF-SUP-001. Implementado no C10.5 ([almoxarifado.md](../../modulos/almoxarifado.md), [ADR-0057](../../adr/0057-almoxarifado-com-saldo-por-local-e-movimentos-imutaveis.md)); campos completos no [dicionário](../dicionario/supplies.md).

## ER

```mermaid
erDiagram
    STOCK_ITEM ||--o{ STOCK_LEVEL : saldos
    STOCK_LOCATION ||--o{ STOCK_LEVEL : saldos
    STOCK_ITEM ||--o{ STOCK_MOVEMENT : ""
    STOCK_LOCATION ||--o{ STOCK_MOVEMENT : ""
    SUPPLY_REQUEST ||--|{ SUPPLY_REQUEST_ITEM : itens
    STOCK_ITEM ||--o{ SUPPLY_REQUEST_ITEM : ""
    SUPPLY_REQUEST ||--o{ STOCK_MOVEMENT : entrega
    STOCK_ITEM { uuid id PK
        string name
        string category
        string measure
        bool is_active }
    STOCK_LOCATION { uuid id PK
        uuid unit_id
        string name
        bool is_active }
    STOCK_LEVEL { uuid id PK
        uuid item_id FK
        uuid location_id FK
        decimal quantity
        decimal minimum }
    STOCK_MOVEMENT { uuid id PK
        string kind
        uuid item_id FK
        uuid location_id FK
        uuid other_location_id FK
        uuid request_id FK
        decimal quantity
        decimal balance
        decimal unit_cost
        uuid recorded_by }
    SUPPLY_REQUEST { uuid id PK
        uuid unit_id
        string purpose
        string status
        uuid requested_by
        uuid decided_by
        string reason }
    SUPPLY_REQUEST_ITEM { uuid id PK
        uuid request_id FK
        uuid item_id FK
        decimal quantity
        decimal delivered }
```

## Entidades e justificativas

| Entidade | Finalidade | Observações |
|---|---|---|
| `StockItem` | Item de consumo da escola | Nome único, sem diferenciar maiúsculas |
| `StockLocation` | Local de guarda de uma unidade | Nome único na unidade |
| `StockLevel` | Saldo e mínimo do item no local | Nunca negativo, por restrição do banco |
| `StockMovement` | Variação do saldo | O sistema só acrescenta; índices por data e por local |
| `SupplyRequest` | Pedido de material | Guarda quem pediu e quem decidiu |
| `SupplyRequestItem` | Quantidade pedida e entregue | O item aparece uma vez por requisição |

Unidade e usuários são referenciados por UUID, sem FK entre módulos (ADR-0006). São dados pessoais: quem pediu, quem decidiu, quem registrou e os textos livres (finalidade, motivo e observação).
