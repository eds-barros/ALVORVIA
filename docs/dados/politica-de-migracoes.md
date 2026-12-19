# Política de Migrações

## 1. Princípios

1. **Reversíveis**: toda migração tem operação reversa; `RunPython` sempre com `reverse_code` (ou `noop` justificado no PR). RNF-QUA-05.
2. **Sem perda de dados**: remoção de coluna/tabela só após período de depreciação (expand/contract).
3. **Compatíveis com a versão anterior** do código (deploy rolling): o código N-1 deve funcionar com o schema N.
4. **Idênticas em todos os tenants**: nenhuma migração condicional por tenant; diferenças por tenant são dados (parâmetros), não schema.
5. **Rápidas**: migrações de schema não podem fazer varredura de tabela grande; transformações de dados volumosas são tarefas Celery por tenant.

## 2. Expand / contract

| Mudança | Release N (expand) | Release N+1 (contract) |
|---|---|---|
| Renomear campo | Adicionar novo campo; código grava nos dois e lê do novo com fallback; backfill assíncrono | Remover campo antigo |
| Tornar campo obrigatório | Adicionar nulo + default na aplicação; backfill | `NOT NULL` após verificação (`ADD CONSTRAINT ... NOT VALID` + `VALIDATE CONSTRAINT`) |
| Remover campo | Código deixa de usar; `SeparateDatabaseAndState` remove do state | Remover coluna |
| Trocar tipo | Novo campo + backfill | Remover antigo |

## 3. Operações e cuidados

| Operação | Regra |
|---|---|
| Criar índice em tabela existente | `AddIndexConcurrently` (migração com `atomic = False`) |
| Adicionar FK em tabela grande | Constraint `NOT VALID` + validação em migração seguinte |
| `ExclusionConstraint` / triggers | Via operações declarativas (Django/pgtrigger) ou `RunSQL` com `reverse_sql`; nunca SQL sem reversão |
| Tabelas particionadas | Criação por `RunSQL` com `reverse_sql`; partições futuras criadas por tarefa periódica |
| Dados iniciais (perfis, permissões, parâmetros) | Migração de dados idempotente (`update_or_create`) + comando `sync_catalogs` executado após `migrate_schemas` |
| `squashmigrations` | Permitido somente após todos os tenants aplicarem as migrações originais |

## 4. Execução

```bash
python manage.py migrate_schemas --shared                      # schema public
python manage.py migrate_schemas --tenant --executor=multiprocessing
python manage.py sync_catalogs                                 # permissões, perfis padrão, parâmetros
```

- No deploy, a migração roda em uma tarefa ECS única **antes** da troca das instâncias.
- Falha em um tenant interrompe o deploy; o relatório indica o tenant e a migração. Tenants já migrados continuam compatíveis com o código anterior (princípio 3).
- Tempo de migração por tenant é registrado e acompanhado (RNF-DES-04).

## 5. Verificações no CI

1. `makemigrations --check --dry-run`: falha se houver alteração de model sem migração.
2. Aplicar todas as migrações em banco vazio com dois tenants de teste e **reverter até o zero** (`migrate <app> zero`) e reaplicar.
3. Lint de migrações (`django-migration-linter` ou regra equivalente) para detectar operações bloqueantes (ex.: `AddField` com default volátil em tabela grande, `RunSQL` sem reversão).
4. Revisão obrigatória por um segundo desenvolvedor para migrações com `RunPython`/`RunSQL`.
