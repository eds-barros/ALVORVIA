# ALVORVIA, frontend

Next.js 16 (App Router) com BFF, design system (Radix, shadcn/ui, Tailwind 4) e Storybook.

```bash
corepack enable && pnpm install
cp .env.example .env.local
pnpm dev          # http://<slug>.alvorvia.localhost:3010
pnpm storybook    # http://localhost:6006
pnpm test         # Vitest, incluindo axe em todas as stories
```

Documentação: [docs/modulos/frontend-shell.md](../docs/modulos/frontend-shell.md). Decisões: ADR-0011, ADR-0020 e ADR-0022.

Regras principais:

- o navegador fala apenas com o próprio Next.js (`/api/bff/...`); tokens ficam em cookies httpOnly;
- nada de `localStorage` ou `sessionStorage` para dados de sessão (o ESLint bloqueia);
- todo componente novo de `components/` ganha story; a story entra automaticamente no teste de acessibilidade;
- tipos da API vêm de `pnpm gen:api`; não edite `src/lib/api/schema.d.ts` à mão.
