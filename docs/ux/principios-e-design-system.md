# Princípios de UX e design system

## 1. Princípios

| # | Princípio | Aplicação prática |
|---|---|---|
| P1 | **Tarefa frequente em poucos toques** | Chamada do professor: todos presentes por padrão, marca só as faltas (HU-ACA-001). 2ª via em no máximo 2 toques a partir da home do portal |
| P2 | **Celular primeiro para professor, aluno e responsável; desktop primeiro para backoffice** | O portal e a área do professor são desenhados a partir de 360 px (RNF-USA-02). Secretaria e financeiro trabalham com tabelas densas em telas de 1366 px ou mais |
| P3 | **Contexto sempre visível** | Instituição, unidade e período letivo ficam fixos no cabeçalho. Toda lista respeita esse contexto (ver [arquitetura de informação](arquitetura-de-informacao.md#3-contexto-global)) |
| P4 | **Erros prevenidos, não só explicados** | Validação no campo (CPF, datas, vagas); ações irreversíveis com confirmação que descreve a consequência |
| P5 | **Privacidade visível** | Dados restritos e sensíveis aparecem mascarados e só se revelam por ação explícita, com aviso de que a consulta é auditada (HU-AUD-002) |
| P6 | **Acessível por padrão** | WCAG 2.1 AA (RNF-USA-01) em todos os componentes; nada depende apenas de cor |
| P7 | **Linguagem da escola, não do sistema** | "Turma", "responsável", "parcela", "boletim"; nunca "entidade", "registro" ou códigos internos. Glossário: [glossario.md](../glossario.md) |

## 2. Base técnica

A base do design system está no [ADR-0020](../adr/0020-design-system-base.md):

- **Radix UI** como primitivos acessíveis;
- componentes no padrão **shadcn/ui**, copiados para o repositório e de propriedade do projeto;
- **Tailwind CSS** com tokens expostos em variáveis CSS;
- **Material Design 3** como linguagem visual ([ADR-0053](../adr/0053-material-design-3-com-paleta-da-cor-da-escola.md)).

**Implementação (C1A.2):** os tokens estão em `frontend/src/styles/globals.css`, os componentes base em `frontend/src/components`, e a documentação viva no Storybook (`pnpm storybook`). Situação e lista de componentes: [frontend-shell.md §4](../modulos/frontend-shell.md#4-design-system).

## 3. Tokens

| Grupo | Tokens | Observação |
|---|---|---|
| Cor da marca | `--brand-primary`, `--brand-primary-foreground` | Definidos por tenant no menu "Cor e logotipo" (HU-PLT-004). Padrão da plataforma: verde-lousa `#1f5b4a` |
| Papéis do Material | `--md-primary`, `--md-primary-container`, `--md-secondary-container`, `--md-surface*`, `--md-on-*`, `--md-outline*` | Gerados da cor da escola em `src/lib/material.ts`, uma paleta por tema. `--bg`, `--surface`, `--border`, `--text`, `--text-muted`, `--link` e `--focus-ring` apontam para eles |
| Cor semântica | `--success`, `--warning`, `--danger`, `--info`, `--danger-solid`, `--chart-*` | Fixas da plataforma, para que estados nunca dependam da marca do cliente |
| Tipografia | **Roboto** (`--font-sans`); escala 12/14/16/20/24/32 e título de página com 28 px. Títulos em peso normal; ênfase em peso médio | Fonte livre (OFL) servida pela própria aplicação, sem chamada a terceiros. Corpo mínimo de 16 px no portal e 14 px no backoffice |
| Espaçamento | Escala de 4 px (4, 8, 12, 16, 24, 32, 48) | — |
| Cantos e sombra | `--radius-xs/sm/md/lg/xl` (4, 8, 12, 16 e 28 px) e `rounded-full`; `--shadow-1/2/3` | Campos de uma linha, datas e seletores totalmente redondos; textos longos 16; selos 8; tabelas e quadros 12, cartões 16, diálogos e área de conteúdo 28; botões e item do menu totalmente redondos. Sombra só no que flutua; cartões se separam pelo tom |
| Foco | `--focus-ring` com 2 px e contraste mínimo de 3:1 | Sempre visível na navegação por teclado |
| Listas e tabelas | `--surface-stripe` (`surface-container-low`) | Contorno com cantos de 12 px, cabeçalho em `surface-container` e zebrado leve nas linhas pares de toda tabela (`TBody`). Toda mudança visual vale para os dois temas |
| Moldura e menu | `--frame` (`surface-container`) | O cabeçalho é a moldura; o conteúdo fica em um painel de cantos redondos e o menu ocupa a lateral inteira, com o logotipo no topo. O menu é escuro nos dois temas (`data-theme="dark"` no próprio menu), fica fixo e rola separado da página quando os itens não cabem. O item ativo usa `secondary-container` em formato de pílula, também na barra inferior do celular |
| Movimento | `CountUp` (`src/components/ui/count-up.tsx`) | Número de painel conta do zero ao valor quando aparece na tela, em 0,8 a 2 s. Vale para totais e indicadores, nunca para tabelas, valor a pagar ou texto corrido. Com "reduzir movimento" ligado no aparelho, o valor aparece direto |
| Estados | utilitário `state-layer` | Véu da cor do próprio texto: 8% ao apontar e 12% ao pressionar |
| Modo escuro | Mesmos tokens em `[data-theme=dark]` e em `prefers-color-scheme: dark` | Antecipado do R2 no C1B.2. Seletor no cabeçalho (Claro, Escuro, Automático); preferência no cookie `alv_theme`, lido pelo servidor para a página nascer no tema certo. Contraste ≥ 4,5:1 conferido em `material.test.ts` e, nas telas principais, em navegador (`e2e/aparencia.spec.ts`) |

### 3.1 Marca por tenant

1. O Administrador escolhe **uma** cor primária em "Cor e logotipo", no cabeçalho: dez cores prontas ou qualquer outra, com prévia. O valor fica no parâmetro `appearance.brand_color` e é auditado. O logotipo é enviado no mesmo menu: PNG, JPEG ou WEBP de até 1 MB. SVG é recusado, porque pode levar código. Ele aparece nas telas de acesso e no topo do menu lateral (no cabeçalho, no portal), sempre sobre fundo branco; no celular, o cabeçalho administrativo mostra só o nome.
2. O sistema calcula `--brand-primary-foreground` (branco ou quase preto) para garantir **contraste mínimo de 4,5:1**.
3. Se nenhuma das duas cores atinge o contraste, o menu avisa e usa a variante mais escura sugerida.
4. A marca é aplicada ao portal. O logotipo ainda não entra nos e-mails nem nos PDFs (boletim, contrato). A cor da escola tinge a moldura, o menu, os botões e as superfícies; estados e gráficos usam só as cores fixas.

## 4. Componentes base

| Categoria | Componentes |
|---|---|
| Estrutura | AppShell (cabeçalho, barra lateral recolhível, área de conteúdo), PageHeader (título, migalhas, ações), Tabs, Card, Drawer, Dialog |
| Navegação | Sidebar por perfil, BottomNav (portal e professor no celular), Breadcrumb, ContextSwitcher (instituição, unidade e período), DependentSwitcher (portal) |
| Dados | DataTable com paginação no servidor, ordenação, filtros salvos, seleção em lote e exportação; DescriptionList; Timeline (histórico e auditoria); StatusBadge |
| Formulário | Field (rótulo, ajuda e erro), MaskedInput (CPF, CNPJ, CEP, telefone, moeda), DatePicker com digitação livre (dd/mm/aaaa), Combobox com busca remota, FileUpload com progresso, Stepper (assistentes) |
| Feedback | Toast (sucesso discreto), InlineAlert (erro e aviso persistentes), EmptyState, Skeleton, ConfirmDialog com consequência explícita |
| Específicos | SensitiveField (mascarado e revelável, com auditoria), AttendanceGrid, GradeGrid, PaymentCard (boleto/PIX com copiar), SignatureStatus, OfflineBanner |

## 5. Estados de tela obrigatórios

Todo wireframe e toda tela implementada devem prever os estados abaixo (lista de verificação da Parte F).

| Estado | Padrão |
|---|---|
| Carregando | Skeleton no formato final; nada de spinner em tela inteira acima de 300 ms |
| Vazio | EmptyState com explicação e ação principal (ex.: "Nenhum aluno nesta turma. Matricular aluno") |
| Erro de rede | InlineAlert com "Tentar novamente"; no portal, o OfflineBanner (ADR-0019) |
| Erro de validação | Mensagem no campo e resumo no topo com links para os campos (acessibilidade) |
| Sem permissão | Página 403 que explica qual perfil é necessário, sem revelar dados |
| Módulo não contratado | Página informativa; o item nem aparece no menu (HU-PLT-002) |
| Somente leitura | Diário fechado, período encerrado: campos desabilitados com o motivo visível |

## 6. Acessibilidade (WCAG 2.1 AA)

- Navegação completa por teclado. As grades de chamada e de notas seguem o padrão *grid* do WAI-ARIA, com setas, Home/End e Enter para editar.
- Rótulos explícitos em todos os campos; placeholder nunca substitui o rótulo.
- Contraste de 4,5:1 para texto e de 3:1 para componentes e foco.
- Status sempre com texto e ícone, e não só com cor (ex.: parcela "Vencida" em vermelho **e** com o texto).
- Áreas de toque de pelo menos 44×44 px no portal e na área do professor.
- Mensagens dinâmicas (toast, salvamento automático) anunciadas por `aria-live`.
- Testes automáticos (axe) no CI e teste manual com leitor de tela (NVDA e VoiceOver) por ciclo.

## 7. Formulários

- Formato brasileiro: datas dd/mm/aaaa, moeda R$ 1.234,56, CPF com máscara (RNF-USA-03).
- Formulários longos (cadastro de aluno, matrícula) viram **assistente em etapas**, com rascunho salvo automaticamente.
- Campos opcionais são marcados como "(opcional)"; obrigatórios não levam asterisco.
- O CEP preenche o endereço automaticamente. Se a consulta falhar, o preenchimento é manual, sem bloquear (porta `AddressLookup`).
- Duplicidade (mesmo CPF) é detectada ao sair do campo, com o link "Abrir cadastro existente".

## 8. Dados pessoais na interface

Comportamento por classe definida em [classificacao-dados-pessoais.md](../dados/classificacao-dados-pessoais.md):

| Classe | Em listas | Em detalhe | Exportação |
|---|---|---|---|
| NON_PERSONAL | Normal | Normal | Livre |
| PERSONAL | Nome; demais campos sob demanda | Visível conforme a permissão | Exige permissão de exportação |
| RESTRICTED (ex.: CPF, endereço de menor) | Mascarado (`***.456.789-**`) | Mascarado, com botão "Mostrar" auditado | Somente com justificativa |
| SENSITIVE (saúde, necessidades especiais, cor/raça) | Nunca | Aba separada com aviso "Acesso registrado em auditoria"; o professor vê apenas a adaptação pedagógica | Somente pelo fluxo LGPD |

## 9. Textos da interface (diretrizes)

- Tratamento por "você"; frases curtas; verbo no botão ("Matricular aluno", e não "OK").
- Mensagens de erro dizem **o que aconteceu e o que fazer** ("Esta turma está sem vagas. Escolha outra turma ou peça à coordenação para ampliar as vagas.").
- Valores e prazos legais aparecem como configurados pela instituição, sem afirmar regra legal na interface (itens A VALIDAR).
