# Frontend: autenticação, acesso e Console (ciclo C1B.2)

Telas e BFF que consomem a API de identidade, acesso, auditoria e plataforma entregue no C1B.1.

Decisões:

- [ADR-0011](../adr/0011-frontend-nextjs-bff.md): BFF e tokens em cookies httpOnly;
- [ADR-0022](../adr/0022-frontend-nextjs16-seguranca-e-testes.md): proxy de segurança e testes;
- [ADR-0023](../adr/0023-fluxo-de-autenticacao-e-tokens.md): etapas do login e JWT por contexto;
- [ADR-0025](../adr/0025-sessao-no-bff-renovacao-e-ip-do-cliente.md): renovação no servidor e IP do cliente;
- [ADR-0026](../adr/0026-observabilidade-metricas-tracing-erros.md): observabilidade, proposto.

Shell e design system: [frontend-shell.md](frontend-shell.md). API: [identidade-e-acesso.md](identidade-e-acesso.md), [plataforma.md](plataforma.md).

## 1. O que foi entregue

| Entrega | Telas (inventário) | Requisitos |
|---|---|---|
| Login em etapas: senha → MFA (TOTP ou código de recuperação) → escolha de contexto; mensagem genérica de erro; bloqueio com `Retry-After` | T-001, T-002, T-003 | HU-IAM-001, 002, 004; RN-IAM-002 |
| Ativação obrigatória do MFA no login: QR Code gerado no servidor, chave para digitar, códigos de recuperação exibidos uma vez | T-005 | HU-IAM-002; RN-IAM-003 |
| Recuperação e redefinição de senha; aceite de convite com definição de senha; erros da política de senha por campo | T-004 | HU-IAM-003; RF-IAM-009 |
| Conta: troca de senha (encerra as sessões), MFA opcional, logout global | — | RF-IAM-008, RF-IAM-010; RN-IAM-004 |
| Usuários: lista com filtros, convite, detalhe, suspensão e reativação, reenvio de convite, atribuição e remoção de perfis | — | HU-IAM-005; RN-IAM-006, 007 |
| Perfis: lista, criação e edição com o catálogo agrupado por módulo; perfis padrão somente leitura; só concede o que o usuário possui | — | HU-IAM-006 |
| Suporte: autorizar acesso da plataforma com prazo, revogar | — | HU-PLT-005 |
| Auditoria do tenant: filtros, paginação por cursor, exportação CSV | — | HU-AUD-001; RF-AUD-003 |
| Console: instituições (lista, provisionamento, detalhe, ciclo de vida, nova tentativa, exceções de módulo, faturas); planos e módulos; auditoria da plataforma; conta | T-050, T-051, T-052 | HU-PLT-001, 002; RF-PLT-003, RF-PLT-010; RN-PLT-004 |
| Navegação por permissão e módulo, vindos de `/access/me` e `/platform/me` | — | DT-16; HU-PLT-002 |
| Faixa de aviso quando a sessão é de suporte (somente leitura) | — | RF-PLT-008 |

**Não entregue:** T-053 (acessos de suporte ativos, visão do suporte da plataforma). Não há endpoint que liste as autorizações vigentes **por usuário de suporte**. Fica para um próximo ciclo, junto com o endpoint (ver §7).

## 2. Arquitetura

```mermaid
flowchart LR
    subgraph Navegador
      UI[Telas cliente<br/>LoginFlow, formulários]
    end
    subgraph "Next.js (servidor)"
      PX[proxy.ts<br/>CSP, host, sessão, renovação]
      RSC[Componentes de servidor<br/>getTenantAccess / getPlatformAccess]
      AUTH["/api/auth/[action]<br/>cookies de sessão"]
      BFF["/api/bff/*<br/>proxy genérico"]
    end
    API[(API Django)]
    UI -->|fetch mesma origem| AUTH
    UI -->|fetch mesma origem| BFF
    PX --> RSC
    RSC -->|serverApiGet + Bearer| API
    AUTH -->|callApi| API
    BFF -->|forwardToApi| API
    PX -->|refresh| API
```

| Camada | Arquivos | Papel |
|---|---|---|
| Rotas de autenticação | `src/app/api/auth/[action]/route.ts`, `src/lib/auth/actions.ts` | Lista fechada de ações, zod, 16 KB, CSRF; tokens → cookies |
| Sessão | `src/lib/session.ts`, `src/lib/auth/refresh.ts`, `fresh-session.ts`, `jwt.ts` | Cookies `__Host-`, renovação com chamada única por refresh |
| Proxy | `src/proxy.ts` | Renova antes de renderizar e reescreve o `Cookie` da requisição |
| BFF genérico | `src/lib/bff/handler.ts`, `upstream.ts` | Bloqueia `auth/*` (exceto `session` e `password/change`); renova antes de encaminhar |
| Leitura no servidor | `src/lib/server/api.ts`, `session.ts`, `audit.ts`, `params.ts` | `serverApiGet`; 401 → login, 403 → sem permissão, 404 → não encontrado, 5xx → erro |
| Mutação no cliente | `src/lib/client/bff.ts`, `use-action.ts` | `BffResult` com erros por campo; `router.refresh()` no sucesso; 401 → login |
| Navegação | `src/lib/navigation.ts` | Itens exigem módulo **e** permissão |

## 3. Login

```mermaid
stateDiagram-v2
    [*] --> credentials
    credentials --> mfa: mfa_required (cookie alv_pa)
    credentials --> mfa_setup: mfa_setup_required
    credentials --> select: select_context
    credentials --> [*]: authenticated
    mfa --> recovery: usar código de recuperação
    recovery --> mfa
    mfa --> select: select_context
    mfa --> [*]: authenticated
    mfa_setup --> codes: confirmado (códigos de recuperação)
    codes --> [*]: continuar
    select --> [*]: authenticated (tenant ou Console)
    select --> outro_host: instituição a partir do Console → link para o host dela
    mfa --> credentials: pré-autenticação expirada
```

- O navegador só recebe `{"status": ...}` e, quando necessário, as opções de contexto. Tokens e `preauth_token` ficam em cookies httpOnly.
- O destino após o login (`next`) passa por `safeNextPath`. Não há redirecionamento aberto.
- O código MFA usa um único campo `inputmode="numeric"` e `autocomplete="one-time-code"`, em vez das 6 caixas do wireframe. Motivos: acessibilidade com leitor de tela e colagem do código.

## 4. Telas e permissões

| Rota | Permissão exigida | Ações condicionadas |
|---|---|---|
| `/app/usuarios`, `/app/usuarios/[id]` | `access.user.view` | `access.user.manage`: convidar, suspender, reativar, perfis |
| `/app/perfis`, `/app/perfis/[id]` | `access.role.view` | `access.role.manage`: criar e editar (perfis padrão nunca) |
| `/app/perfis/novo` | `access.role.manage` | Só lista permissões que o usuário possui |
| `/app/suporte` | `access.support_grant.manage` | — |
| `/app/auditoria` | `audit.entry.view` | `audit.entry.export`: CSV |
| `/app/conta`, `/console/conta` | sessão | — |
| `/console` | — | Vai para instituições ou planos, conforme a permissão |
| `/console/instituicoes`, `[id]` | `platform.tenant.view` | `platform.tenant.manage`, `platform.plan.view/manage`, `platform.invoice.view/manage` |
| `/console/instituicoes/nova` | `platform.tenant.manage` | — |
| `/console/planos` | `platform.plan.view` | `platform.plan.manage` |
| `/console/auditoria` | `platform.audit.view` | — |

A tela só esconde o que o perfil não pode fazer. A API continua sendo a autoridade: uma chamada sem permissão recebe 403 e a tela mostra a mensagem.

O provisionamento (T-051) é um formulário único dividido em seções, e não o assistente de 4 passos do wireframe. Os dados cabem numa tela e a operação é rara e feita pela equipe da plataforma.

## 5. Ajustes no backend feitos neste ciclo

| Ajuste | Motivo |
|---|---|
| `client_ip` usa `TRUSTED_PROXY_COUNT`; `NUM_PROXIES` do DRF com o mesmo valor | **Falha de segurança anterior:** o IP vinha do 1º endereço do `X-Forwarded-For`, forjável. Afetava bloqueio, *rate limiting* e trilha (ADR-0025) |
| `MeSerializer.tenant` com `MeTenantSerializer` | Contrato tipado para o shell (nome e situação do tenant) |
| `paginated_schema` em listas paginadas do Console | **Contrato incorreto:** o OpenAPI declarava lista simples, mas a API devolvia objeto paginado |
| Log `http_request` por requisição (método, padrão da rota, status, duração) | Medida provisória de latência e erros até o ADR-0026 (DT-03) |

## 6. Configuração

| Variável | Onde | Padrão | Uso |
|---|---|---|---|
| `TRUSTED_PROXY_COUNT` | API e web | 0 | Proxies confiáveis à frente do processo; AWS: 1 e 1 |
| `ALVORVIA_PUBLIC_SCHEME` | web | `https` | Esquema dos links para o host de cada instituição (Compose: `http`) |

## 7. Pendências e limitações

| Item | Situação |
|---|---|
| T-053 (acessos de suporte ativos, visão do suporte) | Sem endpoint; próximo ciclo |
| Métricas, tracing, Sentry e alertas (DT-03) | ADR-0026 proposto; implementação antes da Etapa 8 |
| Renovação concorrente entre tarefas do ECS | Risco baixo e aceito (ADR-0025); medir |
| `X-Forwarded-For` com ECS Service Connect | A VALIDAR |
| Limite absoluto de sessão | A VALIDAR (hoje: 12 h de inatividade) |
| Senhas vazadas (HIBP, DT-17) | A VALIDAR |

## 8. Testes

| Suíte | Cobertura do ciclo |
|---|---|
| `src/lib/__tests__/auth-actions.test.ts` | Ações de autenticação: cookies, MFA, Console, senha, convite, logout, proteções |
| `proxy.test.ts`, `bff.test.ts` | Renovação no proxy e no BFF, refresh recusado, API fora, chamada única |
| `server.test.ts`, `auth-utils.test.ts` | Leitura no servidor, redirecionamentos por status, filtros de auditoria, JWT, IP |
| `src/components/__tests__/auth-flow.test.tsx` | Fluxo de login completo e formulários de senha |
| `admin.test.tsx`, `admin-extra.test.tsx` | Usuários, perfis, suporte, conta, Console, auditoria |
| Stories `auth/`, `access/` | axe (WCAG 2.1 AA) em todas as stories |
| Backend `test_client_ip.py`, `test_foundation_unit.py` | IP por proxies confiáveis; log por requisição |

Resultado: 235 testes no frontend, com cobertura de 93,6% das linhas e 81,8% dos ramos. No backend, 123 testes, com 89% de cobertura.
