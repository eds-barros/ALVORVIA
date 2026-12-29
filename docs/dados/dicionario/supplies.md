<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `supplies`

Schema: **tenant** · App: `apps.supplies`

## `supplies_item` — StockItem

Itens do almoxarifado

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `name` | `name` | CharField(120) | não | não | — | Não pessoal | não | Nome do item |
| `category` | `category` | CharField(60) | não | não | — | Não pessoal | não | Categoria, ex.: Limpeza |
| `measure` | `measure` | CharField(5) | não | não | — | Não pessoal | não | Unidade de medida |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Disponível para entradas e requisições |

**Restrições e índices**

- Restrição `supplies_item_name_uniq` (UniqueConstraint): Lower(F(name))

## `supplies_level` — StockLevel

Saldo por item e local

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `item` | `item_id` | FK → supplies.StockItem | não | não | — | Não pessoal | não | Item |
| `location` | `location_id` | FK → supplies.StockLocation | não | não | — | Não pessoal | não | Local |
| `quantity` | `quantity` | DecimalField | não | não | `0` | Não pessoal | não | Saldo atual |
| `minimum` | `minimum` | DecimalField | não | não | `0` | Não pessoal | não | Estoque mínimo; zero = sem alerta |

**Restrições e índices**

- Restrição `supplies_level_uniq` (UniqueConstraint): item, location
- Restrição `supplies_level_not_negative` (CheckConstraint):  — condição: `(AND: ('minimum__gte', 0), ('quantity__gte', 0))`

## `supplies_location` — StockLocation

Locais de estoque

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit |
| `name` | `name` | CharField(80) | não | não | — | Não pessoal | não | Nome do local |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Disponível para movimentos |

**Restrições e índices**

- Restrição `supplies_location_name_uniq` (UniqueConstraint): F(unit_id), Lower(F(name))

## `supplies_movement` — StockMovement

Movimentos do estoque

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `kind` | `kind` | CharField(10) | não | não | — | Não pessoal | não | Tipo |
| `item` | `item_id` | FK → supplies.StockItem | não | não | — | Não pessoal | não | Item |
| `location` | `location_id` | FK → supplies.StockLocation | não | não | — | Não pessoal | não | Local que mudou de saldo |
| `other_location` | `other_location_id` | FK → supplies.StockLocation | sim | não | — | Não pessoal | não | O outro lado da transferência |
| `request` | `request_id` | FK → supplies.SupplyRequest | sim | não | — | Não pessoal | não | Requisição atendida |
| `quantity` | `quantity` | DecimalField | não | não | — | Não pessoal | não | Variação do saldo; negativa nas saídas |
| `balance` | `balance` | DecimalField | não | não | — | Não pessoal | não | Saldo do local depois do movimento |
| `unit_cost` | `unit_cost` | DecimalField | sim | não | — | Não pessoal | não | Custo unitário informado na entrada |
| `document_number` | `document_number` | CharField(60) | não | não | — | Não pessoal | não | Número da nota, na entrada |
| `note` | `note` | CharField(300) | não | não | — | Pessoal | não | Destino, motivo ou observação |
| `recorded_by` | `recorded_by` | UUIDField | não | não | — | Pessoal | não | identity.User que registrou |

**Restrições e índices**

- Restrição `supplies_movement_quantity` (CheckConstraint):  — condição: `(AND: (NOT (AND: ('quantity', 0))), ('balance__gte', 0))`
- Índice `supplies_movement_loc_idx`: location, -created_at, -id
- Índice `supplies_movement_date_idx`: -created_at, -id

## `supplies_request` — SupplyRequest

Requisições de material

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit que atende |
| `purpose` | `purpose` | CharField(200) | não | não | — | Pessoal | não | Para que será usado |
| `status` | `status` | CharField(10) | não | não | `SupplyRequest.Status.PENDING` | Não pessoal | não | Situação |
| `requested_by` | `requested_by` | UUIDField | não | não | — | Pessoal | não | identity.User que pediu |
| `decided_by` | `decided_by` | UUIDField | sim | não | — | Pessoal | não | identity.User que entregou ou recusou |
| `decided_at` | `decided_at` | DateTimeField | sim | não | — | Não pessoal | não | Momento da entrega, recusa ou desistência |
| `reason` | `reason` | CharField(500) | não | não | — | Pessoal | não | Motivo da recusa |

## `supplies_request_item` — SupplyRequestItem

Itens das requisições

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `request` | `request_id` | FK → supplies.SupplyRequest | não | não | — | Não pessoal | não | Requisição |
| `item` | `item_id` | FK → supplies.StockItem | não | não | — | Não pessoal | não | Item |
| `quantity` | `quantity` | DecimalField | não | não | — | Não pessoal | não | Quantidade pedida |
| `delivered` | `delivered` | DecimalField | não | não | `0` | Não pessoal | não | Quantidade entregue |

**Restrições e índices**

- Restrição `supplies_request_item_uniq` (UniqueConstraint): request, item
- Restrição `supplies_request_item_range` (CheckConstraint):  — condição: `(AND: ('delivered__gte', 0), ('delivered__lte', F(quantity)), ('quantity__gt', 0))`
