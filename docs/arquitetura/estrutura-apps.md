# Estrutura do Repositório e dos Apps Django

## 1. Repositório (monorepo)

```text
ALVORVIA/
├── backend/
│   ├── pyproject.toml            # dependências (uv), ruff, mypy, pytest, import-linter
│   ├── manage.py
│   ├── config/
│   │   ├── settings/
│   │   │   ├── base.py
│   │   │   ├── local.py
│   │   │   ├── test.py
│   │   │   └── production.py
│   │   ├── urls_public.py        # rotas do schema public (plataforma, auth)
│   │   ├── urls_tenant.py        # rotas dos tenants (/api/v1/...)
│   │   ├── celery.py
│   │   ├── asgi.py / wsgi.py
│   └── apps/
│       ├── core/                 # transversal (sem models de negócio)
│       ├── platform/             # SHARED
│       ├── identity/             # SHARED
│       ├── access/               # TENANT
│       ├── audit/                # TENANT (+ trilha da plataforma no public)
│       ├── institution/
│       ├── people/
│       ├── curriculum/
│       ├── enrollment/
│       ├── academic/
│       ├── finance/
│       ├── pedagogical/
│       ├── scheduling/
│       ├── supplies/
│       ├── communication/
│       ├── documents/
│       ├── privacy/
│       ├── imports/
│       └── portal/
├── frontend/                     # Next.js + TypeScript (admin, portal, BFF)
├── infra/
│   ├── docker/                   # Dockerfiles
│   ├── compose/                  # docker-compose.yml (local)
│   └── terraform/                # IaC AWS: dev e staging (C1A.2), produção (Etapa 8)
├── docs/                         # MkDocs Material
├── .github/workflows/
├── mkdocs.yml
├── README.md, CONTEXTO.md, CHANGELOG.md, CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md
└── .env.example
```

## 2. Estrutura de um app

```text
apps/<modulo>/
├── __init__.py
├── apps.py
├── interfaces.py          # CONTRATO PÚBLICO: funções e DTOs usados por outros módulos
├── models/
│   ├── __init__.py
│   └── <entidade>.py
├── services/
│   └── <caso_de_uso>.py   # regras de negócio
├── selectors/
│   └── <consulta>.py
├── policies.py            # regras ABAC do módulo
├── permissions.py         # catálogo de permissões atômicas do módulo
├── api/
│   ├── serializers.py
│   ├── views.py
│   ├── filters.py
│   ├── permissions.py     # classes DRF que delegam a access/policies
│   └── urls.py
├── events/
│   ├── definitions.py     # dataclasses dos eventos publicados
│   └── handlers.py        # handlers de eventos de outros módulos
├── tasks/
│   └── <tarefa>.py
├── adapters/              # somente módulos com integração externa
├── migrations/
└── tests/
    ├── factories.py
    ├── test_services_*.py
    ├── test_api_*.py
    └── test_tenant_isolation.py
```

## 3. Catálogo de apps

| App | Schema | Módulo do produto | Release |
|---|---|---|---|
| `core` | — | Fundação: `BaseModel`, `TenantAwareTask`, outbox, erros de domínio, paginação, utilitários | R1 |
| `platform` | public | Plataforma SaaS (5.14) | R1 |
| `identity` | public | Autenticação, MFA, vínculo usuário↔tenant | R1 |
| `access` | tenant | Perfis, permissões, ABAC | R1 |
| `audit` | tenant/public | Auditoria | R1 |
| `institution` | tenant | Núcleo: unidades, períodos, calendário, parâmetros | R1 |
| `people` | tenant | Cadastros de pessoas, vínculos, saúde | R1 |
| `curriculum` | tenant | Estrutura acadêmica (séries/cursos, matrizes, turmas, disciplinas, salas) | R1 (E) / R2 (U) |
| `enrollment` | tenant | Captação e matrícula | R1 |
| `academic` | tenant | Diário, avaliação, notas, resultado, documentos acadêmicos | R1 |
| `finance` | tenant | Financeiro | R1 |
| `communication` | tenant | Comunicados e notificações | R1 |
| `documents` | tenant | Arquivos, versões, modelos e geração de PDF | R1 |
| `privacy` | tenant | LGPD: consentimentos e pedidos do titular | R1 |
| `imports` | tenant | Importação de legados | R1 |
| `portal` | tenant | Leituras agregadas do portal | R1 |
| `crm`, `admissions` | tenant | Leads, processo seletivo | R2 |
| `secretariat` | tenant | Protocolos e GED | R2 |
| `pedagogical` | tenant | Ocorrências (C10.2); orientação e PEI | R2 |
| `scheduling` | tenant | Quadro de horários e conflitos (C10.4) | R2, antecipado |
| `library` | tenant | Biblioteca | R3 |
| `supplies` | tenant | Almoxarifado (C10.5); compras | R3, antecipado em parte |
| `assets`, `facilities`, `transport`, `cafeteria` | tenant | Patrimônio, manutenção, transporte, cantina | R3 |
| `hr` | tenant | RH | R3 |
| `lms` | tenant | Integração LTI | R3 |
| `reports` | tenant | BI e exportações regulatórias | R3 |
| `ai` | tenant | IA | R4 |

## 4. Regras de dependência

1. Um app **só importa de outro app** os símbolos de `apps.<outro>.interfaces` e `apps.<outro>.events.definitions`. Importar `models`, `services` ou `selectors` de outro app é proibido.
2. `core` não importa nenhum app de negócio.
3. Apps `public` não importam apps de tenant. Quando precisam consultar o schema de um tenant, usam uma porta definida em `apps.core.ports` e registrada pelo app de tenant no `ready()` ([ADR-0024](../adr/0024-portas-entre-apps-public-e-tenant.md)). O app `audit` é compartilhado (public e tenant).
4. Ciclos de dependência são proibidos; quando um módulo precisa reagir a outro que depende dele, usa evento.
5. FKs entre apps: permitidas **somente** por campo UUID sem FK física (`student_id: UUIDField`) quando cruzam fronteira de contexto, com integridade garantida pelo serviço do dono; FK física apenas dentro do mesmo app e para `identity.User`. Exceção controlada: `institution.Unit` pode ser referenciada por FK física em todos os apps de tenant (entidade de referência estável), registrada no ADR-0006.

Essas regras são verificadas por **import-linter** no CI:

```toml
# backend/pyproject.toml (trecho previsto)
[tool.importlinter]
root_package = "apps"

[[tool.importlinter.contracts]]
name = "core não depende de módulos de negócio"
type = "forbidden"
source_modules = ["apps.core"]
forbidden_modules = ["apps.people", "apps.enrollment", "apps.finance", "apps.academic"]

[[tool.importlinter.contracts]]
name = "Módulos só acessam internals próprios"
type = "independence"
modules = ["apps.people", "apps.curriculum", "apps.enrollment", "apps.academic", "apps.finance"]
ignore_imports = [
    "apps.* -> apps.*.interfaces",
    "apps.* -> apps.*.events.definitions",
]
```

A configuração exata será ajustada na Fundação (Etapa 7, ciclo 0).

## 5. Base de models

```python
class BaseModel(models.Model):
    """Base abstrata de todas as entidades de negócio."""
    id = models.UUIDField(primary_key=True, default=uuid7)   # UUIDv7: ordenável no tempo, melhor para índices
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.UUIDField(null=True, editable=False)  # identity.User.id
    updated_by = models.UUIDField(null=True, editable=False)

    class Meta:
        abstract = True

class SoftDeleteModel(BaseModel):
    """Exclusão lógica para entidades com obrigação de histórico."""
    deleted_at = models.DateTimeField(null=True, db_index=True)
    deleted_by = models.UUIDField(null=True)
    objects = ActiveManager()      # exclui deletados
    all_objects = models.Manager()

    class Meta:
        abstract = True
```

- **UUIDv7** em vez de UUIDv4 para reduzir fragmentação de índices B-tree. Gerado na aplicação (biblioteca `uuid6` ou `uuid.uuid7` quando disponível na versão do Python).
- `created_by`/`updated_by` como UUID (não FK) para evitar dependência física de tabelas de tenant ao `public` em todas as tabelas; preenchidos pelo serviço a partir do contexto da requisição (`core.context.current_actor`).
- Campos pessoais são marcados com metadado de classificação (`personal_data=PersonalData.SENSITIVE`) usado por auditoria, mascaramento e dicionário de dados (Etapa 4).

## 6. Convenções de API

| Tema | Convenção |
|---|---|
| Prefixo e versão | `/api/v1/<modulo>/<recurso>/`; versão no path |
| Formato | JSON, `snake_case`, datas ISO 8601 com fuso, dinheiro como string decimal (`"833.33"`) |
| Paginação | Cursor para listas grandes/infinitas; page-number (padrão 25, máx. 100) para telas administrativas |
| Erros | Objeto padrão `{"type", "code", "detail", "errors", "request_id"}` inspirado na RFC 9457; `code` estável e documentado |
| Idempotência | Cabeçalho `Idempotency-Key` em operações financeiras e de matrícula |
| Concorrência | `ETag`/`If-Match` em recursos editáveis críticos (notas, parcelas) |
| Documentação | drf-spectacular com exemplos e códigos de erro por endpoint |
