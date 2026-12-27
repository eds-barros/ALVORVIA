# Identidade, acesso e auditoria (ciclo C1B.1)

Apps:

- `identity` (schema `public`);
- `access` (schema do tenant);
- `audit`: API de consulta e trilha também no `public`.

Decisões: [ADR-0004](../adr/0004-identidade-global-schema-publico.md), [ADR-0007](../adr/0007-autorizacao-rbac-abac.md), [ADR-0023](../adr/0023-fluxo-de-autenticacao-e-tokens.md), [ADR-0024](../adr/0024-portas-entre-apps-public-e-tenant.md).

Dados: [identity](../dados/modulos/identity.md), [access](../dados/modulos/access.md), [audit](../dados/modulos/audit.md) e o [dicionário gerado](../dados/dicionario/README.md).

Contrato: [OpenAPI](../api/openapi.yaml), tags `auth`, `access` e `audit`.

## 1. O que foi entregue

| Área | Entrega | Requisitos |
|---|---|---|
| Login | E-mail ou CPF (`cpf_hmac`) e senha; JWT access (15 min) e refresh (7 dias, rotativo, revogado após uso) | RF-IAM-001, RN-IAM-004 |
| Bloqueio | 5 falhas em 15 min bloqueiam por 15 min, com e-mail; resposta idêntica para conta inexistente; throttle por IP | RF-IAM-008, RN-IAM-002, RNF-SEG-06 |
| MFA | TOTP com segredo cifrado, antirreplay e QR em SVG; 10 códigos de recuperação de uso único; ativação obrigatória no login quando o perfil exige | RF-IAM-002, RN-IAM-003 |
| Seleção de instituição | Login no Console lista os vínculos ativos e, para a equipe, o Console; o token só vale no tenant escolhido | RF-IAM-004 |
| Senha | Pedido sempre respondido com 202; link de uso único com validade de 60 min e `token_expired` distinto; troca e redefinição encerram todas as sessões | RF-IAM-003, RN-IAM-001, RN-IAM-004 |
| Convite | Convite por e-mail (validade de 7 dias, A VALIDAR); usuário novo define a senha; usuário existente confirma a própria | RF-IAM-009 |
| Sessões | Logout (encerra todos os tokens daquela sessão), logout global (`tokens_valid_after`) e revogação imediata ao suspender ou revogar o vínculo | RF-IAM-010, RN-IAM-007 |
| Perfis | Catálogo de permissões declarado em `permissions.py` de cada app e sincronizado após a migração de cada tenant; 9 perfis padrão e 1 oculto (suporte); perfis personalizados | RF-IAM-005, RF-IAM-006 |
| Regras | Ninguém altera os próprios perfis, concede permissão que não possui ou age sobre usuário com mais permissões (exceção: o Administrador atribui a Orientação, ADR-0007); sem perfil vigente, sem acesso | RN-IAM-005, RN-IAM-006 |
| ABAC | Escopo por unidade (`unit_id`, `None` = todas); `scope_queryset` e `can_access_unit` para os módulos | RF-IAM-007 (base) |
| Suporte | O Administrador autoriza o suporte por prazo (máximo de 72 h, A VALIDAR); o acesso é somente leitura, com MFA e trilha `actor_type=support` | RF-PLT-008 |
| Auditoria | Login, falha, bloqueio, MFA, troca de senha, logout, negativas e alterações de permissão; consulta com filtros e exportação CSV (auditada e protegida contra injeção de fórmulas) | RF-AUD-003, RF-AUD-004 |

## 2. Fluxo de login

```mermaid
sequenceDiagram
    autonumber
    participant B as BFF (Next.js)
    participant M as TenantResolutionMiddleware
    participant A as /api/v1/auth
    participant T as Schema do tenant (access)

    B->>M: POST /auth/login (Host: api, X-Tenant: slug)
    M->>M: Host interno? Resolve o tenant pelo slug e confere o status
    M->>A: request.tenant definido
    A->>A: Bloqueio? Senha (hash fictício se a conta não existir)
    alt usuário com TOTP
        A-->>B: 200 {status: mfa_required, preauth_token}
        B->>A: POST /auth/mfa/verify {preauth_token, code}
    end
    A->>T: has_active_role · is_admin (se suspenso) · requires_mfa (porta, ADR-0024)
    alt perfil exige MFA e o usuário não tem
        A-->>B: 200 {status: mfa_setup_required, preauth_token}
        B->>A: POST /auth/mfa/setup → QR · POST /auth/mfa/confirm {code}
    end
    A->>A: Emite access/refresh {ctx: tenant, tid, amr}; audita LOGIN no tenant
    A-->>B: 200 {status: authenticated, access, refresh, session, recovery_codes?}
```

Requisições autenticadas:

```mermaid
flowchart LR
    R[Requisição + Bearer] --> MW[Middleware: tenant por domínio<br/>ou X-Tenant em host interno]
    MW -->|status bloqueado| E403[403 tenant_unavailable]
    MW --> AU[TenantJWTAuthentication]
    AU -->|tid ≠ tenant| E401a[401 token_tenant_mismatch]
    AU -->|iat < tokens_valid_after<br/>ou vínculo inativo| E401b[401 session_revoked]
    AU --> P[HasPermission / ModuleEnabled]
    P -->|sem permissão| E403b[403 permission_denied + trilha]
    P --> V[View → service → audit.record]
```

## 3. Endpoints

| Método e rota | Autenticação | Descrição |
|---|---|---|
| `POST /api/v1/auth/login/` | — | Senha; responde com a próxima etapa |
| `POST /api/v1/auth/mfa/verify/` | pré-autenticação | Código TOTP ou de recuperação |
| `POST /api/v1/auth/select-tenant/` | pré-autenticação | `target`: `tenant:<id>` ou `platform` (login no Console) |
| `POST /api/v1/auth/mfa/setup/` · `mfa/confirm/` | pré-autenticação ou Bearer | Ativação do TOTP |
| `POST /api/v1/auth/refresh/` | refresh | Rotação; revalida o vínculo |
| `GET /api/v1/auth/session/` | Bearer | Usuário, contexto e tenant |
| `POST /api/v1/auth/logout/` · `logout-all/` | Bearer | Revogação |
| `POST /api/v1/auth/password/forgot/` · `reset/` · `change/` | — / — / Bearer | Senha |
| `POST /api/v1/auth/invitations/accept/` | token do convite | Aceite |
| `GET /api/v1/access/me/` | Bearer (tenant) | Perfis, permissões, escopos e módulos (alimenta os menus) |
| `GET /api/v1/access/permissions/` | `access.role.view` | Catálogo |
| `GET/POST /api/v1/access/roles/`, `GET/PUT/DELETE …/roles/{id}/` | `access.role.*` | Perfis |
| `GET/POST /api/v1/access/users/`, `GET …/users/{id}/` | `access.user.*` | Usuários e convite com perfis (tudo ou nada) |
| `POST …/users/{id}/roles/`, `DELETE …/roles/{assignment}/` | `access.user.manage` | Atribuições |
| `POST …/users/{id}/status/` · `resend-invitation/` | `access.user.manage` | Suspender, revogar, reativar; reenviar convite |
| `GET/POST /api/v1/access/support-grants/`, `POST …/{id}/revoke/` | `access.support_grant.manage` | Acesso do suporte |
| `GET /api/v1/audit/entries/` · `entries/export/` | `audit.entry.view` / `export` | Trilha do tenant (paginação por cursor, período máximo de 366 dias) |

### Códigos de erro

| HTTP | `code` |
|---|---|
| 401 | `invalid_credentials`, `mfa_invalid_code`, `preauth_invalid`, `preauth_expired`, `token_invalid`, `token_tenant_mismatch`, `session_revoked`, `invitation_invalid`, `invitation_expired` |
| 403 | `no_tenant_access`, `no_active_role`, `tenant_suspended`, `tenant_unavailable`, `permission_denied`, `support_read_only`, `cannot_change_own_roles`, `cannot_grant_permission`, `module_not_enabled` |
| 409 | `membership_exists`, `assignment_exists`, `role_code_conflict`, `role_in_use`, `mfa_already_enabled` |
| 422 | `weak_password`, `invalid_current_password`, `token_invalid`, `token_expired`, `system_role_immutable`, `grant_too_long`, `invalid_period`, `invalid_status_transition` |
| 429 | `login_locked`, `rate_limited` (com `Retry-After`) |

## 4. Perfis padrão e matriz

Perfis criados em todo tenant (`Role.is_system`):

- Administrador;
- Direção/Coordenação;
- Supervisão escolar;
- Secretaria;
- Financeiro;
- Professor;
- Orientação;
- Aluno;
- Responsável;
- Funcionário;
- Suporte (oculto).

MFA obrigatório para Administrador, Secretaria, Financeiro, Orientação e Suporte (RN-IAM-003).

As permissões dos perfis padrão são definidas no código e sincronizadas a cada migração. A instituição não as altera; para isso, cria perfis próprios. A matriz atual está em [segurança/matriz-permissoes.md](../seguranca/matriz-permissoes.md).

## 5. Decisões de implementação deste ciclo

- **TOTP com pyotp** (não django-otp): o segredo fica cifrado pelo `EncryptedTextField` (ADR-0013). O QR é gerado com segno, em SVG inline, sem enviar o segredo a terceiros.
- **Códigos de recuperação** com `pii_hmac`: busca exata com chave da plataforma, sem custo de Argon2 para 10 códigos.
- **`RoleAssignment.unit_id`** é UUID sem FK física até o C1C (`institution.Unit`).
- **`Role.is_hidden`** marca o perfil de suporte. **`Permission.is_active`** desativa permissões removidas do código sem apagar o histórico.
- **Convite tudo ou nada:** a criação de usuário, o vínculo e os perfis ficam numa transação. Os e-mails só saem após o commit.
- **E-mails em texto simples**, enviados por tarefa Celery após o commit, com retentativa. O link nunca vai para os logs.
- **Cache global** (`caches["global"]`, sem prefixo de schema) apenas para identidade e plataforma: bloqueio, tokens de uso único, vínculos e resolução de tenant. Dados de tenant usam o cache padrão, prefixado pelo schema.
- **Exportação CSV** por streaming, em nova transação (PgBouncer em modo transação), limitada a 100 mil linhas.

## 6. Execução

Variáveis novas (ver `.env.example`):

- `JWT_SIGNING_KEY` (obrigatória);
- `TENANT_HEADER_HOSTS`;
- `ALVORVIA_BASE_DOMAIN`, `ALVORVIA_CONSOLE_HOST`, `ALVORVIA_PUBLIC_SCHEME`;
- `EMAIL_*`, `DEFAULT_FROM_EMAIL`;
- opcionais: `IAM_LOCKOUT_*`, `IAM_INVITATION_TTL_SECONDS`, `SUPPORT_GRANT_MAX_HOURS`, `THROTTLE_AUTH*`.

No Compose, o Mailpit captura os e-mails em `http://localhost:8025`.

```bash
cd backend
python manage.py migrate_schemas --shared
python manage.py provision_tenant --slug colegioalfa --name "Colégio Alfa" --legal-name "Mantenedora Alfa" \
  --cnpj 11222333000181 --plan essencial --contact-email contato@alfa.test \
  --admin-email diretora@alfa.test --admin-name "Diretora"
```

O plano precisa existir. Planos e preços não são semeados (A VALIDAR).

## 7. Verificações

Resultado em 2026-12-18 (Windows, Python 3.12, PostgreSQL 16 local):

- `pytest`: **114 testes**, cobertura de **89%**. Testes deste ciclo:
    - `identity/tests/test_auth_flow.py`;
    - `test_identity_unit.py`;
    - `access/tests/test_rbac.py`;
    - `test_abac_unit.py`;
    - `audit/tests/test_audit_api.py`.
- Isolamento: token de outro tenant gera 401, `X-Tenant` forjado gera 401, perfis e trilha não aparecem no outro tenant.
- ruff, mypy estrito, import-linter (3 contratos) e `makemigrations --check`: sem pendências.
- OpenAPI com `--validate --fail-on-warn`: 51 operações.

## 8. Pendências

| Item | Destino |
|---|---|
| Telas de login, MFA, convite, redefinição, usuários, perfis, suporte e trilha; rotas do BFF (DT-07) | C1B.2 |
| Navegação do frontend com as permissões reais de `/access/me` (DT-16) | C1B.2 |
| Observabilidade: métricas, tracing e Sentry (DT-03) | C1B.2 |
| Lista de senhas vazadas (HIBP com k-anonimato, DT-17) | A VALIDAR |
| Envio de e-mail em produção (SES, DT-18) | Etapa 8 ou antes do staging |
| Limpeza periódica de tokens expirados (`flushexpiredtokens`) | Etapa 8 |
| Desativar ou redefinir o MFA de outro usuário (Administrador) | C1B.2, com a tela de usuários |
| Escopo por turma e por vínculo (professor e responsável) | C2/C3, com os módulos acadêmico e de pessoas |
