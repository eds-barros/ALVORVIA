# ADR-0020: Construir o design system sobre Radix UI, componentes no padrão shadcn/ui e Tailwind CSS

| Campo | Valor |
|---|---|
| Status | Aceito (Etapa 6 aprovada em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Arquitetura, UX |
| Requisitos relacionados | RNF-USA-01, RNF-USA-02, RNF-USA-03, HU-PLT-004, ADR-0011 |

## Contexto

A interface precisa de:

- acessibilidade WCAG 2.1 AA (RNF-USA-01);
- marca por tenant (logo e cor primária, HU-PLT-004);
- tabelas densas no backoffice e telas leves no celular para o portal (desempenho em redes móveis);
- componentes específicos de domínio: grade de chamada, grade de notas e campo sensível com revelação auditada.

A escolha da biblioteca de componentes afeta todos os ciclos e é difícil de reverter.

## Decisão

1. Usar **Radix UI** como primitivos acessíveis (foco, teclado, ARIA) para diálogos, menus, abas, popovers e selects.
2. Montar os componentes no padrão **shadcn/ui**: o código é copiado para `frontend/src/components/ui` e mantido pelo projeto, sem depender de uma biblioteca fechada de componentes.
3. Estilizar com **Tailwind CSS** e tokens em **variáveis CSS**. A marca do tenant é aplicada em tempo de execução pela troca de `--brand-primary`, sem rebuild.
4. Usar **TanStack Table** para a DataTable (paginação, ordenação e filtros no servidor) e **React Hook Form + Zod** para formulários, com esquemas gerados ou alinhados à OpenAPI.
5. Documentar os componentes no **Storybook**, com testes de acessibilidade automáticos (addon a11y/axe) no CI.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Radix + shadcn/ui + Tailwind (escolhida)** | Acessibilidade dos primitivos; código próprio e adaptável; tema por variáveis CSS; bundle enxuto | Manutenção dos componentes copiados fica com o projeto |
| MUI (Material UI) | Catálogo completo, DataGrid robusto | Visual Material difícil de descaracterizar; bundle maior; DataGrid avançado com licença paga |
| Mantine / Chakra UI | Produtividade, temas prontos | Tema em runtime via JS (CSS-in-JS ou API própria); menos controle fino sobre o markup |
| Componentes do zero | Controle total | Reimplementar acessibilidade de menus e diálogos é caro e arriscado |

## Consequências

**Positivas**

- Acessibilidade de base garantida pelos primitivos, com o esforço concentrado nos componentes de domínio.
- Marca por tenant sem custo de build e com verificação de contraste (ver [design system §3.1](../ux/principios-e-design-system.md#31-marca-por-tenant)).

**Negativas / custos**

- Atualizações do shadcn/ui não chegam por versão de pacote; precisam ser aplicadas manualmente quando forem relevantes.
- Os componentes de domínio (AttendanceGrid, GradeGrid, SensitiveField) são desenvolvimento próprio, já previsto nos ciclos C5 e C1C.

**Ações decorrentes**

- Montar o Storybook e os tokens no ciclo C1A, junto com o shell Next.js.
- Incluir a lista de estados obrigatórios ([design system §5](../ux/principios-e-design-system.md#5-estados-de-tela-obrigatorios)) no checklist da Parte F.
