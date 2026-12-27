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
- **Tailwind CSS** com tokens expostos em variáveis CSS.

**Implementação (C1A.2):** os tokens estão em `frontend/src/styles/globals.css`, os componentes base em `frontend/src/components`, e a documentação viva no Storybook (`pnpm storybook`). Situação e lista de componentes: [frontend-shell.md §4](../modulos/frontend-shell.md#4-design-system).

## 3. Tokens

| Grupo | Tokens | Observação |
|---|---|---|
| Cor da marca | `--brand-primary`, `--brand-primary-foreground` | Definidos por tenant no menu "Cor e logotipo" (HU-PLT-004). Padrão da plataforma: verde-lousa `#1f5b4a` |
| Cor neutra e semântica | `--bg`, `--surface`, `--border`, `--text`, `--text-muted`, `--success`, `--warning`, `--danger`, `--info` | Fixos da plataforma, para que estados nunca dependam da marca do cliente |
| Tipografia | **Besley** (`--font-display`) em títulos de página, nome da escola e números do painel; **Atkinson Hyperlegible Next** (`--font-sans`) no restante; escala 12/14/16/20/24/32 e título de página com 28 px | Fontes livres (OFL) servidas pela própria aplicação, sem chamada a terceiros. A Atkinson distingue 0/O e 1/l/I, útil em RA, CPF e valores. Corpo mínimo de 16 px no portal e 14 px no backoffice |
| Espaçamento | Escala de 4 px (4, 8, 12, 16, 24, 32, 48) | — |
| Raio e sombra | `--radius-sm/md/lg` (3, 5 e 8 px); `--shadow-2` | Sombra só no que flutua (menus e diálogos). Cartões usam borda, sem sombra |
| Foco | `--focus-ring` com 2 px e contraste mínimo de 3:1 | Sempre visível na navegação por teclado |
| Links e ação destrutiva | `--link`, `--danger-solid` | Azul e vermelho de caneta, como no boletim. Links não usam a cor da marca, que pode ser clara demais sobre o fundo escuro |
| Listas e tabelas | `--surface-stripe` (neutro com 2% da cor da marca no claro e 8% no escuro) | Cabeçalho com linha firme embaixo e zebrado leve nas linhas pares de toda tabela (`TBody`) e na lista de permissões, sempre sobre `--surface`. Toda mudança visual vale para os dois temas |
| Menu lateral | `--sidebar-bg` (30% da cor da marca sobre `#141616`), `--sidebar-text`, `--sidebar-hover` | Escuro nos dois temas, inclusive na gaveta do celular. O item ativo usa o fundo da página e se emenda a ela, como a divisória de um fichário. Contraste ≥ 4,5:1 mesmo com marca branca ou amarela (conferido por cálculo) |
| Modo escuro | Mesmos tokens em `[data-theme=dark]` e em `prefers-color-scheme: dark` | Antecipado do R2 no C1B.2. Seletor no cabeçalho (Claro, Escuro, Automático); preferência no cookie `alv_theme`, lido pelo servidor para a página nascer no tema certo. Contrastes ≥ 4,5:1 conferidos por cálculo; falta conferir em navegador (DT-15) |

### 3.1 Marca por tenant

1. O Administrador escolhe **uma** cor primária em "Cor e logotipo", no cabeçalho: dez cores prontas ou qualquer outra, com prévia. O valor fica no parâmetro `appearance.brand_color` e é auditado. O logotipo é enviado no mesmo menu: PNG, JPEG ou WEBP de até 1 MB. SVG é recusado, porque pode levar código. Ele aparece nas telas de acesso e no cabeçalho, sempre sobre fundo branco; no celular, o cabeçalho administrativo mostra só o nome.
2. O sistema calcula `--brand-primary-foreground` (branco ou quase preto) para garantir **contraste mínimo de 4,5:1**.
3. Se nenhuma das duas cores atinge o contraste, o menu avisa e usa a variante mais escura sugerida.
4. A marca é aplicada ao portal. O logotipo ainda não entra nos e-mails nem nos PDFs (boletim, contrato). O backoffice usa a marca no cabeçalho, no tom do menu lateral e nos botões principais; tabelas e estados usam só as cores fixas.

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
