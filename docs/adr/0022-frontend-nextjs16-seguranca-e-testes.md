# ADR-0022: Implementar o frontend em Next.js 16 com proxy de segurança, CSP com nonce e testes de acessibilidade sobre as stories

| Campo | Valor |
|---|---|
| Status | Aceito (C1A.2 aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Arquitetura, UX |
| Requisitos relacionados | RNF-SEG-01, RNF-SEG-03, RNF-USA-01, RNF-USA-02, RNF-QUA-02, RNF-QUA-03; ADR-0011, ADR-0020 |

## Contexto

O ADR-0011 definiu Next.js como BFF com tokens em cookies httpOnly. O ADR-0020 definiu o design system com Radix, shadcn/ui, Tailwind e Storybook. Ao implementar o shell, surgiram decisões que esses ADRs não cobrem:

- a versão do Next.js: na 16, o `middleware` passou a se chamar `proxy`;
- a política de CSP;
- o isolamento de cookies entre tenants;
- a proteção contra CSRF no BFF;
- a forma de testar acessibilidade no CI;
- a origem dos tipos da API.

## Decisão

1. **Next.js 16 (App Router), React 19, TypeScript estrito e pnpm** (lockfile congelado no CI), com Node 24 LTS nos contêineres.
2. **`src/proxy.ts`** é executado antes de toda página e:
   - resolve o host em tenant (`<slug>.<domínio>`), console ou desconhecido (404);
   - bloqueia áreas de outro tipo de host;
   - exige cookie de sessão nas áreas protegidas;
   - gera nonce, CSP e `X-Request-ID`;
   - descarta cabeçalhos internos enviados pelo cliente.
3. **CSP com nonce por requisição:**
   - `script-src 'self' 'nonce-…' 'strict-dynamic'`, sem `unsafe-inline` nem `unsafe-eval` em produção;
   - `connect-src 'self'`, de modo que o navegador só fala com o BFF;
   - `frame-ancestors 'none'`;
   - **todas as páginas são renderizadas dinamicamente**, porque o nonce não se aplica a páginas estáticas;
   - `style-src` aceita `'unsafe-inline'`, porque o React gera atributos `style` no servidor e os primitivos Radix posicionam elementos com estilos inline. A injeção de CSS tem impacto muito menor que a de script.
4. **Cookies `__Host-`** (`Secure`, `Path=/`, sem `Domain`). Assim, o cookie de um tenant nunca é enviado ao subdomínio de outro tenant.
5. **BFF `/api/bff/<caminho>` → `/api/v1/<caminho>/`:**
   - segmentos de caminho validados;
   - lista branca de cabeçalhos nos dois sentidos (`Cookie` e `Set-Cookie` nunca atravessam);
   - `Authorization: Bearer` lido do cookie e `X-Tenant` derivado do host;
   - redirecionamentos da API não são repassados;
   - falhas viram erros no formato padrão, sem detalhes internos;
   - métodos que alteram estado exigem mesma origem (`Origin` ou `Sec-Fetch-Site`), além do `SameSite=Lax`.
6. **Testes:**
   - Vitest e Testing Library;
   - o **axe-core roda sobre todas as stories** do Storybook (`composeStories`) no CI, e uma story nova entra automaticamente na verificação;
   - o contraste de cor é verificado no navegador (addon a11y do Storybook) e pelos testes da validação de marca.
7. **Contrato da API versionado** em `docs/api/openapi.yaml`, gerado pelo backend e validado no CI. Os tipos TypeScript são gerados dele por `openapi-typescript`, e o CI falha se algum dos dois estiver desatualizado.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Next.js 16 + proxy + CSP com nonce (escolhida)** | Segurança forte contra XSS; padrão documentado pelo framework | Sem páginas estáticas nem cache de CDN para HTML |
| CSP com hashes e páginas estáticas | Cache de HTML | Impraticável com scripts gerados por build; frágil |
| CSP sem nonce (`unsafe-inline` em script) | Simples | Anula a principal defesa contra XSS, que motivou o ADR-0011 |
| Cookie com `Domain=.alvorvia.com.br` | Um login para todos os subdomínios | Vaza a sessão entre tenants; contraria RNF-SEG-04 |
| Storybook test-runner (Playwright) para acessibilidade | Testa em navegador real, inclusive contraste | Exige navegadores no CI e é mais lento; fica para quando houver testes E2E |
| Tipos da API escritos à mão | Sem ferramenta | Divergem do backend sem aviso |

## Consequências

**Positivas**

- Tokens fora do JavaScript, scripts restritos por nonce e isolamento de sessão por tenant no navegador.
- Acessibilidade verificada automaticamente em todos os componentes documentados.
- Contrato da API e tipos do frontend sempre sincronizados.

**Negativas / custos**

- Toda página é renderizada no servidor. Isso é aceitável para backoffice e portal autenticados; o shell PWA (ADR-0019) fará cache do app shell no service worker.
- Login multi-tenant: como o cookie é por host, quem tem vínculo com várias instituições faz login em cada domínio. A experiência será validada com o fluxo de seleção de instituição no C1B.

**Ações decorrentes**

- C1B: rotas `/api/auth/login`, `/api/auth/refresh` e MFA no BFF; resolução por `X-Tenant` no backend, conferida com a claim `tid`.
- Avaliar o test-runner do Storybook em navegador quando entrarem os testes E2E (Etapa 8).

## Referências

- [docs/modulos/frontend-shell.md](../modulos/frontend-shell.md)
- Documentação do Next.js 16: *Content Security Policy* e *proxy.js*
