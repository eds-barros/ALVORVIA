# ADR-0015: Usar Django 5.2 LTS, UUIDv7 e chave composta em tabelas particionadas

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Arquitetura |
| Requisitos relacionados | Seção 3 do prompt-mestre; ADR-0010; RNF-DES-01 |

## Contexto

O prompt-mestre define “Django 5”. Precisamos de suporte de longo prazo, de chaves primárias UUID com bom desempenho de índice e de tabelas particionadas (auditoria), cujo PostgreSQL exige que a chave de partição faça parte da chave primária.

## Decisão

1. Fixar **Django 5.2 LTS** (suporte de segurança até abril de 2028), com Python 3.12.
2. Chaves primárias **UUIDv7** geradas na aplicação (biblioteca `uuid6`, função `uuid7`), pois o Python 3.12 não possui `uuid.uuid7` nativo.
3. Em tabelas particionadas por data (ex.: `audit_entry`), usar **`CompositePrimaryKey("id", "occurred_at")`**, recurso introduzido no Django 5.2.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Django 5.0/5.1 | — | Sem LTS; 5.0 e 5.1 já fora de suporte |
| UUIDv4 | Nativo | Inserções aleatórias fragmentam índices B-tree |
| `BigAutoField` | Compacto, rápido | Enumerável (IDOR), conflitos em importação/merge entre ambientes |
| **UUIDv7** | Não enumerável e ordenado no tempo | 16 bytes; expõe o instante de criação (aceitável) |
| Particionamento sem PK composta (PK só no `id`) | Simples no Django | PostgreSQL não permite PK única que não inclua a chave de partição |

## Consequências

**Positivas**

- Suporte de segurança garantido durante o desenvolvimento do MVP.
- Índices mais compactos e inserções sequenciais.

**Negativas / custos**

- Migração para Django 6.x LTS planejada antes de abril de 2028.
- Models com PK composta têm limitações no admin e em algumas relações (aceitável para auditoria, que é somente leitura).

**Ações decorrentes**

- Registrar a versão em `pyproject.toml` com faixa `>=5.2,<5.3`.

## Referências

- Notas de lançamento do Django 5.2
- RFC 9562 (UUID versão 7)
