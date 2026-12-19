# ADR-0027: Garantir a não sobreposição de períodos letivos no service, com bloqueio da unidade, em vez de restrição de exclusão no banco

| Campo | Valor |
|---|---|
| Status | Aceito (2026-12-19) |
| Data | 2026-12-19 |
| Decisores | Arquitetura |
| Requisitos relacionados | RN-NUC-001, RF-NUC-002, HU-NUC-002; ADR-0002 |

## Contexto

A RN-NUC-001 proíbe períodos letivos sobrepostos na mesma unidade e nível de ensino. O modelo de dados ([institution.md](../dados/modulos/institution.md)) previa uma `ExclusionConstraint` (`unit =`, `education_level =`, `daterange &&`). Essa restrição exige a extensão `btree_gist` em cada banco.

Situação dos ambientes:

- O PostgreSQL do CI (`postgres:16-alpine`) e o RDS têm a extensão.
- O PostgreSQL local sem Docker (`pgserver`, usado no modo `ALVORVIA_LOCAL_INMEMORY`) não traz as extensões do contrib.

Com a restrição, a migração falharia nesse ambiente, e o modo local deixaria de funcionar.

## Decisão

1. A sobreposição é verificada no service (`create_period`, `update_period`). Antes da verificação, a linha da unidade é bloqueada com `SELECT ... FOR UPDATE`. Isso serializa as alterações de períodos de uma mesma unidade, e duas transações concorrentes não passam juntas pela verificação.
2. A regra "um único período em andamento por unidade e nível" continua no banco, por restrição única parcial (`period_single_in_progress`), que não depende de extensão.
3. A violação responde `409` com o código `period_overlap`, como na HU-NUC-002.

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| `ExclusionConstraint` com `btree_gist` | Impede o modo local sem Docker. Seria a garantia mais forte. |
| Restrição condicional ao ambiente | Gera schemas diferentes entre ambientes e testes que não valem para produção. |
| Gatilho (trigger) PL/pgSQL | Regra de negócio escondida no banco, fora dos testes de unidade e da convenção de services (ADR-0004). |

## Consequências

- Escritas feitas fora do service, como SQL manual ou importação direta, não passam pela verificação. A importação de legado (C9) deve usar o service.
- O bloqueio vale por unidade. Alterações de períodos de unidades diferentes não se bloqueiam.
- Teste: `test_institution_api.py::test_period_overlap_and_grading_outside`.
- Reavaliar quando o ambiente local passar a ter `btree_gist`. Nesse caso, a restrição pode voltar como defesa adicional, sem mudar a API.
