# Convenções de Modelagem

## 1. Nomenclatura

| Item | Convenção | Exemplo |
|---|---|---|
| Model | Inglês, singular, PascalCase | `GuardianshipLink` |
| Tabela | `db_table` explícito `<app>_<model_em_snake_case>` | `people_guardianship_link` (em vez do padrão `people_guardianshiplink`) |
| Campo | Inglês, snake_case | `birth_date` |
| Referência a outro módulo | Sufixo `_id`, `UUIDField` | `student_id` |
| Enum | `models.TextChoices`, valores em snake_case inglês, rótulos em pt-BR | `Status.ACTIVE = "active", "Ativo"` |
| Constraint | `<tabela_curta>_<descrição>` | `period_no_overlap` |
| Índice | `<tabela_curta>_<campos>_idx` | `person_name_idx` |

Todo model e campo de negócio recebe `verbose_name` em pt-BR e `db_comment` (Django 4.2+) com a descrição usada no dicionário de dados.

## 2. Base de models

Todos os models de negócio herdam de `core.models.BaseModel` (ver [core.md](modulos/core.md)):

| Campo | Tipo | Regra |
|---|---|---|
| `id` | `UUIDField` PK, UUIDv7 | Gerado na aplicação ([ADR-0015](../adr/0015-django-52-uuidv7.md)) |
| `created_at` / `updated_at` | `DateTimeField` (timestamptz, UTC) | Automáticos |
| `created_by` / `updated_by` | `UUIDField` nulo | `identity.User.id` do ator, preenchido pelo service via contexto; nulo para ações do sistema |

`SoftDeleteModel` acrescenta `deleted_at` e `deleted_by`, com `objects` excluindo deletados e `all_objects` sem filtro. Usado em entidades com obrigação de histórico (pessoas, matrículas, parcelas, turmas). Entidades puramente técnicas ou de associação usam exclusão física.

Constraints de unicidade em models com exclusão lógica são **parciais** (`condition=Q(deleted_at__isnull=True)`).

## 3. Tipos de dados

| Dado | Tipo | Observação |
|---|---|---|
| Dinheiro | `DecimalField(max_digits=12, decimal_places=2)` | Nunca `float`; arredondamento half-even (RN-FIN-008) |
| Percentual | `DecimalField(max_digits=7, decimal_places=4)` | `12.5000` = 12,5% |
| Nota | `DecimalField(max_digits=6, decimal_places=2)` | Escala definida pelo sistema de avaliação |
| Carga horária | `DecimalField(max_digits=7, decimal_places=2)` em horas | Hora-aula convertida pelo parâmetro de duração |
| Data/hora | `DateTimeField` (timestamptz) armazenado em UTC | Exibição em `America/Sao_Paulo` |
| Datas civis | `DateField` | Nascimento, vencimento, dias letivos |
| CPF | `CharField(11)` somente dígitos | Validação por dígito verificador; máscara na apresentação |
| CNPJ | `CharField(14)` | Preparado para CNPJ alfanumérico (letras maiúsculas e dígitos) — formato **A VALIDAR** com a norma da Receita Federal |
| CEP | `CharField(8)` | Somente dígitos |
| Telefone | `CharField(20)` em E.164 | `+5511999999999` |
| E-mail | `CharField(254)` normalizado em minúsculas | Unicidade com `Lower("email")` |
| Enum | `CharField` com `TextChoices` + `CheckConstraint` | Integridade também no banco |
| Estruturas flexíveis | `JSONField` | Somente para configuração/payload, nunca para dados consultados com frequência |
| Texto sensível de alto risco | `EncryptedTextField` | [ADR-0013](../adr/0013-criptografia-campos-sensiveis.md); não filtrável |

## 4. Referências entre módulos

Conforme [estrutura-apps.md §4](../arquitetura/estrutura-apps.md#4-regras-de-dependencia):

| Caso | Implementação |
|---|---|
| Dentro do mesmo app | `ForeignKey` física com `on_delete=PROTECT` (padrão) ou `CASCADE` apenas para composições |
| Para `institution.Unit` | `ForeignKey` física (exceção do ADR-0006) |
| Para `identity.User` (public) | `ForeignKey` física cross-schema com `PROTECT` |
| Entre outros módulos | `UUIDField` indexado (`student_id`, `section_id`), integridade validada pelo service dono via `interfaces.py`; remoções propagadas por evento |

Motivo: permite extrair módulos no futuro, evita migrações acopladas entre apps e mantém a regra “nunca importar models de outro módulo”.

## 5. Índices

- Toda FK e toda referência `_id` entre módulos é indexada.
- Índices compostos seguem o padrão de acesso dos selectors (filtro de escopo primeiro: `unit_id`, depois período).
- Busca textual de pessoas: índice GIN com `pg_trgm` sobre `unaccent(lower(full_name))` via função imutável.
- Tabelas de série temporal grandes (auditoria, outbox): BRIN em `occurred_at`/`created_at`.
- Índices novos em tabelas grandes são criados com `AddIndexConcurrently` (ver [política de migrações](politica-de-migracoes.md)).

## 6. Integridade no banco

Regras invariantes simples são duplicadas no banco como defesa em profundidade:

- `CheckConstraint` para enums, intervalos (`end_date >= start_date`), valores não negativos;
- `UniqueConstraint` (parcial quando aplicável);
- `ExclusionConstraint` (extensão `btree_gist`) para sobreposição de períodos;
- regras que dependem de outros agregados ou de parâmetros ficam **somente** nos services.

## 7. Extensões PostgreSQL

`btree_gist`, `pg_trgm` e `unaccent`. A extensão `citext` não é usada (e-mails são normalizados na aplicação). As extensões são criadas no schema `public` na migração inicial de `core` e ficam visíveis aos schemas de tenant via `search_path`.
