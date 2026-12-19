# Plataforma SaaS (ciclo C1B.1)

App `platform` (schema `public`).

Decisões: [ADR-0003](../adr/0003-multi-tenancy-schema-por-tenant.md), [ADR-0006](../adr/0006-tenant-mantenedora-unidades.md), [ADR-0023](../adr/0023-fluxo-de-autenticacao-e-tokens.md) (resolução do tenant), [ADR-0024](../adr/0024-portas-entre-apps-public-e-tenant.md).

Dados: [platform](../dados/modulos/platform.md). Contrato: [OpenAPI](../api/openapi.yaml), tag `platform`.

## 1. O que foi entregue

| Entrega | Requisitos |
|---|---|
| Cadastro de tenant: CNPJ numérico ou alfanumérico com dígitos verificadores, subdomínio `<slug>.<domínio>`, schema `t_<slug>` imutável; 409 `tenant_domain_conflict` | RF-PLT-001, RN-PLT-005 |
| Provisionamento assíncrono (Celery) ou por comando (`provision_tenant`): cria o schema e migra, cria os perfis padrão, convida o Administrador e deixa o tenant `onboarding`. Em caso de falha, remove o schema e deixa o tenant `failed`, com reprocessamento | RF-PLT-002, HU-PLT-001 |
| Ciclo de vida: transições validadas, prazo de retenção obrigatório no cancelamento, trilha no `public` | RN-PLT-004 |
| Resolução de tenant: por domínio; por `X-Tenant` só em hosts internos; Console no `public`; bloqueio por status; tenant suspenso somente leitura; cache com invalidação por sinal | DT-09, RNF-SEG-04 |
| Módulos efetivos = núcleo ∪ plano ∪ habilitados − bloqueados; o núcleo não pode ser bloqueado; `ModuleEnabled` gera 403 `module_not_enabled` | RF-PLT-004, RN-PLT-003 |
| Planos (CRUD, módulos com validação de dependências) e catálogo de módulos semeado por migração | RF-PLT-003 |
| Acesso do suporte: autorização com prazo máximo, revogação, uso no login (contexto `support`) | RF-PLT-008, HU-PLT-005 |
| Faturas da assinatura: registro manual, uma por mês, baixa e cancelamento | RF-PLT-010 (R1) |
| Console: `/api/v1/platform/` com perfis da equipe (Groups) e MFA obrigatório; trilha do `public` | RN-IAM-003, DT-01 |

## 2. Provisionamento

```mermaid
stateDiagram-v2
    [*] --> provisioning: create_tenant (API 202 ou comando)
    provisioning --> onboarding: schema migrado + perfis + convite
    provisioning --> failed: erro → DROP SCHEMA
    failed --> provisioning: retry-provisioning
    onboarding --> active
    onboarding --> cancelled
    active --> suspended
    suspended --> active
    active --> cancelled
    suspended --> cancelled
    cancelled --> [*]
```

```mermaid
sequenceDiagram
    autonumber
    participant C as Console
    participant P as platform (public)
    participant W as Worker Celery
    participant T as Schema t_slug
    participant I as identity (public)
    C->>P: POST /platform/tenants
    P->>P: valida CNPJ, plano e conflitos; cria Tenant(provisioning) e Domain
    P-->>C: 202 (após o commit, enfileira)
    W->>T: CREATE SCHEMA + migrações (post_migrate sincroniza o catálogo)
    W->>T: porta access.seed_tenant / grant_admin_role
    W->>I: invite_user (vínculo invited + e-mail após o commit)
    W->>P: status onboarding (ou failed + DROP SCHEMA)
```

## 3. Perfis da equipe da plataforma

O superusuário atribui os perfis no Django admin, como `Group`.

| Grupo | Permissões |
|---|---|
| `platform_superadmin` | Todas: tenants, planos, faturas e trilha |
| `platform_support` | Consulta de tenants e planos. Acesso a dados de um tenant somente com autorização do Administrador do tenant |
| `platform_finance` | Consulta de tenants e planos; faturas |

O superadministrador **não** tem acesso a dados pessoais dos tenants (perfis.md §1). As rotas do Console operam no `public` e não entram em schemas de tenant.

## 4. Decisões de implementação deste ciclo

- **Cancelamento:** exige `data_retention_until`. O prazo contratual é A VALIDAR (RN-LGPD-005); a eliminação automática fica para o C4.
- **Faturas:** o mês de referência é normalizado para o primeiro dia. Uma fatura por tenant e mês.
- **Catálogo inicial de módulos:**
    - núcleo: `core` e `privacy`;
    - demais: `enrollment`, `academic`, `finance`, `communication`, `documents`, `imports` e `portal`.

    As dependências entre módulos não foram definidas (A VALIDAR com o produto).
- **Planos e preços** não são semeados (A VALIDAR).
- **Parâmetros iniciais da instituição** (HU-PLT-001): entram com `institution` no C1C. Hoje o provisionamento cria perfis e convite.

## 5. Verificações

- `platform/tests/test_provisioning.py`: sucesso, idempotência, falha com remoção do schema, conflitos, CNPJ inválido, transições e comando.
- `platform/tests/test_resolution.py`: host desconhecido, `X-Tenant` em host interno e público, status bloqueados, tenant suspenso e módulos efetivos.
- `platform/tests/test_console_api.py`: superadministrador, suporte sem escrita, token de tenant recusado no Console e criação via API.

## 6. Pendências

| Item | Destino |
|---|---|
| Telas do Console | C1B.2 |
| Limite de alunos do plano (HU-PLT-003) | C2, com matrícula |
| Marca por tenant (HU-PLT-004, DT-10) | C1C |
| Domínio próprio com TLS (RF-PLT-006) | R2 |
| Métricas de uso por tenant (RF-PLT-009) | R2 |
