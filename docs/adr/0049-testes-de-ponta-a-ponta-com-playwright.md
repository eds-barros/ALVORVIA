# ADR-0049: Testar os fluxos críticos com Playwright contra o build de produção e uma escola descartável

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-27 |
| Decisores | Arquitetura, Qualidade, Product Owner |
| Requisitos relacionados | RNF-SEG-03, RNF-USA-01, RNF-USA-02; ADR-0022, ADR-0023; DT-15 |

## Contexto

Os testes do backend não passam pela tela, e os do frontend simulam a API e o navegador. Contraste, cookies, CSP e a ligação entre as partes ficavam só na conferência manual (DT-15).

## Decisão

1. **Playwright**, com os roteiros em `frontend/e2e` e um workflow próprio no CI.
2. **Build de produção**, servido como na imagem de contêiner, com cookies `Secure` e MFA obrigatório. O servidor de desenvolvimento usa outra CSP e esconderia falhas.
3. **Escola fictícia recriada a cada execução**, com o gerador do teste de volume (`backend/perf`) em tamanho reduzido.
4. **Poucos roteiros, só os críticos.** Regra de negócio continua testada no módulo, onde o teste é rápido e preciso.
5. **Sem repetição automática** de teste que falha.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Playwright (escolhida)** | Vários usuários no mesmo teste, paralelismo gratuito, TypeScript, axe oficial | Mais um conjunto de dependências |
| Cypress | Boa experiência de depuração | Um usuário e uma origem por vez, o que atrapalha o teste entre escolas; paralelismo no serviço pago |
| Selenium | Mais navegadores | Mais código de espera e de infraestrutura |
| Manter só o roteiro manual | Nenhum custo de código | Não roda a cada alteração |

## Consequências

**Positivas:** nas primeiras execuções, apareceram falhas que nenhum outro teste via: token válido depois da saída, redirecionamento a mais em chamadas da tela e botões cujo nome lido não continha o texto visível.

**Negativas:** o CI ganha alguns minutos; mudança de rótulo na tela pode exigir ajuste no roteiro. Só o Chromium é coberto: Safari e Firefox seguem no checklist manual.

## Referências

- [Testes de ponta a ponta](../operacao/testes-ponta-a-ponta.md), [verificação ASVS](../seguranca/verificacao-asvs.md)
