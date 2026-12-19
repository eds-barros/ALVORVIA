# Visão Geral da Arquitetura

## 1. Objetivos de arquitetura

Em ordem de prioridade, derivados dos requisitos aprovados:

1. **Isolamento e proteção de dados** entre instituições e dentro delas (LGPD, dados de menores) — RNF-SEG-04, RNF-LGPD-*.
2. **Correção das regras críticas** (financeiro, notas, matrícula) com rastreabilidade e auditoria — RNF-QUA-01, RN-AUD-*.
3. **Configurabilidade** por tenant e unidade (escola × universidade, módulos, parâmetros) sem bifurcar o código.
4. **Evolução por módulos** com fronteiras claras, permitindo times paralelos e extração futura de serviços.
5. **Operação simples** para um time pequeno, com disponibilidade de 99,9% — RNF-DIS-*.

## 2. Estilo arquitetural

**Monólito modular** em Django ([ADR-0002](../adr/0002-monolito-modular-django.md)), com:

- um app Django por domínio (bounded context), com fronteiras verificadas no CI por `import-linter`;
- **Clean Architecture pragmática**: regras de negócio em `services/`, leituras em `selectors/`, entrega HTTP em `api/`, sem camada de repositório genérica (o ORM do Django é a porta de persistência);
- **comunicação entre módulos** por interfaces públicas (`interfaces.py`) para chamadas síncronas e por **eventos de domínio com outbox transacional** para efeitos colaterais ([ADR-0005](../adr/0005-eventos-de-dominio-outbox.md));
- **multi-tenancy por schema** PostgreSQL com django-tenants ([ADR-0003](../adr/0003-multi-tenancy-schema-por-tenant.md)) e **identidade global** no schema público ([ADR-0004](../adr/0004-identidade-global-schema-publico.md));
- **integrações externas por portas e adaptadores** ([ADR-0009](../adr/0009-integracoes-portas-adaptadores.md)).

## 3. Camadas de um módulo

```mermaid
flowchart TB
    subgraph Entrega["Entrega (api/)"]
        V[Views / ViewSets DRF] --> S[Serializers<br/>validação de formato]
    end
    subgraph Aplicacao["Aplicação e domínio"]
        SV[services/<br/>regras de negócio, transações, auditoria, eventos]
        SL[selectors/<br/>consultas otimizadas, filtros ABAC]
        P[policies.py<br/>autorização ABAC]
        I[interfaces.py<br/>contrato público do módulo]
    end
    subgraph Infra["Infraestrutura"]
        M[models/<br/>ORM, constraints, índices]
        E[events/<br/>publicação e handlers]
        T[tasks/<br/>Celery]
        AD[adapters/<br/>integrações externas]
    end
    V --> SV
    V --> SL
    V --> P
    SV --> M
    SV --> E
    SV --> AD
    SL --> M
    I --> SV
    I --> SL
    T --> SV
    E --> SV
```

Regras obrigatórias:

| Camada | Pode | Não pode |
|---|---|---|
| `api/` | Validar formato, verificar permissão, chamar services/selectors, serializar resposta | Conter regra de negócio, abrir transação, acessar models de escrita diretamente |
| `services/` | Regras de negócio, `transaction.atomic`, auditoria, publicação de eventos, chamar `interfaces.py` de outros módulos | Conhecer HTTP (request/response) |
| `selectors/` | Consultas com `select_related`/`prefetch_related`, aplicar escopo ABAC | Escrever dados |
| `models/` | Constraints, índices, propriedades simples e invariantes locais | Chamar outros módulos ou serviços externos |
| `interfaces.py` | Expor funções e DTOs (dataclasses imutáveis) para outros módulos | Expor models ou querysets |

## 4. Decisões-chave

| Tema | Decisão | ADR |
|---|---|---|
| Registro de decisões | ADRs em Markdown no repositório | [0001](../adr/0001-registro-de-decisoes-arquiteturais.md) |
| Estilo | Monólito modular Django 5 + DRF | [0002](../adr/0002-monolito-modular-django.md) |
| Multi-tenancy | Schema por tenant (django-tenants) | [0003](../adr/0003-multi-tenancy-schema-por-tenant.md) |
| Identidade | Usuário e credenciais no schema público; perfis no tenant | [0004](../adr/0004-identidade-global-schema-publico.md) |
| Integração entre módulos | Eventos de domínio com outbox + Celery | [0005](../adr/0005-eventos-de-dominio-outbox.md) |
| Hierarquia | Tenant = mantenedora; unidades no schema | [0006](../adr/0006-tenant-mantenedora-unidades.md) |
| Autorização | RBAC por permissões atômicas + políticas ABAC em código | [0007](../adr/0007-autorizacao-rbac-abac.md) |
| Infraestrutura | AWS sa-east-1, ECS Fargate, RDS, ElastiCache, S3 | [0008](../adr/0008-infraestrutura-aws-ecs.md) |
| Integrações | Portas e adaptadores por tenant | [0009](../adr/0009-integracoes-portas-adaptadores.md) |
| Auditoria | Tabela append-only por tenant, escrita síncrona | [0010](../adr/0010-auditoria-append-only.md) |
| Frontend e sessão | Next.js com BFF e tokens em cookies httpOnly | [0011](../adr/0011-frontend-nextjs-bff.md) |
| Arquivos | S3 com prefixo por tenant e URLs pré-assinadas | [0012](../adr/0012-armazenamento-arquivos-s3.md) |
| Dados sensíveis | Criptografia em nível de campo com rotação de chaves | [0013](../adr/0013-criptografia-campos-sensiveis.md) |

## 5. Stack confirmada

A stack do prompt-mestre é mantida integralmente. Complementos propostos:

| Complemento | Finalidade | Justificativa |
|---|---|---|
| `tenant-schemas-celery` | Propagar o schema do tenant nas tarefas Celery | Evita tarefa executando no schema errado |
| `import-linter` | Verificar fronteiras entre módulos no CI | Garante a regra “nunca importar models de outro módulo” |
| `django-pgtrigger` | Triggers de imutabilidade (auditoria) e invariantes no banco | Defesa em profundidade |
| `cryptography` (Fernet/MultiFernet) | Criptografia de campos sensíveis | Biblioteca madura, suporte a rotação |
| `structlog` | Logs estruturados JSON | Contexto (tenant, request_id) consistente |
| `django-filter` | Filtros declarativos na API | Padrão do ecossistema DRF |
| `PgBouncer` (modo transação) | Pool de conexões | Muitos workers × muitos schemas |
| `django-storages` + `boto3` | S3 | Padrão de mercado |
| `uv` | Gestão de dependências Python | Lockfile reprodutível e instalação rápida |

Nenhuma substituição de componente da stack é proposta.

## 6. Atendimento aos requisitos não funcionais

| RNF | Como a arquitetura atende |
|---|---|
| RNF-SEG-04 Isolamento | Schema por tenant; claim `tid` no JWT validado contra o tenant resolvido; teste de isolamento obrigatório por módulo |
| RNF-SEG-02 Criptografia | KMS em RDS/S3; campos sensíveis criptografados na aplicação (ADR-0013) |
| RNF-DES-01/02 Desempenho | Selectors sem N+1, Redis para cache e sessões, paginação obrigatória, PgBouncer, escala horizontal no ECS |
| RNF-DES-04 Migrações | `migrate_schemas --executor=multiprocessing`; migrações compatíveis com a versão anterior (expand/contract) |
| RNF-DES-05 Relatórios | Geração assíncrona em Celery com fila dedicada `reports` |
| RNF-DIS-01/02 | RDS Multi-AZ com PITR, ECS em múltiplas AZs, deploy rolling, filas com retentativa |
| RNF-OBS-* | structlog + OpenTelemetry + Prometheus + Sentry, com `tenant` em todos os sinais |
| RNF-QUA-* | ruff, mypy, pytest, import-linter, validação OpenAPI e links da documentação no CI |

## 7. Visão de implantação (resumo)

```mermaid
flowchart LR
    U[Usuários] --> CF[CloudFront + WAF]
    CF --> ALB[Application Load Balancer]
    ALB --> WEB[ECS: Next.js]
    ALB --> API[ECS: Django API<br/>gunicorn + uvicorn workers]
    API --> PGB[PgBouncer]
    PGB --> RDS[(RDS PostgreSQL 16<br/>Multi-AZ)]
    RDS -.replicação.-> RR[(Réplica de leitura)]
    RR --> BI[Metabase]
    API --> REDIS[(ElastiCache Redis)]
    WK[ECS: Celery workers] --> REDIS
    WK --> PGB
    BEAT[ECS: Celery Beat] --> REDIS
    API --> S3[(S3 + KMS)]
    WK --> S3
    WK --> EXT[Gateways, assinatura,<br/>e-mail, push]
```

Detalhes de infraestrutura serão documentados em `docs/infraestrutura/` na Etapa 8.
