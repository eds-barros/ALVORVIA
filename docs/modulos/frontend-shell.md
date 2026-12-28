# Shell do frontend, BFF e design system base (ciclo C1A.2)

| Campo | Valor |
|---|---|
| Ciclo | C1A.2, segunda entrega do ciclo C1A ([roadmap §5](../roadmap.md#5-ciclos-de-implementacao-etapa-7)) |
| Código | `frontend/` |
| Requisitos | RNF-SEG-01/03/04/05, RNF-USA-01/02/03, RNF-QUA-02/03; ADR-0011, ADR-0019 (base), ADR-0020, ADR-0022 |
| Situação | Entregue em 2026-12-18, aguardando aprovação |

## 1. O que foi entregue

| Item | Onde | Observação |
|---|---|---|
| Aplicação Next.js 16 (App Router, React 19, TypeScript estrito) | `frontend/src/app` | Build `standalone` para contêiner |
| Proxy de segurança | `src/proxy.ts` | Tenant pelo host, áreas por tipo de host, sessão obrigatória, CSP com nonce, `X-Request-ID` |
| BFF | `src/app/api/bff/[...path]`, `src/lib/bff/` | Encaminha para `/api/v1/`, com Bearer do cookie e `X-Tenant` |
| Sessão | `src/lib/session.ts`, `src/app/api/auth/[action]` | Cookies `__Host-` httpOnly; login, MFA e renovação no C1B.2 ([frontend-acesso.md](frontend-acesso.md)) |
| Áreas e navegação | `src/app/app/(backoffice)`, `app/app/professor`, `app/portal`, `app/console`; `src/lib/navigation.ts` | Menus por área, filtrados por módulo contratado e permissão; no backoffice, agrupados por categoria (`group`, `navGroups`) |
| Busca geral e sino de notificações | `src/components/layout/global-search.tsx`, `notification-bell.tsx` | `Ctrl+K` ou `⌘K`; espera 300 ms após a digitação e descarta resposta atrasada |
| Gráficos do Início | `src/components/dashboard/charts.tsx`, `src/lib/charts.ts` | SVG próprio, sem biblioteca; cores `--chart-*` conferidas para daltonismo nos temas claro e escuro; números também em texto ou tabela |
| Páginas de estado | `/login`, `/sem-permissao`, `/modulo-indisponivel`, 404, erro | Design system §5 |
| Design system | `src/styles/globals.css` (tokens), `src/components/ui`, `src/components/layout` | Ver §4 |
| Marca por tenant | `src/lib/brand.ts` | Contraste ≥ 4,5:1 garantido; cor recusada recebe sugestão |
| Storybook | `.storybook/`, `*.stories.tsx` | Seletor de marca na barra de ferramentas; addon a11y |
| Tipos da API | `docs/api/openapi.yaml` → `src/lib/api/schema.d.ts` | Gerados e conferidos no CI |
| Contêiner e Compose | `infra/docker/frontend.Dockerfile`, serviço `web` no Compose | Usuário não root, healthcheck |
| CI | `.github/workflows/frontend.yml`; `pnpm audit` em `security.yml` | §7 |

## 2. Fluxo de uma requisição

```mermaid
sequenceDiagram
    autonumber
    participant B as Navegador
    participant P as proxy.ts
    participant R as Página (RSC)
    participant F as BFF /api/bff
    participant A as API Django

    B->>P: GET colegioalfa.alvorvia.com.br/app
    P->>P: host → tenant "colegioalfa"; área permitida?
    P->>P: cookie de sessão presente? senão → /login?next=/app
    P->>R: cabeçalhos internos (nonce, tenant, request id)
    R-->>B: HTML com scripts nonce + CSP
    B->>F: fetch /api/bff/people/students (cookie httpOnly)
    F->>F: host válido; mesma origem (se escrita); caminho seguro
    F->>A: GET /api/v1/people/students/<br/>Authorization: Bearer · X-Tenant · X-Request-ID
    A-->>F: JSON ou problem+json
    F-->>B: resposta com cabeçalhos filtrados (sem Set-Cookie)
```

O `proxy.ts` não roda nas rotas `/api`, para que o corpo das requisições do BFF não seja bufferizado. As rotas do BFF fazem as próprias verificações (`guardBffRequest`).

## 3. Segurança

| Controle | Implementação | Teste |
|---|---|---|
| Tokens fora do JavaScript | Cookies `httpOnly`, `Secure`, `SameSite=Lax`, prefixo `__Host-` (isolamento por subdomínio) | `session-and-misc.test.ts` |
| CSP | `script-src 'self' 'nonce-…' 'strict-dynamic'`; `connect-src 'self'`; `frame-ancestors 'none'`; `object-src 'none'` | `session-and-misc.test.ts`, `proxy.test.ts`; verificação manual: nenhum `<script>` sem nonce |
| Cabeçalhos | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `COOP`; `no-store` em `/api` | Teste de fumaça (§7) |
| CSRF | `SameSite=Lax` e verificação de mesma origem em POST, PUT, PATCH e DELETE | `bff.test.ts` |
| Isolamento entre hosts | Console não serve `/app` e `/portal`; tenant não serve `/console`; host desconhecido → 404; cabeçalhos internos forjados são descartados | `proxy.test.ts`, `routing.test.ts` |
| Redirecionamento aberto | `safeNextPath` aceita apenas caminhos relativos | `routing.test.ts` |
| BFF | Segmentos validados; lista branca de cabeçalhos; sem repasse de `Cookie`, `Set-Cookie` nem redirecionamentos; corpo limitado a 10 MB; timeout; erros sem detalhes internos | `bff.test.ts` |
| Configuração | Variáveis validadas por Zod na inicialização; a mensagem de erro cita só o nome do campo | `session-and-misc.test.ts` |
| Armazenamento no navegador | ESLint proíbe `localStorage` e `sessionStorage` | `pnpm lint` |

## 4. Design system

| Grupo | Componentes | Origem |
|---|---|---|
| Fundamentos | Tokens do Material Design 3 nos temas claro e escuro (ADR-0053) | `globals.css` (Tailwind 4 `@theme`) e `src/lib/material.ts` |
| Base | Button (variantes, 44 px, carregando), Input, Label, Field (rótulo, ajuda, erro, "(opcional)"), Card | shadcn/ui adaptado |
| Feedback | StatusBadge (texto e ícone, nunca só cor), InlineAlert, EmptyState, Skeleton e LoadingRegion | Próprio |
| Sobreposição | Dialog, ConfirmDialog (consequência explícita), Tabs, menu do usuário | Radix |
| Estrutura | AppShell (barra lateral recolhível, gaveta no celular, barra inferior, modo responsivo), PageHeader com trilha, SkipLink | Próprio |

Os componentes DataTable, MaskedInput, DatePicker, Combobox, FileUpload, Stepper, Toast, SensitiveField, AttendanceGrid, GradeGrid, PaymentCard e OfflineBanner entram nos ciclos que os usam (C1B, C1C, C3, C5 e C6), conforme o [inventário de telas](../ux/inventario-de-telas.md).

**Marca por tenant (§3.1 do design system).** `evaluateBrandColor` escolhe o texto (branco ou `#111827`) com o maior contraste. Abaixo de 4,5:1, a cor é recusada e uma variante mais escura é sugerida. `brandVars` só emite cores validadas, com as duas paletas do Material, aplicadas no `style` do `<html>` pelo servidor, o que impede injeção de CSS. A cor vem de `GET /api/v1/institution/branding/`, sem login; se a API falhar, vale a cor padrão.

## 5. Decisões de implementação deste ciclo

| Decisão | Motivo |
|---|---|
| Next.js 16 usa `proxy.ts` (antigo `middleware`) | Convenção atual do framework (ADR-0022) |
| Todas as páginas dinâmicas (`connection()` no layout raiz) | O nonce da CSP só é aplicado em renderização dinâmica; detectado no build (páginas estáticas ficariam sem nonce) |
| `style-src 'unsafe-inline'` | Estilos inline do React e do Radix; risco registrado no ADR-0022 |
| Storybook com Vite puro e `next/link` substituído | Componentes independentes do servidor Next; build mais simples |
| axe em jsdom sobre todas as stories, com `color-contrast` desligado | O jsdom não calcula estilos; o contraste é coberto pelo addon do Storybook e pelos testes de marca |
| Contrato em `docs/api/openapi.yaml` | Versionado, revisado em PR e fonte única dos tipos do frontend |
| Permissões da navegação provisórias (`<modulo>.<recurso>.<acao>`) | O catálogo do app `access` nasce no C1B (DT-16) |
| `typescript` 6.0 em vez de 7.x | O `typescript-eslint` (via `eslint-config-next`) ainda exige TypeScript < 6.1 |

## 6. Execução

### Com Docker

```bash
docker compose -f infra/compose/docker-compose.yml up --build web
# http://colegioalfa.alvorvia.localhost:3010 (navegadores resolvem *.localhost)
```

### Sem Docker

```bash
cd frontend
corepack enable            # pnpm na versão fixada em package.json
pnpm install
cp .env.example .env.local
pnpm dev                   # http://<slug>.alvorvia.localhost:3010
pnpm storybook             # http://localhost:6006
```

### Variáveis de ambiente

| Variável | Obrigatória | Descrição |
|---|---|---|
| `API_INTERNAL_URL` | sim | URL da API, acessada só pelo servidor (`http://api:8000` no ECS) |
| `ALVORVIA_BASE_DOMAIN` | sim | Domínio base dos tenants (`<slug>.<domínio>`) |
| `ALVORVIA_CONSOLE_HOST` | sim | Host do Console da Plataforma |
| `SESSION_COOKIE_SECURE` | não | Padrão `true`; `false` apenas em HTTP local |
| `API_TIMEOUT_MS` | não | Padrão 15000 |

## 7. Verificações

| Verificação | Comando | Resultado em 2026-12-18 |
|---|---|---|
| Formatação | `pnpm format:check` | Sem pendências |
| Lint | `pnpm lint --max-warnings=0` | Sem pendências |
| Tipos | `pnpm typecheck` | Sem erros |
| Testes e cobertura | `pnpm test:coverage` | **122 testes passando**; cobertura de 93,5% das linhas (mínimo de 85%) |
| Acessibilidade | Incluída nos testes: axe em todas as stories | Sem violações |
| Contrato da API | `pnpm gen:api && git diff --exit-code` | Sincronizado |
| Build | `pnpm build`, `pnpm build-storybook` | Sucesso |
| Dependências | `pnpm audit` | Sem vulnerabilidades conhecidas |
| Fumaça (`next start`) | `curl` com `Host` de tenant, console e host desconhecido | CSP com nonce em todos os scripts; 307 para `/login` sem sessão; 404 em host e área inválidos; 502 padronizado com a API fora; 403 em CSRF; 404 em travessia de caminho; logout apaga os cookies |

## 8. Checklist de verificação manual

- [ ] `http://colegioalfa.alvorvia.localhost:3010/app` sem cookie redireciona para `/login?next=%2Fapp`.
- [ ] `http://console.alvorvia.localhost:3010/app` responde 404.
- [ ] Navegação só por teclado: "Pular para o conteúdo" é o primeiro foco; menu, gaveta e diálogo funcionam com Tab, Enter e Esc.
- [ ] Leitor de tela (NVDA): rótulos dos campos do login, alerta de erro anunciado.
- [ ] Largura de 360 px: barra inferior no portal; gaveta do menu no backoffice.
- [ ] Storybook: troque a marca na barra de ferramentas e confira o contraste no painel Accessibility.
- [ ] DevTools: nenhum erro de CSP no console; cookies `httpOnly`.

## 9. Pendências

| ID | Pendência | Ciclo |
|---|---|---|
| DT-07 | Login, refresh, MFA e seleção de instituição no BFF (`/api/auth/login` responde 501 por enquanto) | Resolvido no C1B.2 |
| DT-08 | Domínio próprio do tenant: resolver o host por consulta à API de domínios | C1B ou C1C |
| DT-09 | Backend resolver o tenant por `X-Tenant` e conferir com a claim `tid` (necessário para o BFF em ECS) | C1B |
| DT-10 | Carregar a marca e o nome da instituição do tenant (HU-PLT-004) | C1C |
| ~~DT-15~~ | Testes de acessibilidade em navegador real (contraste) e E2E | **Resolvido na C9.3** ([testes](../operacao/testes-ponta-a-ponta.md)) |
| DT-16 | Alinhar os códigos de permissão da navegação ao catálogo do app `access` | C1B |
