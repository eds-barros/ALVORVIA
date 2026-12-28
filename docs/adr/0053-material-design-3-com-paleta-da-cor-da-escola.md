# ADR-0053: Adotar o Material Design 3 nos componentes próprios, com a paleta gerada pela cor da escola

| Campo | Valor |
|---|---|
| Status | Aceito |
| Data | 2026-12-27 |
| Decisores | Product Owner, UX, Arquitetura |
| Requisitos relacionados | HU-PLT-004, RNF-USA-01, RNF-USA-02; ADR-0020 |

## Contexto

O Product Owner pediu o Material Design 3 do Google em 2026-12-27. Seguem valendo os pedidos anteriores: a estrutura do menu por categoria, a escolha de qualquer cor pela escola e os modos claro, escuro e automático.

O ADR-0020 recusou a biblioteca MUI, mas não o Material como linguagem visual. Os componentes já são do projeto e usam tokens, então o visual muda sem trocar a base.

## Decisão

1. **Radix, Tailwind e componentes próprios continuam.** O ADR-0020 segue em vigor; mudam tokens e estilos.
2. **A cor da escola gera as duas paletas.** `src/lib/material.ts` usa `SchemeContent`, da biblioteca oficial `@material/material-color-utilities`. O tom escolhido aparece sem alteração em `primary-container`; botões e links usam o papel `primary`, mais escuro no tema claro e mais claro no escuro.
3. **O servidor grava as paletas no `<html>`** (`--md-light-*` e `--md-dark-*`) e o CSS escolhe uma delas pelo tema, sem piscar na carga.
4. **Sucesso, aviso, erro, informação e gráficos têm cores fixas,** para o estado não depender da marca.
5. **A fonte passa a ser a Roboto** (OFL), servida pela aplicação. Besley e Atkinson Hyperlegible Next saem.
6. **O rótulo do campo fica acima da caixa,** e não dentro dela como no Material: rótulos longos em português seriam cortados nos filtros estreitos.
7. **O menu lateral é escuro nos dois temas e rola separado da página,** a pedido do Product Owner. Usa a paleta escura da mesma cor da escola. Vai do topo ao fim da tela, com o logotipo fixo acima do item Início; sem logotipo, mostra o nome da escola.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Material 3 nos componentes próprios (recomendada)** | Mantém testes, acessibilidade e tela leve; muda quase só o estilo | O projeto mantém os estilos |
| MUI | Catálogo pronto | Reescrever todas as telas; tema por JavaScript; segue o Material 2 por padrão |
| `@material/web` (oficial) | Componentes do Google | Em modo de manutenção; Web Components com suporte limitado no servidor |
| Só trocar cores e cantos | Rápido | Não chega a ser Material: menu, campos e estados ficariam como antes |

## Consequências

**Positivas**

- Qualquer cor da escola produz um conjunto coerente, com contraste conferido por teste nas dez cores prontas e em branco, preto e amarelo.
- As telas de acesso ganham um novo desenho, com um painel na cor da escola.

**Negativas / custos**

- A Roboto distingue menos o "l" minúsculo do "I" maiúsculo do que a Atkinson. RA e CPF usam fonte de largura fixa nas listas.
- `@material/material-color-utilities` fica na versão 0.3.0: a 0.4.0 não carrega em Node por erro no pacote publicado.
- As imagens dos manuais e da apresentação mostram o visual anterior até serem refeitas.
