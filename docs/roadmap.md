# Roadmap — ALVORVIA Gestão Educacional

| Campo | Valor |
|---|---|
| Etapa | 5 — Roadmap |
| Versão | 1.0.1 |
| Data | 2026-12-18 |
| Status | Aprovado em 2026-12-18 (v1.0.0); correção 1.0.1 na §14 |
| Base | [Requisitos](requisitos/README.md) · [Arquitetura](arquitetura/README.md) · [Dados](dados/README.md) |
| ADRs desta etapa | [ADR-0017](adr/0017-gateway-de-pagamento-mvp.md) (gateway) · [ADR-0018](adr/0018-provedor-assinatura-eletronica.md) (assinatura eletrônica) |

## 1. Objetivo

Este documento consolida o escopo do MVP (R1) e das releases R2 a R4, a sequência de ciclos de implementação (Etapa 7), as dependências entre módulos, as estimativas, o caminho crítico até o piloto e os marcos de decisão.

## 2. Premissas

As premissas marcadas **A CONFIRMAR** sustentam as datas. Se uma delas mudar, o cronograma é recalculado (ver §11).

| ID | Premissa | Situação |
|---|---|---|
| PR-01 | Equipe base: 1 tech lead, 4 devs backend (Python/Django), 2 devs frontend (Next.js), 1 QA, DevOps em meio período, UX em meio período e Product Owner. Ou seja, **6 devs** de produto. | **A CONFIRMAR** (Q-11 definiu o escopo, não o time) |
| PR-02 | Sprints de 2 semanas; início em **2027-01-11** | **A CONFIRMAR** |
| PR-03 | Cliente piloto: uma mantenedora privada de **educação básica** (decisão Q-01) com 1 a 3 unidades e 300 a 1.500 alunos | **A CONFIRMAR**: o piloto ainda não foi identificado |
| PR-04 | O ano letivo de 2028 do piloto começa em fevereiro de 2028, e a rematrícula para 2028 acontece entre outubro e novembro de 2027 | **A CONFIRMAR** com o piloto |
| PR-05 | Respostas aos itens A VALIDAR chegam até as datas-limite da §9 | Dependência externa |
| PR-06 | A cobrança da assinatura do ALVORVIA é manual na R1 (Q-15, RF-PLT-010) | Decidido |

## 3. Visão das releases

| Release | Objetivo de negócio | Conteúdo | Período indicativo |
|---|---|---|---|
| **R1 — MVP** | Operar uma escola de educação básica do cadastro ao boletim e à mensalidade | Fundação, Plataforma (onboarding), IAM, Auditoria, Núcleo, Cadastros, Currículo, Matrícula, Acadêmico básico, Financeiro essencial, Portal (consulta), Comunicação (e-mail/push), Importação, LGPD (direitos do titular) | jan/2027 – dez/2027 (piloto em produção) |
| **R2** | Escalar a venda para escolas e atender o **primeiro cliente de ensino superior** | Financeiro completo (cartão recorrente, NFS-e, negociação, conciliação; contas a pagar antecipado para o C10.1), Secretaria/GED, captação online (CRM, processo seletivo e admissão), Acadêmico superior, Pedagógico (PEI; ocorrências antecipadas para o C10.2), Comunicação ampliada (SMS/WhatsApp), domínio próprio | 1º e 2º trimestres de 2028 |
| **R3** | Completar o ERP administrativo e o regulatório | Suprimentos e Patrimônio, RH, BI e censos (AV-07), EAD/LTI, biblioteca, portaria por QR Code, SSO institucional | 2º semestre de 2028 – 1º trimestre de 2029 |
| **R4** | Diferenciação e automação | IA (evasão, inadimplência; o assistente interno de consulta foi pedido para depois do C6, em 2026-12-24), cobrança automatizada da assinatura, app white label | 2029 |

Os períodos de R2 a R4 são **indicativos**. Eles serão reestimados ao fim da R1, com a velocidade medida da equipe.

### 3.1 Requisitos com release ambígua (resolvido aqui)

| Requisito | R1 | Fica para |
|---|---|---|
| RF-ACA-010 Histórico | Histórico escolar (E) | Histórico acadêmico com CR (U): R2 |
| RF-MAT-010 Movimentações | Transferência, trancamento e cancelamento com efeitos financeiros | Reingresso após trancamento na escola: antecipado na C4.4; reingresso no superior (U): R2 |
| RF-BI-002 Relatórios operacionais | Lista de alunos, ata de notas, frequência por turma, inadimplentes, parcelas por período | Demais relatórios entram com cada módulo |
| RF-PLT-010 Faturamento da assinatura | Registro manual de faturas | Cobrança automatizada: R4 |
| RF-ACA-016 Diploma digital | — | Épico próprio do superior, após AV-05 |

## 4. Estratégia de entrega do MVP: go-live em duas ondas

A data que de fato condiciona o MVP é a **rematrícula do piloto (out–nov/2027)**, e não o início das aulas. Contratos e primeiras parcelas de 2028 nascem na rematrícula; diário e notas só são usados a partir de fevereiro de 2028. Por isso, **recomendo** colocar o sistema em produção em duas ondas:

| Onda | Data-alvo | Escopo em produção | Por quê |
|---|---|---|---|
| **Onda 1 — Comercial** | **2027-10-15** (fim do sprint 20) | Plataforma, IAM, Auditoria, Núcleo, Cadastros, Currículo (turmas 2028), Matrícula pela secretaria, **rematrícula online pelo portal** (RF-MAT-007, RF-POR-005), contrato com assinatura eletrônica, Financeiro essencial, Portal (financeiro, rematrícula e contrato), e-mail/push, Importação, LGPD | Captura a rematrícula 2028 do piloto, que é o maior evento operacional do ano |
| **Onda 2 — Acadêmica** | **2027-12-10** (fim do sprint 24) | Acadêmico básico (diário, frequência, avaliação, fechamento, boletim, histórico), Portal acadêmico, relatórios acadêmicos | Pronto antes do ano letivo, com janeiro reservado para treinar os professores |

**Alternativa considerada:** um único go-live em dezembro/2027. É mais simples, mas obriga o piloto a fazer a rematrícula 2028 no sistema legado e a migrar contratos e parcelas logo em seguida, o que dobra o esforço de migração e aumenta o risco no primeiro mês. Essa alternativa vira o **plano B** se a Onda 1 atrasar (ver §8).

**Desvio da ordem da seção 9.5 do prompt-mestre:** a ordem de construção foi mantida *dentro de cada trilha*. Mesmo assim, Acadêmico e Matrícula/Financeiro correm em paralelo em duas squads, e uma parte de Comunicação (e-mail/push) foi antecipada, porque Matrícula, Financeiro e Portal precisam enviar notificações. A Secretaria/GED continua na R2.

## 5. Ciclos de implementação (Etapa 7)

Cada ciclo segue as **Partes A–I** do prompt-mestre: Plano, Domínio, Serviços, API, Assíncrono, Testes, Documentação, Execução e Fechamento. Também precisa passar pelos portões de qualidade da §10.

**Squads (a partir do sprint 10):**

- **Squad A (Acadêmica):** 2 devs backend e 1 dev frontend.
- **Squad B (Comercial):** 2 devs backend e 1 dev frontend.
- Tech lead, QA, DevOps e UX são compartilhados.

Nos sprints 1 a 9, a equipe inteira trabalha junta no Ciclo 1.

| Ciclo | Sprints | Datas | Squad | Escopo | Requisitos | Critério de saída | Esforço (dev·sprint) |
|---|---|---|---|---|---|---|---|
| **C1A — Fundação técnica** | 1–3 | 11/01 – 19/02 | Todos | Repositório, Docker Compose, settings, CI (ruff, mypy, pytest, import-linter, dicionário), IaC dos ambientes dev/staging, `core` (BaseModel, outbox/inbox, Celery), django-tenants, auditoria append-only, logging, MkDocs, shell Next.js + BFF + design system base | RNF de segurança, observabilidade e desenvolvimento | **Teste de isolamento entre tenants e teste de concorrência via PgBouncer verdes (portão R-A03)** | 18 |
| **C1B — Plataforma, identidade e acesso** | 4–6 | 22/02 – 02/04 | Todos | Onboarding de tenant (comando e API), planos/módulos, faturas manuais, login JWT, MFA TOTP, recuperação, vínculos multi-tenant, RBAC + ABAC, perfis padrão, acesso de suporte, consulta de auditoria | RF-PLT-001..005, 007, 008, 010; RF-IAM-001..010; RF-AUD-001..005 | Tenant criado por API; login com MFA; matriz de permissões testada | 18 |
| **C1C — Núcleo e cadastros** | 7–9 | 05/04 – 14/05 | Todos | `institution` (unidades, períodos, calendário, parâmetros), `people` (aluno, responsável, professor, funcionário, saúde, necessidades especiais, vínculos), `documents`, consulta de CEP | RF-NUC-001..007; RF-CAD-001..011, 013, 015, 016 | Cadastro completo com dados sensíveis criptografados e leitura auditada | 18 |
| **C2 — Currículo e turmas** | 10–11 | 17/05 – 11/06 | A | Programa, matriz, níveis, componentes, turmas, turma-disciplina (`Section`), atribuição docente, salas | Base de RF-ACA e RF-MAT (ADR-0014) | Turmas 2028 do piloto modeladas em staging; validação de R-A09 com casos reais | 6 |
| **C3 — Comunicação básica e Importação** | 10–11 | 17/05 – 11/06 | B | E-mail (SES) e push (PWA), templates; **shell PWA do portal** (login, seletor de aluno e instituição, comunicados); importação CSV/Excel com staging e relatório de rejeições; **spike de assinatura eletrônica (ADR-0018)** | RF-COM-001..003; RF-POR-001, 004; RF-IMP-001..004 | Importação de cadastros do piloto em dry run nº 1 | 6 |
| **C4 — Matrícula** | 12–14 | 14/06 – 23/07 | B | Pré-matrícula, matrícula, rematrícula (API e regras de bloqueio RN-MAT-003), vagas, documentos exigidos, contrato com `SignatureProvider`, movimentações. Bolsas/descontos (RF-MAT-011) e spike do gateway (ADR-0017) passaram para o C6 em 2026-12-24 | RF-MAT-004..007, 009, 010 (parcial), 011, 012 | Rematrícula ponta a ponta em staging com contrato assinado no sandbox | 9 |
| **C5 — Acadêmico básico** | 12–16 | 14/06 – 20/08 | A | Diário de classe, frequência, sistema de avaliação, lançamento de notas, fechamento de etapa, resultado final, boletim, histórico escolar | RF-ACA-001..010 (E), 018 | Ano letivo simulado completo com regras parametrizadas (AV-02) | 15 |
| **C6 — Financeiro essencial** | 15–18 | 26/07 – 17/09 | B | Planos de pagamento, geração de parcelas a partir de `EnrollmentConfirmed`, cobrança boleto/PIX via `PaymentGateway`, webhook idempotente, baixa manual, descontos, encargos (AV-08), inadimplência básica | RF-FIN-001..006, 008, 014 | Ciclo emissão → pagamento → baixa por webhook no sandbox; reconciliação de 100% em teste | 12 |
| **C7 — LGPD e relatórios** | 17–18 | 23/08 – 17/09 | A | `privacy` (solicitações do titular, consentimentos, exportação, anonimização), relatórios operacionais. Dividido em C7.1 (LGPD) e C7.2 (relatórios) em 2026-12-26 | RF-CAD (LGPD), RF-POR-011, RF-BI-002 (R1) | Solicitação de acesso do titular atendida ponta a ponta | 6 |
| **C8 — Portal** | 19–21 | 20/09 – 29/10 | B (19), A (19–21) | Squad B: telas de rematrícula online com assinatura do contrato e financeiro (2ª via, PIX copia e cola, histórico), sobre o shell entregue em C3; boletim, frequência e comunicados pela Squad A. Divisão aprovada em 2026-12-26: C8.1 (Meus dados, RF-POR-006) e C8.2 (resumo acadêmico no início e plano de pagamento na rematrícula); financeiro, notas e direitos do titular saíram no C5, C6 e C7 | RF-POR-002, 003, 005, 006, 011 | Responsável acessa financeiro (Onda 1) e acadêmico (Onda 2) | 12 |
| **C9 — Estabilização e go-live** | 20; 22–24 | 04/10 – 10/12 | Todos | Onda 1: pentest externo, teste de carga, migração dry run nº 2, runbooks, go-live. Onda 2: carga acadêmica, treinamento, go-live. Sprint 24 é **contingência**. Divisão proposta em 2026-12-26: C9.1 (desempenho com volume), C9.2 (observabilidade, backup e runbooks), C9.3 (segurança e testes de ponta a ponta, entregue em 2026-12-27, sem o pentest externo) e C9.4 (produção, migração e treinamento) | RNF de desempenho e segurança | Critérios go/no-go da §8 | 24 |
| | | | | | | **Total R1** | **144 dev·sprint** (6 devs × 24 sprints) |

Em C9 estão incluídos os sprints 21 a 24 da Squad B, usados para hypercare da Onda 1 e suporte à rematrícula. Se a contingência não for consumida, começa o backlog da R2 (cartão recorrente e negociação online).

## 6. Cronograma

```mermaid
gantt
    title ALVORVIA — R1 (MVP)
    dateFormat  YYYY-MM-DD
    axisFormat  %b/%y
    section Todos
    C1A Fundação técnica           :c1a, 2027-01-11, 6w
    C1B Plataforma, IAM e acesso   :c1b, after c1a, 6w
    C1C Núcleo e cadastros         :c1c, after c1b, 6w
    section Squad A — Acadêmica
    C2 Currículo e turmas          :c2, after c1c, 4w
    C5 Acadêmico básico            :c5, after c2, 10w
    C7 LGPD e relatórios           :c7, after c5, 4w
    C8 Portal acadêmico            :c8a, after c7, 6w
    Estabilização Onda 2 e contingência :c9a, after c8a, 6w
    section Squad B — Comercial
    C3 Comunicação e Importação    :c3, after c1c, 4w
    C4 Matrícula                   :c4, after c3, 6w
    C6 Financeiro essencial        :c6, after c4, 8w
    C8 Portal financeiro           :c8b, after c6, 2w
    C9 Estabilização Onda 1        :crit, c9b, after c8b, 2w
    Hypercare e rematrícula        :c9h, after c9b, 8w
    section Marcos
    M1 Fundação pronta             :milestone, m1, 2027-02-19, 0d
    M2 Login com MFA em staging    :milestone, m2, 2027-04-02, 0d
    M3 Cadastros (demo ao piloto)  :milestone, m3, 2027-05-14, 0d
    M4 Rematrícula em staging      :milestone, m4, 2027-07-23, 0d
    M5 Go-live Onda 1              :milestone, m5, 2027-10-15, 0d
    M6 Go-live Onda 2              :milestone, m6, 2027-12-10, 0d
```

## 7. Dependências e caminho crítico

```mermaid
flowchart LR
    F[C1A Fundação] --> P[C1B Plataforma/IAM/Acesso]
    P --> N[C1C Núcleo e Cadastros]
    N --> CU[C2 Currículo]
    N --> CI[C3 Comunicação e Importação]
    CU --> M[C4 Matrícula]
    CI --> M
    CU --> A[C5 Acadêmico]
    M --> FI[C6 Financeiro]
    M -. "SectionEnrollment" .-> A
    A --> PR[C7 LGPD e relatórios]
    FI --> PO[C8 Portal]
    A --> PO
    CI --> PO
    PR --> G1((Onda 1))
    PO --> G1
    FI --> G1
    PO --> G2((Onda 2))
    A --> G2

    classDef crit fill:#fde2e2,stroke:#c0392b,stroke-width:2px;
    class F,P,N,CU,M,FI,PO,G1 crit
```

**Caminho crítico até a Onda 1:** C1A → C1B → C1C → C2 → C4 → C6 → C8 (financeiro) → C9, ou seja, **20 sprints sem folga**.

- Toda a contingência (sprint 24) fica depois da Onda 1. Por isso, um atraso nessa cadeia aciona o plano B (§8).
- As principais dependências técnicas são estas:
  - a Matrícula precisa de turmas (`ClassGroup`) e da turma-disciplina (`Section`);
  - o Financeiro gera parcelas a partir do evento `EnrollmentConfirmed`;
  - o Portal consome os selectors de Financeiro e Acadêmico.
- O Acadêmico depende da Matrícula apenas por `SectionEnrollment`. A Squad A trabalha com matrículas de seed até a integração no sprint 15.

## 8. Marcos e critérios de decisão

| Marco | Data | Critério | Decisão se não atingido |
|---|---|---|---|
| M1 Fundação pronta | 2027-02-19 | Testes de isolamento e de concorrência PgBouncer verdes; pipeline CI completo | Acionar o plano B do R-A03 (PgBouncer em modo sessão) antes de seguir |
| M2 Login com MFA | 2027-04-02 | Fluxos IAM e testes de permissão aprovados | **Reestimar o roadmap com a velocidade medida** (revisão obrigatória) |
| M3 Demo de cadastros | 2027-05-14 | Piloto valida cadastros e importação dry run nº 1 | Ajustar o backlog de C2 a C4 |
| M4 Rematrícula em staging | 2027-07-23 | Rematrícula com contrato assinado no sandbox | Se houver mais de 1 sprint de atraso, **plano B**: rematrícula 2028 no legado e importação de contratos/saldos na Onda 2 |
| M5 Go-live Onda 1 | 2027-10-15 | Go/no-go abaixo | Adiar para o plano B |
| M6 Go-live Onda 2 | 2027-12-10 | Go/no-go abaixo | Até 2028-01-21 ainda permite treinar os professores antes das aulas |

**Go/no-go de cada onda:**

1. Pentest sem achados críticos ou altos em aberto. O [teste interno](seguranca/pentest-interno.md) foi feito em 2026-12-27; falta o independente.
2. Teste de carga dentro das metas de RNF-DES-01 no perfil do piloto multiplicado por 3. A medição por endpoint saiu na C9.1 ([desempenho.md](arquitetura/desempenho.md)); a carga simultânea foi ensaiada só localmente ([teste-de-carga.md](arquitetura/teste-de-carga.md)) e precisa do ambiente de staging.
3. Migração dry run com 0 rejeição não explicada. O roteiro e o comando de conferência saíram na C9.4 ([migração](operacao/migracao-do-legado.md)); os ensaios dependem do piloto.
4. Backup e restauração testados (RPO/RTO dos RNF). A restauração lógica foi testada na C9.2 ([resultados](operacao/backup-e-restauracao.md#resultados)); a recuperação pontual foi ensaiada fora da AWS. RPO e RTO precisam do RDS em staging.
5. Runbooks de incidente publicados. Prontos desde a C9.2 ([operação](operacao/README.md)); faltam contatos, escala de plantão e prazos legais (**A VALIDAR**).
6. Aceite formal do piloto ([roteiro e termo](operacao/aceite-do-piloto.md)).
7. AV-01 (papéis LGPD) respondido e contrato de tratamento de dados assinado ([minuta](seguranca/contrato-de-tratamento-de-dados.md)).

Lista completa, com a situação de cada item: [virada §1](operacao/virada-e-acompanhamento.md#1-gono-go).

**Critérios de sucesso do piloto (avaliados em 2028-03-31):**

- 100% das matrículas 2028 registradas no sistema.
- Pelo menos 95% das cobranças baixadas automaticamente por webhook.
- 100% dos diários do 1º bimestre lançados no sistema.
- Zero incidentes de vazamento entre tenants.
- Responsáveis ativos no portal: pelo menos 60% (meta **A CONFIRMAR** com o PO).

## 9. Validações (A VALIDAR) e datas-limite

| Item | Assunto | Bloqueia | Data-limite | Responsável |
|---|---|---|---|---|
| AV-01 | Papéis LGPD (controlador/operador) | Contrato com o piloto; go-live | 2027-05-14 (M3) | Jurídico/DPO |
| AV-02 | Frequência mínima, carga horária e regras de avaliação do sistema de ensino do piloto | C5 Acadêmico | 2027-06-11 | Especialista pedagógico |
| AV-03 | Split/intermediação de pagamentos | Não bloqueia a R1 (Q-07 evita intermediação) | R2 | Jurídico |
| AV-04 | Cronograma da NFS-e nacional | R2 (Financeiro completo) | 2027-12-10 | Contábil/Fiscal |
| AV-05 | Nível de assinatura de contratos; diploma digital | C4 Matrícula (contratos) | 2027-06-11 | Jurídico/Regulatório |
| AV-06 | Biometria de menores | R3 | 2028-06 | Jurídico/DPO |
| AV-07 | Censos e categorias de necessidades especiais | C1C (categorias); R3 (leiautes) | 2027-04-02 (categorias) | Regulatório |
| AV-08 | Lei 9.870/1999 e encargos de atraso | C6 Financeiro | 2027-07-23 | Jurídico |
| AV-09 | Prazos de guarda de documentos | C7 LGPD (anonimização) | 2027-08-20 | Jurídico/Regulatório |
| Etapa 4 | Base legal de cor/raça; formato do CNPJ alfanumérico | C1C Cadastros | 2027-04-02 | Jurídico; equipe técnica |

Enquanto a validação não chega, a regra fica **parametrizada** com um valor padrão conservador e um aviso na tela de configuração. Assim, o desenvolvimento não para, mas a regra não entra em produção sem a validação.

## 10. Portões de qualidade (todo ciclo)

| Portão | Ferramenta / evidência |
|---|---|
| Fronteiras de módulo | import-linter sem violações |
| Isolamento entre tenants | Suíte de isolamento por módulo (obrigatória na Parte F) |
| Cobertura | ≥ 85% em `services/` e `selectors/` e ≥ 70% no total (meta revisável na Etapa 8) |
| Dados pessoais | System check `core.E001` sem pendências; dicionário de dados atualizado (ADR-0016) |
| Segurança | Varredura de dependências e SAST no CI; revisão de segurança por ciclo |
| API | OpenAPI gerado e sem quebra de contrato não versionada |
| Acessibilidade | Verificações automáticas WCAG 2.1 AA nas telas novas |
| Documentação | `docs/modulos/<modulo>.md`, CHANGELOG, CONTEXTO.md e rastreabilidade atualizados (Parte G/I) |

## 11. Estimativas e sensibilidade

- **Método:** estimativa por analogia, em dev·sprint por ciclo, a partir do número de entidades (Etapa 4), de RFs/RNs e de integrações.
- **Incerteza:** ±25% (estágio inicial do cone de incerteza). A estimativa será recalibrada no marco M2 com a velocidade real.

| Cenário de equipe | Duração da R1 | Onda 1 cabe na rematrícula 2027? |
|---|---|---|
| 4 devs (uma squad, sem paralelismo) | ≈ 36 sprints, go-live em mai/2028 | Não. O piloto passa a ser o ano letivo 2029, ou entra no meio do ano de 2028 |
| **6 devs (premissa PR-01)** | **24 sprints, go-live em dez/2027** | **Sim, sem folga** |
| 8 devs (terceira squad em Importação/LGPD/Portal) | ≈ 21 sprints | Sim, com cerca de 2 sprints de folga. O caminho crítico (Matrícula → Financeiro) limita o ganho |

**Recomendação:** confirmar a equipe de 6 devs (PR-01). Se o orçamento permitir, reforçar a Squad B com mais 1 dev backend a partir do sprint 10. Isso cria folga no caminho crítico com menos custo de coordenação do que uma terceira squad.

## 12. Contratações e itens de infraestrutura

| Item | Quando | Responsável | Referência |
|---|---|---|---|
| Conta AWS com organização, contas por ambiente e orçamento com alarme | Antes do sprint 1 | DevOps/PO | ADR-0008; R-A12 |
| Valor do orçamento mensal de infraestrutura (staging + produção do piloto) | Antes do sprint 1 | PO (estimativa feita pelo DevOps na calculadora da AWS) | **Pendente**: gatilho do R-A12 |
| Domínio `alvorvia.com.br` e certificados | Sprint 1 | DevOps | Q-15 |
| Spike e proposta comercial de assinatura eletrônica | Sprints 10–11 | Tech lead/PO | ADR-0018 |
| Spike e proposta comercial do gateway; abertura de conta do piloto | Sprints 12–14 | Tech lead/PO; piloto | ADR-0017 |
| Pentest externo | Sprint 20 (contratar até o sprint 16) | PO | Go/no-go |
| Contrato de tratamento de dados com o piloto | Até M3 | Jurídico | AV-01 |

## 13. Riscos do roadmap

| ID | Risco | Prob. | Impacto | Mitigação |
|---|---|---|---|---|
| R-RM01 | Equipe menor que a premissa ou contratação atrasada | Média | Alta | Cenários da §11; plano B das duas ondas |
| R-RM02 | Piloto não identificado até M3 | Média | Alta | Validar com 2 ou 3 escolas parceiras; dados sintéticos realistas no staging |
| R-RM03 | Validações (§9) chegam depois das datas-limite | Alta | Média | Regras parametrizadas com padrão conservador; bloqueio só no go-live |
| R-RM04 | Atraso no onboarding do gateway pela instituição (KYC) | Média | Média | Abrir a conta do piloto no sprint 14, junto com o spike |
| R-RM05 | Caminho crítico sem folga para a Onda 1 | Alta | Média | Reestimativa em M2; reforço da Squad B; plano B em M4 |
| R-RM06 | Mudança de escopo durante o MVP | Média | Alta | Novos pedidos vão para R2 por padrão; mudança na R1 exige troca de escopo equivalente |

## 14. Histórico de versões

| Versão | Data | Alteração |
|---|---|---|
| 1.0.0 | 2026-12-18 | Aprovação do roadmap |
| 1.0.1 | 2026-12-18 | Correção: a rematrícula **online** (RF-MAT-007, RF-POR-005) é R1 e entra na Onda 1, como já constava nos requisitos. O texto da v1.0.0 a tratava como R2 por engano. Para caber sem mudar datas, o shell PWA do portal foi antecipado para C3 (frontend da Squad B), e o sprint 19 da Squad B fica com as telas de rematrícula e financeiro. Datas, esforço e caminho crítico não mudam |

## Documentação relacionada

- [Requisitos funcionais](requisitos/requisitos-funcionais.md) e [rastreabilidade](requisitos/rastreabilidade.md)
- [Riscos arquiteturais](arquitetura/riscos.md)
- [Integrações](arquitetura/integracoes.md)
