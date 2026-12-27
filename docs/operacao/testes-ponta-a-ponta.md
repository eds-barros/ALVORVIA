# Testes de ponta a ponta

Abrem o sistema em um navegador real e percorrem os fluxos críticos, da tela ao banco. Decisão no [ADR-0049](../adr/0049-testes-de-ponta-a-ponta-com-playwright.md).

## Rodar

```bash
cd backend && uv sync --extra dev
cd ../frontend && pnpm install && pnpm build
DATABASE_URL=postgres://usuario:senha@localhost:5432/qualquer pnpm test:e2e
```

- O Playwright sobe a API na porta 8020 e o site na 3020. O ambiente de desenvolvimento (8010 e 3010) não é usado nem alterado.
- O banco `alvorvia_e2e_perf` é **apagado e recriado** a cada execução. O nome é fixo em `config/settings/e2e.py`; o nome que vier na `DATABASE_URL` é ignorado.
- Usa o Chrome instalado. `E2E_CHANNEL=` (vazio) usa o Chromium do Playwright, como no CI.
- Depois de mudar o frontend, rode `pnpm build` de novo: o teste usa o build de produção.
- Um roteiro só: `pnpm test:e2e familia`. O relatório de falha fica em `frontend/e2e/.output`.

## O que cobrem

| Arquivo | Fluxo |
|---|---|
| `acesso.setup.ts` | Login dos cinco perfis; Secretaria e Financeiro ativam a verificação em duas etapas |
| `matricula-e-financeiro.spec.ts` | Matrícula, contrato assinado, efetivação, parcelas e baixa |
| `professor.spec.ts` | Aula, chamada e nota, no celular |
| `familia.spec.ts` | PIX, boletim, avisos e tentativa de ver aluno de outra família, no celular |
| `seguranca.spec.ts` | Cabeçalhos, cookies, saída, origem forjada, sessão em outra escola, texto com HTML, tela sem permissão |
| `aparencia.spec.ts` | 24 telas nos temas claro e escuro, no computador e no celular: acessibilidade (axe, WCAG 2.2 AA), contraste e rolagem lateral |

## Regras

- Sem repetição automática: teste que só passa na segunda vez esconde defeito.
- Cada arquivo usa pessoas próprias, porque rodam em paralelo na mesma escola.
- Localize os elementos pelo papel e pelo nome, como faz um leitor de tela.
- Antivírus que inspeciona HTTP altera os cabeçalhos vistos pelo navegador. Para conferir cabeçalhos, use `direct()`, que fala direto com o servidor.

O axe não substitui o teste com leitor de tela e com pessoas, que continua no checklist manual.
