# ADR-0003: Isolar tenants por schema PostgreSQL com django-tenants

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RNF-SEG-04; RNF-DES-04; RF-PLT-002; decisão Q-02 |

## Contexto

Instituições exigem isolamento forte de dados (inclusive de menores), possibilidade de exportar/eliminar os dados de um cliente e, eventualmente, mover clientes grandes para infraestrutura dedicada. A meta é até ~1.000 tenants por cluster.

## Decisão

Cada tenant tem um **schema PostgreSQL** próprio, gerenciado por `django-tenants`. O schema `public` contém somente plataforma e identidade (ADR-0004). Tarefas Celery usam `tenant-schemas-celery`. Detalhes em [multi-tenancy.md](../arquitetura/multi-tenancy.md).

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Banco compartilhado com coluna `tenant_id` (+ RLS) | Escala para muitos tenants, migração única | Isolamento depende de cada consulta/política; exportação e eliminação por tenant mais trabalhosas; erro de filtro vaza dados |
| Banco por tenant | Isolamento máximo | Custo e operação proibitivos para escolas pequenas; conexões |
| **Schema por tenant** | Isolamento forte, exportação/eliminação por `DROP/DUMP SCHEMA`, mover tenant entre clusters | Migrações por schema; limite prático de schemas por cluster; cuidado com pooling |

## Consequências

**Positivas**

- Consulta esquecida sem filtro não vaza dados entre tenants
- Exportação e eliminação por tenant triviais (RN-LGPD-005)
- Possível mover um tenant para cluster dedicado

**Negativas / custos**

- Migrações executadas N vezes (R-A02)
- Relatórios da plataforma entre tenants exigem agregação explícita
- Atenção ao `search_path` com PgBouncer (R-A03)

**Ações decorrentes**

- Teste de isolamento obrigatório por módulo
- Teste de concorrência através do PgBouncer no CI
- ADR futuro para arquitetura de células ao atingir 700 tenants em um cluster

## Referências

- Documentação do django-tenants
- [Riscos](../arquitetura/riscos.md)
