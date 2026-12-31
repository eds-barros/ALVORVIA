# CONTEXTO — estado do projeto

Documento vivo, atualizado na Parte I de cada ciclo. Serve para retomar o trabalho sem reler todo o histórico.

**Última atualização:** 2026-12-27 · C9 aprovado no que não depende da AWS nem do piloto; C10 em andamento

## Etapas

| Etapa | Situação |
|---|---|
| 1 Descoberta · 2 Requisitos · 3 Arquitetura · 4 Dados · 5 Roadmap · 6 Protótipos | Aprovadas (ADRs 0001–0020 aceitos) |
| 7 Implementação | Em andamento: C1A.1, C1A.2, C1B.1, C1B.2, C1C.1, C1C.2, C1C.3, C2.1, C2.2, C3.1, C3.2, C3.3, C3.4, C4.1, C4.2, C4.3, C4.4, C5.1, C5.2, C5.3, C6.1, C6.2, C6.3, C6.4, C7.1, C7.2, C8.1 e C8.2 aprovados, com o novo visual, o menu por categoria e o calendário de provas (ADRs 0021 a 0047 aceitos); C9.1 a C9.4 aprovados (ADRs 0048 a 0051 aceitos); C10 em andamento |
| 8 Qualidade e implantação | Código de produção, deploy, migração e treinamento prontos na C9.4; nada aplicado na AWS |

## Ciclo C1A dividido em duas entregas

| Entrega | Escopo | Situação |
|---|---|---|
| **C1A.1** | Backend: repositório, settings, `core` (base de models, LGPD, criptografia, contexto, eventos/outbox, tarefas, logs, erros, saúde), multi-tenancy, `audit` particionado, models mínimos de `platform`/`identity`, Docker Compose com PgBouncer, CI, MkDocs | **Aprovado** |
| **C1A.2** | Frontend Next.js 16 com proxy de segurança, BFF e sessão em cookies `__Host-` (ADR-0011/0022); design system base, Storybook e axe no CI (ADR-0020); contrato OpenAPI versionado; Terraform de dev e staging (ADR-0021) | **Aprovado** |

## Ciclo C1B dividido em duas entregas

| Entrega | Escopo | Situação |
|---|---|---|
| **C1B.1** | Backend: resolução de tenant (domínio, `X-Tenant` em hosts internos, Console), login JWT com MFA TOTP, códigos de recuperação, bloqueio, rate limiting, recuperação e troca de senha, convites, vínculos, RBAC/ABAC (`access`), acesso temporário do suporte, provisionamento de tenants, módulos por plano, faturas manuais, API do Console e consulta/exportação da auditoria (tenant e plataforma) | **Aprovado** |
| **C1B.2** | Frontend: login, MFA, recuperação de senha, aceite de convite e seleção de instituição no BFF (DT-07); telas de usuários, perfis, suporte e auditoria; telas do Console; navegação por permissão (DT-16); observabilidade (DT-03: log por requisição e ADR-0026) | **Aprovado** |

Documentação: [identidade-e-acesso.md](docs/modulos/identidade-e-acesso.md), [plataforma.md](docs/modulos/plataforma.md) e [matriz de permissões](docs/seguranca/matriz-permissoes.md).

O roadmap previa as duas partes em 3 sprints. A divisão não muda o prazo do C1A; foi feita para revisão incremental.

## Ciclo C1C dividido em três entregas

| Entrega | Escopo | Situação |
|---|---|---|
| **C1C.1** | `institution` (backend e telas): unidades, períodos letivos e etapas, calendário acadêmico com cálculo de dias letivos e alerta de mínimo, parâmetros tipados por instituição ou unidade com histórico, numeração de RA; vínculo dos escopos de perfil (`RoleAssignment.unit_id`) às unidades | **Aprovado** ([nucleo.md](docs/modulos/nucleo.md)) |
| **C1C.2** | `people` (backend): pessoa única, contatos, endereços com consulta de CEP (`AddressLookup`), duplicidade, aluno com RA, responsáveis e vínculos (RN-CAD-002 a 005), saúde e necessidades especiais cifradas com leitura auditada, contatos de emergência, autorizados a buscar, professor, funcionário, anonimização | **Aprovado** ([pessoas.md](docs/modulos/pessoas.md)) |
| **C1C.3** | `documents` (upload S3 com URL pré-assinada, versões, validade, fotos) e telas de pessoas (aluno, responsáveis, saúde restrita, professores, funcionários, documentos) | **Aprovado** ([documentos.md](docs/modulos/documentos.md)) |

Proposta de escopo, **a confirmar** com o Product Owner:

- RF-CAD-013 (estrutura acadêmica da escola) e RF-CAD-015 (salas) ficam no C2, no app `curriculum`, onde o modelo de dados e o ADR-0014 já os colocam. O roadmap os lista no C1C.
- RF-CAD-016 (anonimização): no C1C.2 entra o serviço de anonimização da pessoa, bloqueado enquanto houver vínculo acadêmico ou financeiro (RN-CAD-007). O fluxo de solicitação do titular fica no C7 (`privacy`). Os prazos de guarda dependem do AV-09.

## Ciclo C2 dividido em duas entregas (divisão aprovada em 2026-12-20)

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C2.1** | `curriculum` (backend e telas): cursos (`Program`) por unidade, matrizes versionadas com níveis e componentes, catálogo de disciplinas, pré-requisitos, salas (`Room`) | RF-CAD-013, RF-CAD-014, RF-CAD-015; ADR-0014 — **Aprovado** ([estrutura-academica.md](docs/modulos/estrutura-academica.md)) |
| **C2.2** | Turmas (`ClassGroup`), turma-disciplina (`Section`) geradas a partir da matriz, atribuição docente (`TeachingAssignment`) e escopo ABAC do professor (RN-ACA-006); telas | RN-MAT-001 (capacidade), RN-ACA-006; R-A09 — **Aprovado** |

## Ciclo C3 dividido em quatro entregas (divisão aprovada em 2026-12-20)

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C3.1** | App `communication`: comunicados segmentados por unidade, perfil e turma, confirmação de leitura, e-mail em fila (SES por SMTP), modelos de mensagem, preferências; telas | RF-COM-001, RF-COM-002 (e-mail), RF-COM-003; ADR-0030 — **Aprovado** ([comunicacao.md](docs/modulos/comunicacao.md)) |
| **C3.2** | App `portal`: shell PWA (manifest, service worker, offline), contexto com seletor de aluno e de instituição; Web Push (VAPID) | RF-POR-001, RF-POR-004, RF-COM-002 (push), RNF-USA-02; ADR-0019 — **Aprovado** ([portal.md](docs/modulos/portal.md)) |
| **C3.3** | App `imports`: CSV/Excel com staging, validação, prévia, relatório de rejeições, confirmação e origem legada | RF-IMP-001, RF-IMP-002, RF-IMP-004; ADR-0031 — **Aprovado** ([importacao.md](docs/modulos/importacao.md)) |
| **C3.4** | Spike de assinatura eletrônica (`SignatureProvider` falso e comparação de provedores) + painel de início da direção | ADR-0018 — **Aprovado** (escolha final do provedor depende de sandbox) |

RF-IMP-003 (saldos financeiros em aberto) foi movido para o C6, junto com o financeiro.

## Ciclo C4 dividido em quatro entregas (divisão aprovada em 2026-12-24)

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C4.1** | App `enrollment`: matrícula na educação básica com vagas, responsável financeiro, efetivação com turmas-disciplina e evento `EnrollmentConfirmed`; telas | RF-MAT-005, RF-MAT-012, RN-MAT-001, RN-MAT-008; ADR-0032 — **Aprovado** ([matricula.md](docs/modulos/matricula.md)) |
| **C4.2** | Documentos exigidos e conferência; contrato por modelo com `SignatureProvider` (adaptador falso e papel; o real depende de sandbox); bloqueio da efetivação | RF-MAT-006, RN-MAT-006; ADR-0033 — **Aprovado** ([matricula.md](docs/modulos/matricula.md)) |
| **C4.3** | Pré-matrícula online em página pública e rematrícula por campanha no portal | RF-MAT-004, RF-MAT-007, RN-MAT-003, RN-MAT-004; ADR-0034 — **Aprovado** ([matricula.md](docs/modulos/matricula.md)) |
| **C4.4** | Movimentações (transferência, trancamento, cancelamento, reingresso) e declaração de transferência | RF-MAT-009, RF-MAT-010, RN-MAT-005; ADR-0035 — **Aprovado** ([matricula.md](docs/modulos/matricula.md)) |

Bolsas e descontos (RF-MAT-011) e o spike do gateway (ADR-0017) passaram para junto do C6, onde fica o app `finance`.

## Ciclo C5 dividido em três entregas

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C5.1** | App `academic`: diário, chamada, frequência e alertas de faltas; telas do professor, da Coordenação e do portal | RF-ACA-001, RF-ACA-018, RN-ACA-006, RN-ACA-008, RN-ACA-009; ADR-0036 — **Aprovado** ([academico.md](docs/modulos/academico.md)) |
| **C5.2** | Sistema de avaliação, notas, recuperação da etapa, fechamento e reabertura; telas do professor e da Direção | RF-ACA-002 a RF-ACA-006, RN-ACA-003, RN-ACA-005, RN-ACA-007; ADR-0037 — **Aprovado** ([academico.md](docs/modulos/academico.md)) |
| **C5.3** | Recuperação final, resultado final, conselho, boletim e histórico escolar | RF-ACA-006 a RF-ACA-010, RF-POR-002, RN-ACA-001, RN-ACA-002, RN-ACA-004; ADR-0038 — **Aprovado** ([academico.md](docs/modulos/academico.md)) |

## Ciclo C6 dividido em quatro entregas

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C6.1** | App `finance`: planos de pagamento, geração de parcelas e ajuste nas movimentações; telas | RF-FIN-001, RF-FIN-002, RF-FIN-014; ADR-0039 — **Aprovado** ([financeiro.md](docs/modulos/financeiro.md)) |
| **C6.2** | Descontos e bolsas com alçada, encargos, baixa manual, estorno e bloqueio da rematrícula por débito | RF-FIN-003, RF-FIN-006, RF-MAT-011, RN-MAT-003; ADR-0040 — **Aprovado** ([financeiro.md](docs/modulos/financeiro.md)) |
| **C6.3** | Gateway (boleto, PIX, webhook) e Financeiro no portal. Homologação do Asaas **depende de conta de sandbox aberta pelo Product Owner** | RF-FIN-004, RF-FIN-005, RF-POR-003; ADR-0017, ADR-0041 — **Aprovado** ([financeiro.md](docs/modulos/financeiro.md)) |
| **C6.4** | Régua de cobrança, saldos em aberto importados e inadimplência no painel | RF-FIN-008, RF-IMP-003; ADR-0042, ADR-0043 — **Aprovado** ([financeiro.md](docs/modulos/financeiro.md), [importacao.md](docs/modulos/importacao.md)) |

## Ciclo C7 dividido em duas entregas (divisão aprovada em 2026-12-26)

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C7.1** | App `privacy`: pedidos dos titulares, relatório, eliminação e consentimentos; perfil Encarregado de dados; telas do backoffice e do portal | RF-CAD-016, RF-POR-011, RN-LGPD-002 a 004, 006 e 007; ADR-0044 — **Aprovado** ([privacidade.md](docs/modulos/privacidade.md)) |
| **C7.2** | Relatórios operacionais em Excel e PDF, com a exportação dos inadimplentes | RF-BI-002; ADR-0045 — **Aprovado** ([relatorios.md](docs/modulos/relatorios.md)) |

A VALIDAR da C7.1 (Jurídico e DPO): prazo de 15 dias para responder e 15 dias de disponibilidade do relatório (AV-01, AV-09); quem pede pelo menor e a partir de que idade ele pede sozinho; revogação por qualquer responsável legal; acesso do Encarregado ao cadastro; leitura de saúde e atendimento de pedidos pelo Administrador; permanência da conta global, da auditoria antiga e das mensagens que citam o aluno.

Decidido em 2026-12-26: MFA de Direção e Supervisão continua opcional por enquanto; rever antes da produção.

A VALIDAR da C7.2: quem exporta cada relatório (Product Owner); guarda e descarte dos arquivos baixados (DPO); conteúdo e assinaturas exigidos nas atas pela rede de ensino (Jurídico/Regulatório).

## Ciclo C8 dividido em duas entregas (divisão aprovada em 2026-12-26)

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C8.1** | Meus dados no portal, com aprovação dos campos críticos pela Secretaria | RF-POR-006; ADR-0046 — **Aprovado** ([portal.md](docs/modulos/portal.md#7-meus-dados-c81)) |
| **C8.2** | Resumo acadêmico no início do portal e escolha do plano de pagamento na rematrícula | RF-POR-002, RF-POR-005; ADR-0047 — **Aprovado** ([portal.md](docs/modulos/portal.md#8-resumo-academico-no-inicio-c82), [matricula.md](docs/modulos/matricula.md#9-rematricula-c43)) |

Já entregues em ciclos anteriores: notas, frequência e provas (C5), Financeiro (C6.3) e direitos do titular (C7.1). A tela real de assinatura depende da conta de sandbox do provedor.

A VALIDAR da C8.1: lista de campos críticos, inclusive o nome social, e aprovação sem separação por unidade (Product Owner); apagamento dos valores pedidos (DPO); um só responsável mudar o endereço e os contatos de emergência em disputa de guarda (Jurídico).

A VALIDAR da C8.2: quais planos oferecer às famílias (Product Owner e Financeiro); vencimentos do contrato quando a efetivação demora (Jurídico).

## Ciclo C9 dividido em quatro entregas (divisão aprovada em 2026-12-27)

| Entrega | Escopo | Situação |
|---|---|---|
| **C9.1** | Desempenho com volume: base de medição com o piloto × 3, listas paginadas, resumos do painel, consultas constantes | RNF-DES-01, RNF-DES-03 — **Aprovado** ([desempenho.md](docs/arquitetura/desempenho.md)) |
| **C9.2** | Observabilidade, backup com restauração testada e runbooks de incidente | RNF-OBS-01 a 03, RNF-DIS-02/03; ADR-0048 — **Aprovado** ([operação](docs/operacao/README.md)). RPO e RTO só podem ser medidos no RDS |
| **C9.3** | Segurança (preparo do pentest) e testes de ponta a ponta | RNF-SEG-03, RNF-USA-01; ADR-0049 — **Aprovado** ([verificação](docs/seguranca/verificacao-asvs.md), [testes](docs/operacao/testes-ponta-a-ponta.md)). O pentest depende de fornecedor e do staging |
| **C9.4** | Produção, migração do legado e treinamento | RF-IMP-006, RF-IMP-007; ADR-0050, ADR-0051 — **Aprovado** ([produção](docs/operacao/implantacao-em-producao.md), [migração](docs/operacao/migracao-do-legado.md), [virada](docs/operacao/virada-e-acompanhamento.md)). Aplicar na AWS, ensaiar com dados reais e treinar pessoas dependem da conta AWS, do piloto e do AV-01 |

O material para clientes fica em `material-cliente/` (apresentação, documentação, manuais e treinamento). Revise-o quando uma tela ou regra mudar.

A medição fica em `backend/perf` e usa um banco próprio (`alvorvia_perf`), nunca o de desenvolvimento.

Depois do C6, o Product Owner quer um **assistente de IA** no sistema (o roadmap previa a R4). Proposta: só consulta, uso interno, com as permissões do próprio usuário. Exige ADR próprio e avaliação do DPO antes de enviar dados a um provedor.

Isso confirma a proposta do C1C: RF-CAD-013 e RF-CAD-015 entram no C2.1, no app `curriculum`.

## Ciclo C10: módulos antecipados (autorizado pelo Product Owner em 2026-12-27)

| Entrega | Escopo | Situação |
|---|---|---|
| **C10.1** | Contas a pagar, fornecedores e fluxo de caixa | RF-FIN-010, em parte; ADR-0052 — **Aprovado** ([financeiro.md](docs/modulos/financeiro.md#contas-a-pagar-e-fluxo-de-caixa-c101)) |
| **C10.2** | Ocorrências disciplinares, com ciência do responsável | RF-EAD-002; ADR-0054 — **Aprovado** em 2026-12-28 ([pedagogico.md](docs/modulos/pedagogico.md)) |
| **C10.3** | Tela única de documentos pendentes | Sem requisito próprio; amplia RF-MAT-006; ADR-0055 — **Aprovado** em 2026-12-28 ([matricula.md](docs/modulos/matricula.md#12-documentos-pendentes-c103)) |
| **C10.4** | Quadro de horários por turma, com conflitos de professor e sala | RF-ACA-012, antecipado da R2; ADR-0056 — **Aprovado** em 2026-12-28 ([horarios.md](docs/modulos/horarios.md)) |
| **C10.5** | Almoxarifado; para vendas, só a [proposta de regras](docs/requisitos/proposta-vendas.md) | RF-SUP-001, antecipado da R3; ADR-0057 (proposto) — **Aguardando aprovação** ([almoxarifado.md](docs/modulos/almoxarifado.md)) |
| **C10.6** | Férias e afastamentos | RF-RH-003, sem ponto |

A VALIDAR da C10.1: limite de R$ 1.000 sem aprovação (Direção); quem lança, aprova e consulta (Product Owner); Financeiro de uma só unidade alterar fornecedores e categorias da escola inteira (Product Owner); retenção de tributos e guarda de comprovantes (Contabilidade); dados do fornecedor pessoa física (DPO).

A VALIDAR da C10.2: prazo de ciência de 3 dias, medidas e quem pode aplicá-las (regimento; Direção e Jurídico); Supervisão, Secretaria e responsável pedagógico que não é o legal sem acesso, e uso dentro do módulo acadêmico (Product Owner); aluno menor não ver as próprias ocorrências (Direção); prazo de guarda e eliminação (DPO e Jurídico).

A VALIDAR da C10.3: cobrar documentos de matrículas já ativas, inclusive as importadas (Product Owner e Secretaria); consulta pela Orientação (Product Owner); o que a escola pode fazer quando a família não entrega (Jurídico).

A VALIDAR da C10.4: quem monta (Direção e Secretaria) e quem consulta (Product Owner); auxiliar contar no conflito e turmas juntas na mesma aula (Direção e Secretaria); nome do professor no horário do portal (Product Owner e DPO); aviso à família quando o quadro muda (Product Owner).

A VALIDAR da C10.5: quem cuida, consulta e pede material (Product Owner); atender o próprio pedido e a falta de aprovação da requisição (Direção); Secretaria de uma só unidade alterar os itens da escola inteira (Product Owner); valor e guarda contábil do estoque (Contabilidade); vendas: documento fiscal, tributos e atividades do CNPJ (Contabilidade), exigência de compra na escola e troca (Jurídico).

**Material Design 3 (ADR-0053, aceito):** aplicado a toda a aplicação em 2026-12-27, a pedido do Product Owner, inclusive nas telas de acesso, que ele havia pedido para refazer — **aprovado em 2026-12-27**. As imagens dos manuais e da apresentação ainda mostram o visual anterior; refazer uma única vez, ao fim do C10.

## Decisões tomadas na implementação (não exigiram ADR novo)

- Gatilho append-only da auditoria em SQL na migração, em vez de `django-pgtrigger`.
- `User.email` com `unique=True` (exigência do Django para `USERNAME_FIELD`).
- `AuditEntry.ActorType.ANONYMOUS`.
- Schema OpenAPI exige autenticação fora do ambiente local.
- `/healthz` e `/readyz` atendidos antes da resolução de tenant.
- Dependências com faixas que excluem versões com vulnerabilidade conhecida (`cryptography>=50`, `djangorestframework>=3.18.2`, `pytest>=9.0.3`).

Detalhes: [docs/modulos/fundacao.md §5](docs/modulos/fundacao.md#5-decisoes-de-implementacao-deste-ciclo).

No C1A.2, as decisões com impacto arquitetural viraram ADRs propostos:

- **ADR-0021:** Terraform com módulos locais e uma raiz por ambiente; estado em S3 com bloqueio nativo; segredos fora do estado; OIDC no CI; PgBouncer como serviço ECS em vez de RDS Proxy.
- **ADR-0022:** Next.js 16 com `proxy.ts`; CSP com nonce e todas as páginas dinâmicas; cookies `__Host-`; CSRF por mesma origem; axe sobre as stories; contrato em `docs/api/openapi.yaml`.

As demais decisões estão em [frontend-shell.md §5](docs/modulos/frontend-shell.md#5-decisoes-de-implementacao-deste-ciclo).

No C1B.1, as decisões com impacto arquitetural viraram ADRs propostos:

- **ADR-0023:** login em etapas com tokens de pré-autenticação assinados e de uso único; JWT com chave própria, `aud`/`iss` e claims `ctx`, `tid` e `amr`; sem versão de perfis no token; revogação por `tokens_valid_after` e blacklist do refresh; MFA TOTP com `pyotp`.
- **ADR-0024:** apps do `public` consultam o schema do tenant por portas em `apps.core.ports`, registradas pelo app de tenant; `audit` passa a ser app compartilhado (resolve DT-01).

As demais decisões estão em [identidade-e-acesso.md §5](docs/modulos/identidade-e-acesso.md#5-decisoes-de-implementacao-deste-ciclo) e [plataforma.md §4](docs/modulos/plataforma.md#4-decisoes-de-implementacao-deste-ciclo).

No C1B.2, as decisões com impacto arquitetural viraram ADRs (aceitos em 2026-12-19):

- **ADR-0025:** renovação da sessão no servidor Next.js (proxy e BFF), com uma única chamada de refresh por processo; cookies `__Host-alv_at/rt/pa`; rota `/api/auth/[action]`; sessão de instituição nunca no host do Console; IP do cliente contado a partir do fim do `X-Forwarded-For` (`TRUSTED_PROXY_COUNT`). Corrige uma falha anterior: o IP podia ser forjado.
- **ADR-0026:** observabilidade com OpenTelemetry, coletor ADOT, X-Ray, Managed Prometheus e Grafana. Erros no Sentry, condicionado ao DPO. Implementação antes da Etapa 8; até lá, vale o log `http_request` por requisição.

Demais decisões e desvios dos wireframes (campo único de código MFA; provisionamento em formulário único): [frontend-acesso.md](docs/modulos/frontend-acesso.md).

## Como verificar

Ver [docs/modulos/fundacao.md §6](docs/modulos/fundacao.md#6-execucao). Resultado em 2026-12-18 (Windows, Python 3.12, PostgreSQL 16.2 local):

- ruff, formatação, mypy estrito, import-linter (3 contratos), `check`, `check --deploy`, `makemigrations --check`, dicionário `--check`: **sem pendências**;
- pytest: **34 testes passando**, cobertura **91,8%**;
- teste de concorrência de `search_path`: passou 5 vezes seguidas **com conexão direta**;
- `pip-audit`: sem vulnerabilidades conhecidas;
- `mkdocs build --strict`: sem links quebrados.

**Não verificado localmente:** o teste via PgBouncer (`-m pgbouncer` com `DATABASE_URL` no PgBouncer), o `docker compose` e os workflows do GitHub Actions. Na máquina de desenvolvimento não há Docker, e o PgBouncer não roda nativamente no Windows. A primeira execução do CI é o portão do critério de saída R-A03.

Resultado do C1A.2 em 2026-12-18 (Windows, Node 26 local; o CI usa Node 24):

- frontend:
  - Prettier, ESLint sem avisos e TypeScript estrito: sem pendências;
  - **122 testes** passando, incluindo axe em todas as stories, com cobertura de **93,5%** das linhas;
  - `next build`, `storybook build`, `pnpm audit` e tipos da API sincronizados: sem pendências;
  - teste de fumaça com `next start`: CSP com nonce em 100% dos scripts, redirecionamento para o login, 404 por host e área, 403 em CSRF e 502 padronizado;
- Terraform 1.17.3:
  - `fmt`, `validate` (bootstrap, dev, staging) e **5 testes de plano** passando;
  - checkov com **602 verificações aprovadas e 0 falhas**; as exceções estão justificadas.

**Não verificado no C1A.2:**

- `docker build` das imagens e o serviço `web` no Compose (não há Docker na máquina);
- `terraform plan` e `apply` contra a AWS (não há conta nem credenciais);
- os workflows `frontend`, `infra` e `security` no GitHub.

Resultado do C1B.1 em 2026-12-18 (Windows, Python 3.12, PostgreSQL 16 local):

- backend:
  - pytest: **114 testes** passando, cobertura de **89%**;
  - ruff, formatação, mypy estrito (113 arquivos), import-linter (3 contratos), `check`, `makemigrations --check` e dicionário de dados: sem pendências;
  - OpenAPI (`spectacular --validate --fail-on-warn`) com 51 operações; tipos do frontend regenerados e `typecheck` sem erros;
- Terraform: `fmt`, `validate` e 5 testes de plano passando;
- `mkdocs build --strict`: sem links quebrados.

**Não verificado no C1B.1:** envio real de e-mail (SES; localmente, locmem e Mailpit), `docker compose` com o Mailpit, o teste via PgBouncer e os workflows no GitHub.

Resultado do C1B.2 em 2026-12-18:

- frontend:
  - Vitest: **235 testes** passando; cobertura de 91,4% das instruções, 81,8% dos ramos, 92,7% das funções e 93,6% das linhas;
  - Prettier, ESLint sem avisos e `typecheck`: sem pendências;
  - `next build`: 30 rotas mais o proxy; `build-storybook` concluído; axe em todas as stories;
- backend:
  - **123 testes** passando, cobertura de **89%**;
  - ruff, mypy, import-linter, `makemigrations --check` e dicionário de dados: sem pendências;
  - OpenAPI validada e idêntica a `docs/api/openapi.yaml`;
- Terraform: `fmt`, `validate` e 5 testes de plano passando.

**Não verificado no C1B.2:** fluxo completo no navegador contra a API real (com `docker compose`), leitor de tela e contraste em navegador (DT-15), e o comportamento do `X-Forwarded-For` na AWS.

## Débitos técnicos

| ID | Débito | Quando resolver |
|---|---|---|
| ~~DT-01~~ | Trilha de auditoria da plataforma no schema `public` | **Resolvido no C1B.1** (ADR-0024) |
| DT-02 | Papel de banco sem `TRUNCATE` em `audit_entry` e papel separado para expurgo | Etapa 8 (Terraform/RDS) |
| DT-03 | OpenTelemetry pronto no backend (C9.2) e desligado. Faltam o coletor ADOT, os painéis, o rastreamento no Next.js e o Sentry (DPO) | Primeiro ambiente AWS |
| ~~DT-04~~ | Rate limiting (RNF-SEG-06) | **Resolvido no C1B.1** (throttles `auth` e `auth_sensitive`; WAF no ALB) |
| DT-06 | Material for MkDocs entra em fim de vida em 2027-05-05; o sucessor indicado pelo mantenedor é o Zensical | Avaliar até 2027-04 |
| ~~DT-07~~ | Login, refresh, MFA e seleção de instituição no BFF | **Resolvido no C1B.2** (ADR-0025) |
| DT-08 | Domínio próprio do tenant no frontend (consulta à API de domínios) | C1B ou C1C |
| ~~DT-09~~ | Backend resolver o tenant por `X-Tenant` conferido com a claim `tid` | **Resolvido no C1B.1** (`TenantResolutionMiddleware`, `TENANT_HEADER_HOSTS`) |
| DT-10 | Marca e nome da instituição carregados do tenant (HU-PLT-004) | C1C |
| DT-11 | Redis com AUTH/RBAC (hoje: TLS e security group) | Etapa 8 |
| DT-12 | Rotação automática da senha do banco (Lambda do Secrets Manager) | Etapa 8 |
| DT-13 | Segunda cópia em outra conta pronta no Terraform (C9.4, ADR-0048), sem aplicar. Faltam logs de acesso do S3 e CloudTrail data events (RNF-DIS-03) | Etapa 8 |
| DT-14 | Pipeline de deploy escrito e testado contra ECS simulado (C9.4, ADR-0051). Falta executá-lo na AWS | Primeiro ambiente AWS |
| ~~DT-15~~ | Acessibilidade em navegador real (contraste) e testes E2E | **Resolvido na C9.3** (ADR-0049) |
| ~~DT-16~~ | Permissões da navegação alinhadas ao catálogo do app `access` | **Resolvido no C1B.2** (`lib/navigation.ts`, `lib/server/session.ts`) |
| DT-17 | Rejeitar senhas vazadas (Have I Been Pwned com k-anonimato), se aprovado | A VALIDAR; Etapa 8 |
| DT-18 | E-mail pelo SES escrito (C9.4): domínio, DKIM, DMARC, alarmes e envio pela API. Faltam aplicar e sair da sandbox | Primeiro ambiente AWS |
| DT-19 | T-053: lista de acessos de suporte vigentes para o suporte da plataforma (falta endpoint) | C1C ou ciclo da plataforma |
| DT-21 | **Rotina de notificações do sistema no sino**, pedida pelo Product Owner em 2026-12-27. O sino já abre o painel, mas só mostra comunicados não lidos. Falta a caixa de notificações por usuário (hoje `notify` só envia e-mail e push), a rotina que a alimenta e a marcação de lida. A VALIDAR: quais eventos avisam cada perfil | Ciclo próprio, depois do C10 |
| DT-20 | Renovação concorrente do mesmo refresh em tarefas diferentes do `web` (ADR-0025): medir e, se preciso, lock no Redis | Após as métricas (DT-03) |

## A VALIDAR (infraestrutura)

- Domínio `alvorvia.com.br` registrado e zona no Route 53 (IDs em `envs/*/terraform.tfvars`).
- Organização de contas AWS: o ADR-0021 recomenda uma por ambiente.
- Repositório GitHub definitivo (`owner/repo`) para o OIDC.
- Orçamento de infraestrutura. Estimativa: US$ 300 a 450/mês em dev e US$ 800 a 1.200/mês em staging ([terraform.md §6](docs/infraestrutura/terraform.md#6-custos-estimados)).

## A VALIDAR (C1B.1)

- Validade do convite: 7 dias.
- Acesso do suporte: duração máxima de 72 h e escopo somente leitura.
- Prazo de retenção após cancelamento do tenant (RN-LGPD-005).
- Verificação de senhas vazadas (DT-17).
- Planos e preços (não semeados).
- Dependências entre módulos.
- Tag da imagem `axllent/mailpit:v1.29` (não conferida sem Docker).

## A VALIDAR (decisões de 2026-12-25)

- Perfil Supervisão escolar: consultas além do calendário de provas. MFA opcional: decidido em 2026-12-26, por enquanto.
- DPO: nome do aluno e disciplinas no e-mail do calendário de provas.

## A VALIDAR (C6.3)

- ADR-0041.
- Homologação do Asaas em sandbox ([asaas.md](docs/arquitetura/integracoes/asaas.md)).
- DPO: envio de nome e CPF de quem paga ao gateway.
- Emissão 10 dias antes do vencimento; tolerância de 2 centavos.
- Vencimento em fim de semana pago na segunda-feira sem encargos; feriado vai para conferência.

## A VALIDAR (C6.2)

- ADR-0040.
- AV-08 (Jurídico): percentuais e base de cálculo de multa e juros; bloqueio da rematrícula por qualquer parcela vencida em aberto.
- Limite de 20% para o Financeiro conceder sem aprovação.
- Aprovação sempre por outra pessoa, mesmo em escola com um só responsável.
- Pontualidade aplicada depois dos outros descontos.
- Vencimento em fim de semana ou feriado: hoje, os juros contam.
- Desconto de irmãos lançado à mão, sem verificação automática.
- Só pagamento integral; parcial e acordo ficam no R2 (RF-FIN-009).

## A VALIDAR (C6.1)

- Um só plano ativo por série (hoje a família não escolhe entre 10 e 12 vezes).
- Quem entra depois do início paga só as parcelas restantes (padrão) ou todas.
- AV-08 (Jurídico): cobrança em cancelamento, transferência e trancamento.
- Valor na troca de unidade: hoje, mantido.
- Vencimento em fim de semana ou feriado: hoje, não é deslocado.
- UX-Q05: primeira parcela no ato da matrícula é opção do plano, desligada por padrão.
- Administrador com todas as permissões do Financeiro, embora a matriz de perfis o descreva como leitor.

## A VALIDAR (C5.3)

- AV-02: regra e nota mínima da recuperação final; se o conselho pode rever reprovação por frequência (`academic.council_overrides_attendance`).
- Resultado por conceito igual ao da última etapa; média de quem entrou no meio do ano.
- Aluno que falta à recuperação final: hoje o professor precisa lançar uma nota.
- Quem participa do conselho, quem publica o resultado e a necessidade de conselho por etapa.
- Modelo do histórico escolar de cada sistema de ensino, assinaturas e dados obrigatórios (Secretaria e Jurídico).
- Dependência e progressão parcial (não implementadas).
- UX-Q03: notas parciais fora do portal.

## A VALIDAR (C5.2)

- AV-02: escala, nota mínima da etapa e do ano, fórmula, arredondamento e recuperação do piloto. Os valores iniciais da tela (0 a 10, mínimo 6) são só sugestão.
- Quem fecha a etapa: hoje o professor alocado ou a Direção.
- Reabertura só pelo perfil Direção; a RN-ACA-007 cita a Coordenação.
- Recuperação aberta a qualquer aluno, e não só a quem ficou abaixo da nota mínima.
- Quem pode ler o parecer descritivo (DPO); texto do aviso de correção à família.

## A VALIDAR (C5.1)

- AV-02: frequência mínima e equivalência entre hora e hora-aula (especialista pedagógico).
- Alertas em 50% e 80% do limite de faltas; destinatários (Direção e família).
- Aula só em dia letivo: reposição exige evento letivo no calendário.
- Falta justificada conta como falta, sem abono automático, inclusive nos casos previstos em lei (Jurídico).
- Quem pode ler o motivo da falta (DPO); prazo de lançamento do professor.
- O Administrador corrige diários com justificativa, por causa da RN-IAM-006. A atribuição do perfil Orientação foi resolvida em 2026-12-25 por exceção na regra (ADR-0007).

## A VALIDAR (C4.4)

- ADR-0035: mesma matrícula na transferência interna; saídas agendáveis; evento só na aplicação.
- Trancamento na educação básica, em especial na idade de escolaridade obrigatória (Jurídico).
- Vaga trancada continua reservada; prazo máximo de trancamento não definido.
- Texto e assinatura da declaração de transferência (Secretaria/Regulatório).
- Aditivo ou distrato do contrato em transferência e cancelamento (Jurídico).
- Transferência entre unidades exige permissão nas duas.
- Política de parcelas por tipo de movimentação (Financeiro), implementada no C6.

## A VALIDAR (C4.3)

- ADR-0034: página pública com protocolo e código; rematrícula por campanha.
- Prazos de expurgo da pré-matrícula: 7 dias (rascunho) e 90 dias (decidida) (AV-09).
- Texto de ciência do formulário público e base legal da coleta (DPO).
- A família escolhe a turma entre as que têm vaga (UX-Q02); a efetivação é manual (UX-Q01); primeira parcela no ato (UX-Q05) fica para o C6.
- Bloqueio da rematrícula por débito desligado por padrão; limites legais com o Jurídico (AV-08).
- Série seguinte proposta sem conferir aprovação, que só existe a partir do C5.
- Aviso à Secretaria só pelo painel de início, sem e-mail.
- Adultos não usam a pré-matrícula online.

## A VALIDAR (C4.2)

- ADR-0033: modelo em texto simples com reportlab; assinatura assíncrona.
- Só a Direção dispensa documentos e configura exigências e modelo; a Secretaria gera e acompanha o contrato.
- As duas exigências (documentos e contrato) vêm ligadas por padrão. Sem modelo publicado, a escola não consegue efetivar enquanto o parâmetro do contrato estiver ligado.
- Prazo de 15 dias para assinar; contrato com nome civil; só o responsável financeiro assina (a escola não assina no provedor).
- Efetivação continua manual depois da assinatura.
- Laudo médico, decisão judicial e "outro" não podem ser exigidos.
- Texto do contrato: responsabilidade do jurídico de cada escola.
- Adaptador real: ZapSign, com o ciclo completo conferido no ambiente de testes em 2026-12-30; falta o aviso real, que exige staging ([zapsign.md](docs/arquitetura/integracoes/zapsign.md)).
- Exceção do `pillow` (CVE-2026-137940) no portão `security`, aprovada em 2026-12-25 e **válida até 2027-03-31**: atualizar o pacote quando houver correção (ADR-0033).

## A VALIDAR (C4.1)

- Permissões: Direção e Secretaria matriculam; Orientação consulta; só a Direção matricula acima da capacidade (com justificativa).
- Matrícula pendente reserva vaga; prazo para expirar pendentes não definido (ADR-0032).
- Cadastro incompleto bloqueia a matrícula; RN-MAT-006 (documentos e contrato) bloqueia a efetivação desde a C4.2.
- Aluno pode ser matriculado em turma de unidade diferente da sua unidade de vínculo principal.
- Ensino superior fica fora da C4.1.

## A VALIDAR (C3.4)

- Provedor de assinatura: ZapSign, escolhida pelo Product Owner em 2026-12-29. Faltam a proposta comercial e o plano que inclui a API.
- AV-05 (nível mínimo de assinatura) e E6/AV-01 (dados no Brasil) continuam com Jurídico e DPO.
- Regras do painel de início: aviso 15 dias antes do fim do período; alerta para comunicados com menos de 80% de confirmação; eventos dos próximos 30 dias.

## A VALIDAR (C3.3)

- Permissão `imports.job.manage` para Administrador e Secretaria, sem escopo por unidade.
- Limites de 5 MB e 5.000 linhas por planilha; prazo de 90 dias para apagar o conteúdo das linhas (ADR-0031).
- Pessoa já cadastrada com o mesmo CPF é reaproveitada (aviso), sem atualizar os dados dela com os da planilha.
- Alunos importados entram como "candidato"; a matrícula é feita no C4.
- Nova dependência `openpyxl` (MIT) para XLSX.

## A VALIDAR (C3.2)

- Usuário só aluno/responsável é levado do backoffice para o portal; quem tem os dois tipos de perfil escolhe.
- Aluno maior vê só a si mesmo; responsável vê alunos com vínculo vigente e sem restrição de acesso (RN-CAD-005).
- Texto da notificação push: título e 140 primeiros caracteres; avaliar com o DPO se o resumo deve sair da tela de bloqueio.
- Serviços de push aceitos (FCM, Mozilla, Apple, WNS); chave VAPID por ambiente no Secrets Manager.
- Troca de instituição exige novo login no outro host (sessão por tenant, ADR-0023).

## A VALIDAR (C3.1)

- Permissões da comunicação: Direção e Secretaria publicam no escopo de unidade; Direção mantém modelos.
- Público fixado na publicação: quem entra depois não recebe (ADR-0030).
- Filtro por turma alcança só professores alocados; alunos e responsáveis entram com matrícula (C4) e portal (C3.2).
- Limite de 20.000 destinatários por comunicado e até 5 tentativas de envio por e-mail.
- Domínio de envio no SES (DKIM/SPF) e saída do sandbox antes do piloto.

## A VALIDAR (C2.2)

- Capacidade da turma ou oferta acima da capacidade da sala: hoje é bloqueada.
- Perfil Professor sem `curriculum.class.view`: vê só as próprias turmas-disciplina; Orientação consulta todas as turmas da unidade.
- Restrição das adaptações pedagógicas às turmas do professor: depende da matrícula (C4).
- Um titular por intervalo em cada turma-disciplina (cotitularidade não permitida).

## A VALIDAR (C2.1)

- Permissões da estrutura acadêmica por perfil (a matriz de perfis não tem a linha): Direção e Secretaria cadastram; Professor e Orientação consultam.
- Carga horária mínima por etapa na ativação da matriz (AV-02): hoje não é conferida.
- Mais de uma versão vigente da matriz ao mesmo tempo (para turmas de anos de ingresso diferentes).

## A VALIDAR (C1C.3)

- ADR-0029: upload pela API e antimalware pelo GuardDuty Malware Protection for S3.
- Limite de 8 MB por arquivo e tipos aceitos (PDF, JPEG, PNG, WebP).
- Prazo de guarda dos documentos mantidos após a anonimização (AV-09).
- GuardDuty Malware Protection for S3 no Terraform, ainda não aplicado em conta AWS.

## A VALIDAR (C1C.2)

- Emancipação na regra de menoridade (RN-CAD-002): hoje, menos de 18 anos é menor, sem exceção.
- Campos mantidos após a anonimização (nome civil, data de nascimento, CPF e RA, para o histórico escolar) e prazos de guarda (AV-09).
- Base legal da coleta de cor/raça e lista de categorias de necessidades especiais (AV-07).
- Consulta de CEP no ViaCEP: só o CEP sai do sistema; confirmar com o DPO.
- Professor vê adaptações pedagógicas de alunos de qualquer unidade do seu escopo; a restrição às suas turmas depende do C2.

## A VALIDAR (C1C.1)

- AV-02: mínimos de dias letivos e de carga horária, horas letivas por dia, mínimo do superior (parâmetros com padrão sugerido).
- Frequência mínima no ensino superior (padrão 75%, igual ao da básica).
- Permissões do núcleo para o perfil Funcionário (ausente da matriz de perfis; hoje sem acesso).
- ADR-0028 (escopo do cadastro único de pessoas).
- Ambiente local sem `pg_trgm`: decidido (2026-12-19) usar `ILIKE` sem índice quando a extensão faltar; CI e RDS criam o índice trigram.

## A VALIDAR (C1B.2)

- ECS Service Connect e `X-Forwarded-For` (`TRUSTED_PROXY_COUNT` da `api`: 1 ou 2).
- Limite absoluto de sessão. Hoje, a sessão acaba após 12 h de inatividade e o refresh rotativo não tem teto.
- ADR-0026: envio de erros ao Sentry (DPO), SLOs e orçamento de observabilidade. Também a disponibilidade do Managed Prometheus e do Managed Grafana em sa-east-1.

## A VALIDAR (C9.2)

- ADR-0048 aprovado pelo Product Owner em 2026-12-27; falta o parecer do DPO.
- Prazos, conteúdo e canal do aviso de incidente à ANPD e aos titulares (DPO e Jurídico).
- Escala de plantão, contatos e tempos de resposta; quem guarda a cópia externa das chaves; periodicidade da rotação.
- Retenção e acesso dos logs do ALB, que guardam a URL das telas (DPO).

## A VALIDAR (C9.3)

- Limite absoluto da sessão: hoje, quem usa todo dia nunca digita a senha de novo (Product Owner).
- Rejeitar senhas vazadas (DT-17) e MFA da Direção e da Supervisão antes da produção (Product Owner).
- Pentest: fornecedor, orçamento, contrato e autorização (Jurídico), prazo de correção por gravidade ([escopo](docs/seguranca/escopo-do-pentest.md)).

## A VALIDAR (preparo do go/no-go, 2026-12-27)

- Secretaria de uma unidade pode alterar a estrutura curricular da escola inteira? Recomendação: não ([achado 6](docs/seguranca/pentest-interno.md#2-achados)) (Product Owner).
- Oito pontos da [minuta do contrato de tratamento de dados](docs/seguranca/contrato-de-tratamento-de-dados.md#pontos-a-resolver) (Jurídico e DPO).
- Exportar e eliminar os dados de uma escola inteira (RN-LGPD-005) ainda não existe; o contrato depende disso (Product Owner).
- Regra de decisão do [aceite do piloto](docs/operacao/aceite-do-piloto.md#3-regra-de-decisao) e mistura de perfis do [teste de carga](docs/arquitetura/teste-de-carga.md) (Product Owner e piloto).
- **Continuam abertos no go/no-go:** pentest independente, carga em staging, RPO e RTO no RDS, contrato assinado e aceite do piloto.

## A VALIDAR (C9.4)

- Contas AWS (produção e cópia, na mesma organização), domínio, orçamento de produção e quem recebe os alarmes.
- Data de corte da migração: na virada do ano letivo, para não dividir notas e faltas entre dois sistemas (piloto).
- Prazo de guarda do sistema anterior (Jurídico) e modo de conformidade do cofre da segunda cópia (DPO).
- Itens 8 a 11 acrescentados ao go/no-go (Product Owner).
- Revisores obrigatórios do ambiente `prod` no plano atual do GitHub.
- Carga horária e calendário do treinamento (piloto).

## A VALIDAR (publicação no Dokploy, ADR-0058)

- País onde o servidor está (Product Owner). Publicado e acessível desde 2026-12-30; ADR-0058 aceito em 2026-12-31. A Hostinger ficou como reserva.
- Restauração de cópia e aviso real da ZapSign ainda não testados no servidor.

## Próximos passos

1. Respostas aos itens A VALIDAR pendentes.
2. C10, na ordem da tabela do ciclo. Em paralelo, o primeiro ambiente AWS (staging) e a homologação dos provedores.
3. ZapSign: criar a tela de configuração e receber um aviso real no servidor de homologação ([guia](docs/operacao/implantacao-dokploy.md)). Asaas: o Product Owner abre a conta de sandbox (homologar a C6.3).
