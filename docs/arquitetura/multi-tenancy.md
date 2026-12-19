# Estratégia Multi-Tenant

Decisões: [ADR-0003](../adr/0003-multi-tenancy-schema-por-tenant.md), [ADR-0004](../adr/0004-identidade-global-schema-publico.md), [ADR-0006](../adr/0006-tenant-mantenedora-unidades.md).

## 1. Modelo

- **Tenant = mantenedora** (contratante). Unidades, campi e polos são registros dentro do schema do tenant.
- **Um schema PostgreSQL por tenant**, gerenciado por `django-tenants`.
- **Schema `public`** contém apenas dados da plataforma e identidade:

| Schema `public` (SHARED_APPS) | Schema do tenant (TENANT_APPS) |
|---|---|
| `platform`: Tenant, Domain, Plan, PlanModule, TenantModule, TenantBranding, SupportAccessGrant, SubscriptionInvoice | Todos os módulos de negócio: `access`, `audit`, `institution`, `people`, `curriculum`, `enrollment`, `academic`, `finance`, `communication`, `documents`, `privacy`, `imports`, `portal` e futuros |
| `identity`: User (credenciais, MFA), TenantMembership (usuário ↔ tenant, status), RefreshTokenBlacklist, PasswordResetToken | — |
| `audit` da plataforma (ações de superadmin/suporte) | `audit` do tenant |

**Nenhum dado pessoal do domínio educacional** (CPF, endereço, saúde, notas, financeiro) fica no `public`. O usuário global guarda somente e-mail, hash de senha, segredo TOTP criptografado, nome de exibição e preferências de idioma.

## 2. Resolução do tenant por requisição

```mermaid
sequenceDiagram
    autonumber
    participant B as Navegador / PWA
    participant N as Next.js (BFF)
    participant M as TenantResolutionMiddleware
    participant J as JWTAuthentication
    participant V as View

    B->>N: GET colegioalfa.alvorvia.com.br/...
    N->>M: GET api.alvorvia.com.br/api/v1/... <br/>Authorization: Bearer (cookie) <br/>X-Tenant: colegioalfa
    M->>M: Resolve Domain(host) ou X-Tenant → Tenant
    M->>M: Tenant ativo? Módulo habilitado?
    M->>M: connection.set_tenant(tenant)
    M->>J: segue
    J->>J: Valida assinatura e expiração
    J->>J: claim tid == tenant resolvido?
    J->>J: TenantMembership ativo?
    J->>V: request.user + request.tenant
    V-->>B: resposta (somente dados do schema)
```

Regras:

1. **Origem do tenant**: (a) host do domínio do tenant (`<slug>.alvorvia.com.br` ou domínio próprio), resolvido por `apps.platform.middleware.TenantResolutionMiddleware` a partir de `Domain`; ou (b) hosts internos listados em `TENANT_HEADER_HOSTS` (o BFF fala com `api`), com cabeçalho `X-Tenant`, usado pelo app único (decisão Q-04). O cabeçalho é ignorado em qualquer outro host. O host do Console (`ALVORVIA_CONSOLE_HOST`) opera sempre no `public`.
2. **O cabeçalho nunca é confiável sozinho**: o JWT de acesso contém a claim `tid` (UUID do tenant) emitida após a seleção de instituição; qualquer divergência entre `tid` e o tenant resolvido gera **401**.
3. Endpoints de plataforma (`/api/v1/platform/...`) e de identidade (`/api/v1/auth/...`) operam no `public`.
4. Tenant suspenso/cancelado é tratado no middleware (RN-PLT-004); módulo desabilitado gera **403 `module_not_enabled`** (RN-PLT-003) por verificação declarativa na view (`required_module = "finance"`).

## 3. Fluxo de login com identidade global

```mermaid
sequenceDiagram
    autonumber
    participant U as Usuário
    participant A as /auth (schema public)
    participant T as Schema do tenant

    U->>A: POST /auth/login (e-mail/CPF*, senha)
    A->>A: Verifica senha, bloqueio, MFA
    A-->>U: token de pré-autenticação + lista de tenants (TenantMembership ativos)
    U->>A: POST /auth/select-tenant {tenant_id}
    A->>T: Carrega perfis e escopos do usuário no tenant
    A-->>U: access (ctx, tid, amr) + refresh
```

\* Login por CPF: como CPF é dado do tenant, o `public` guarda apenas um **hash HMAC do CPF** (chave secreta da plataforma) para localizar o usuário, sem armazenar o CPF em claro. Ver [ADR-0004](../adr/0004-identidade-global-schema-publico.md).

O access token não carrega a lista de permissões nem a versão dos perfis (decisão do [ADR-0023](../adr/0023-fluxo-de-autenticacao-e-tokens.md)). As permissões efetivas são carregadas do schema do tenant e cacheadas no Redis por (`user_id`, `roles_version`, época do catálogo, data), de modo que uma mudança de perfil vale na requisição seguinte sem reemitir tokens. O fluxo completo (MFA, seleção de contexto, refresh e revogação) está no ADR-0023.

## 4. Vínculo entre identidade e pessoa

`people.Person` (schema do tenant) possui `user_id` (UUID, opcional) referenciando `identity.User`. A FK cross-schema é suportada pelo django-tenants (tabelas do tenant podem referenciar o `public`), com `on_delete=PROTECT`. O inverso é proibido: nada no `public` referencia tabelas de tenant.

## 5. Tarefas assíncronas

- `tenant-schemas-celery`: toda tarefa enfileirada a partir de uma requisição carrega `_schema_name` e executa com `connection.set_tenant`.
- Rotinas periódicas (ex.: maioridade, régua de cobrança, alertas de frequência) usam um **despachante** no Beat que itera tenants ativos com o módulo habilitado e enfileira uma tarefa por tenant (fan-out), limitando concorrência por fila.
- Tarefas são **idempotentes** e recebem identificadores, nunca objetos.

## 6. Cache, arquivos e logs

| Recurso | Isolamento |
|---|---|
| Redis | Prefixo de chave `t:<tenant_id>:` aplicado por `KEY_FUNCTION` do cache do Django |
| S3 | Prefixo `tenants/<tenant_id>/` + validação no serviço `documents`; URLs pré-assinadas de curta duração ([ADR-0012](../adr/0012-armazenamento-arquivos-s3.md)) |
| Logs/traces | Campo `tenant` obrigatório via contexto do structlog e atributo de span |
| Sentry | Tag `tenant` |

## 7. Provisionamento (onboarding)

```mermaid
stateDiagram-v2
    [*] --> provisioning: create_tenant (comando/API)
    provisioning --> onboarding: schema criado, migrado e semeado
    provisioning --> failed: erro → schema removido
    failed --> provisioning: nova tentativa
    onboarding --> active: Administrador conclui implantação
    active --> suspended: inadimplência/solicitação
    suspended --> active
    active --> cancelled
    suspended --> cancelled
    cancelled --> [*]: exportação + eliminação após prazo
```

O provisionamento é executado por tarefa Celery (fila `provisioning`) para não bloquear a requisição; o comando `manage.py create_tenant` executa o mesmo serviço de forma síncrona.

## 8. Migrações

- `migrate_schemas --shared` seguido de `migrate_schemas --tenant --executor=multiprocessing`.
- Padrão **expand/contract**: migrações de deploy N são compatíveis com o código N-1; remoções ocorrem em release posterior.
- Migrações de dados pesadas são tarefas Celery por tenant, fora do deploy.
- Teste no CI: aplicar e reverter todas as migrações em schema temporário (RNF-QUA-05).

## 9. Escala e evolução

| Faixa | Estratégia |
|---|---|
| Até ~1.000 tenants (meta inicial, decisão Q-02) | Um cluster RDS, PgBouncer em modo transação, réplica de leitura para BI |
| Acima disso | **Arquitetura de células**: N implantações idênticas (célula = API + workers + RDS), cada uma com seu `public`; um **diretório global** (tenant → célula) roteia no edge; a identidade global é extraída para um serviço de identidade compartilhado. Exigirá ADR específico. |
| Tenant muito grande | Pode ser movido para célula dedicada (`pg_dump` do schema + restauração), sem mudança de código |

### 9.1 Pool de conexões e `search_path`

O django-tenants aplica `SET search_path` em um comando separado das consultas. Com PgBouncer em **modo transação** e autocommit, o `SET` e a consulta seguinte podem cair em conexões de servidor diferentes, **executando a consulta no schema errado** — falha grave de isolamento. Mitigação adotada:

1. `ATOMIC_REQUESTS = True` e tarefas Celery envolvidas em `transaction.atomic`, de modo que `SET search_path` e as consultas ocorram na mesma transação (mesma conexão de servidor);
2. `TENANT_LIMIT_SET_CALLS = False` (reaplicar `search_path` a cada cursor);
3. **teste automatizado de isolamento sob concorrência** através do PgBouncer no CI (risco R-A03);
4. alternativa, caso o teste de carga da Etapa 8 indique problema: PgBouncer em modo sessão com pool nativo do Django 5.1+ (`psycopg_pool`) por processo.
