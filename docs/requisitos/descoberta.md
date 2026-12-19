# Etapa 1 — Descoberta

| Campo | Valor |
|---|---|
| Projeto | ALVORVIA Gestão Educacional |
| Etapa | 1 — Descoberta |
| Versão do documento | 1.0.0 |
| Data | 2026-12-18 |
| Status | **Aprovado** — todas as recomendações aceitas pelo Product Owner em 2026-12-18 |

## 1. Objetivo deste documento

Registrar as perguntas de descoberta que impactam diretamente arquitetura, modelo de dados, escopo do MVP e conformidade legal do ALVORVIA, junto com a recomendação técnica do time para cada uma. As respostas aprovadas serão consolidadas na seção 4 e passarão a orientar as Etapas 2 (Requisitos) e 3 (Arquitetura).

## 2. Entendimento consolidado

O ALVORVIA é um ERP educacional SaaS multi-instituição, com isolamento por schema PostgreSQL (django-tenants), voltado simultaneamente à educação básica (Infantil, Fundamental, Médio) e superior (Graduação, Pós, Extensão, EAD). O modelo acadêmico é configurável por tipo de instituição (série/turma/bimestre × curso/matriz/semestre/créditos). A arquitetura é um monólito modular em Django 5/DRF, com Clean Architecture/DDD, regras de negócio exclusivamente em `services/`, comunicação entre módulos por eventos de domínio ou serviços públicos, auditoria de ações sensíveis e conformidade com LGPD (com atenção especial a dados de menores). A documentação é entregável obrigatório (Docs as Code, MkDocs Material, ADRs, OpenAPI validada no CI). O trabalho segue em oito etapas com aprovação explícita ao fim de cada uma; a implementação (Etapa 7) segue o ciclo de Partes A a I por módulo.

### 2.1 Premissas assumidas até resposta em contrário

| ID | Premissa |
|---|---|
| P-01 | Idioma padrão pt-BR, fuso `America/Sao_Paulo`, moeda BRL; i18n preparado, mas sem outros idiomas no MVP. |
| P-02 | Um mesmo usuário pode ter vínculo com mais de um tenant, com identidade única (confirmado em Q-04). |
| P-03 | O fornecedor (ALVORVIA) é operador de dados; a instituição cliente é controladora (LGPD art. 5º, VI e VII). **A VALIDAR com jurídico.** |
| P-04 | Hospedagem em nuvem pública com região no Brasil. Ver Q-10. |
| P-05 | A meta de 5.000 usuários simultâneos citada no prompt é um exemplo e precisa ser confirmada. Ver Q-02. |

## 3. Perguntas de descoberta

Legenda de impacto: **ARQ** arquitetura · **DAD** modelo de dados · **ESC** escopo/MVP · **LEG** legal/regulatório · **INF** infraestrutura/custo.

### Q-01 — Segmento do MVP e cliente piloto
**Pergunta:** Qual segmento entra primeiro em produção (escola, universidade ou ambos)? Existe uma instituição piloto definida? Qual seu porte e quais módulos ela exige no primeiro release?
**Impacto:** ESC, DAD. Define qual variante do módulo Acadêmico (básico ou superior) é construída primeiro (item 9.5, passo 4) e quais regras são priorizadas.
**Recomendação:** Iniciar pela **educação básica** com um piloto real (maior volume de mercado, regras de aprovação mais simples, portal de responsáveis com alto valor percebido), mantendo o modelo de dados já parametrizável para o superior desde a Etapa 4.

### Q-02 — Escala e volumetria
**Pergunta:** Quantas instituições se espera em 12 e 36 meses? Qual o porte típico e o máximo (alunos por tenant)? A meta de usuários simultâneos é por tenant ou da plataforma inteira? Há picos conhecidos (rematrícula, divulgação de notas, vencimento de boletos)?
**Impacto:** ARQ, INF. O modelo schema-por-tenant funciona bem até algumas centenas/poucos milhares de schemas; acima disso, migrações e conexões exigem estratégia específica (sharding por cluster de banco, PgBouncer em modo transação).
**Recomendação:** Projetar para até ~1.000 tenants por cluster PostgreSQL, com possibilidade de múltiplos clusters roteados pelo registro de tenant no schema público.

### Q-03 — Hierarquia institucional e mantenedoras
**Pergunta:** O tenant representa a **mantenedora** (grupo educacional com várias escolas/campi) ou cada **unidade**? Grupos precisam de visão consolidada (financeiro e BI) entre unidades? Uma mesma mantenedora pode ter escola **e** faculdade?
**Impacto:** ARQ, DAD. Decide se “unidade/campus/polo” vive dentro do schema (recomendado) ou se cada unidade é um tenant separado (consolidação passa a ser cross-schema, mais cara).
**Recomendação:** **Tenant = mantenedora/contratante**; unidades, campi e polos como entidades internas ao schema, com ABAC por unidade. Tipo de instituição definido por unidade, permitindo “ambos”.

### Q-04 — Identidade de usuários entre tenants
**Pergunta:** Um responsável com filhos em instituições clientes diferentes deve ter **um login único** na plataforma (app único ALVORVIA) ou um login por instituição (app/portal com a marca de cada escola)?
**Impacto:** ARQ, LEG. Login único exige tabela de identidade no schema público e vínculo pessoa↔tenant; login por instituição mantém isolamento total e simplifica LGPD.
**Recomendação:** **Identidade (credenciais + MFA) no schema público e perfis/dados pessoais no schema do tenant.** Permite app único com seletor de instituição, sem compartilhar dados pessoais entre tenants. Ver ADR futuro.

### Q-05 — Variações regulatórias e pedagógicas
**Pergunta:** Quais redes/sistemas de ensino devem ser atendidos inicialmente (rede privada apenas? redes públicas municipais/estaduais?) e em quais estados? Há necessidade de suportar ensino técnico/profissionalizante, EJA ou educação bilíngue?
**Impacto:** ESC, LEG, DAD. Regras de frequência mínima, carga horária, documentação escolar e relatórios variam por sistema de ensino e conselho estadual/municipal. Redes públicas introduzem licitação, LGPD do setor público e integração com secretarias.
**Recomendação:** MVP restrito à **rede privada**; regras de frequência, carga horária e documentos parametrizáveis por unidade. Regras específicas de cada conselho de educação ficam **A VALIDAR** com especialista pedagógico/jurídico antes da Etapa 2.

### Q-06 — Sistemas legados e migração
**Pergunta:** De quais sistemas os clientes migrarão (ex.: planilhas, ERPs educacionais de mercado)? Que volume histórico deve ser importado (só alunos ativos ou históricos escolares completos e financeiro de anos anteriores)?
**Impacto:** ESC, DAD. Importação de histórico acadêmico e financeiro impõe campos legados, rastreabilidade de origem e validação pesada.
**Recomendação:** MVP com importação via CSV/Excel de **cadastros e saldo financeiro em aberto**, com camada de staging, validação e relatório de rejeições; histórico acadêmico completo como release posterior.

### Q-07 — Gateways de pagamento e bancos
**Pergunta:** Há gateways/bancos preferenciais ou já contratados (para boleto registrado, PIX com QR dinâmico, cartão recorrente)? A instituição usa sua própria conta (cada tenant com suas credenciais) ou haverá subconta/split via fornecedor?
**Impacto:** ARQ, LEG, ESC. Split de pagamento ou intermediação pelo fornecedor pode ter implicações regulatórias (arranjos de pagamento — **A VALIDAR**). Define a interface de adaptadores de pagamento.
**Recomendação:** **Credenciais por tenant** (a instituição contrata o gateway; o ALVORVIA apenas integra), com padrão Adapter e pelo menos um gateway no MVP. Evita que o fornecedor intermedeie recursos.

### Q-08 — Emissão fiscal (NFS-e)
**Pergunta:** A NFS-e é necessária no MVP? Em quais municípios os clientes iniciais estão? Aceita-se uso de um provedor agregador de NFS-e (API única) em vez de integrar cada prefeitura?
**Impacto:** ESC, INF, LEG. Integração direta município a município é custosa; o padrão nacional de NFS-e está em adoção progressiva e seu cronograma por município é **A VALIDAR**.
**Recomendação:** Integrar via **provedor agregador** com adapter próprio, fora do MVP inicial (release do Financeiro 2).

### Q-09 — Assinatura eletrônica e validade documental
**Pergunta:** Os contratos de matrícula exigem assinatura **simples, avançada ou qualificada (ICP-Brasil)** (Lei 14.063/2020)? Há provedor preferido? O diploma digital do ensino superior está no escopo (exige XML assinado conforme normas do MEC)?
**Impacto:** LEG, ESC, ARQ. Diploma digital tem requisitos técnicos e prazos regulatórios próprios — **A VALIDAR** com a norma vigente do MEC antes de qualquer especificação.
**Recomendação:** Contratos com **assinatura avançada via provedor externo** (adapter); diploma digital como épico separado do segmento superior, após validação regulatória.

### Q-10 — Infraestrutura, nuvem e residência de dados
**Pergunta:** Há provedor de nuvem preferido ou créditos disponíveis (AWS, GCP, Azure, nacional)? É exigido que os dados residam no Brasil? Kubernetes ou ECS? Qual o orçamento mensal aproximado de infraestrutura na fase inicial?
**Impacto:** INF, LEG, ARQ. Define Terraform, serviço gerenciado de PostgreSQL/Redis/S3 e o modelo de deploy.
**Recomendação:** **AWS região sa-east-1, com ECS Fargate** no início (operação mais simples que Kubernetes para time pequeno), RDS PostgreSQL 16 Multi-AZ, ElastiCache Redis e S3 com SSE-KMS. Migração para EKS avaliada quando houver demanda.

### Q-11 — Equipe, prazo e meta do MVP
**Pergunta:** Qual o tamanho e a senioridade do time de desenvolvimento? Existe data-alvo para o MVP/piloto (ex.: início do ano letivo de 2027 ou 2028)? Há time dedicado de frontend/mobile?
**Impacto:** ESC. A ordem de construção da seção 9.5 coloca o Portal (passo 6) após o Financeiro; uma data de rematrícula fixa pode exigir antecipar partes do portal e da matrícula online.
**Recomendação:** Definir o MVP como **Fundação + Núcleo + Cadastros + Matrícula + Acadêmico básico (notas/frequência) + Financeiro essencial (mensalidade, boleto/PIX) + Portal (consulta)**, a ser estimado na Etapa 5.

### Q-12 — AVA/EAD: próprio ou integrado
**Pergunta:** O ambiente virtual de aprendizagem deve ser **construído** ou **integrado** a plataformas existentes (Moodle, Google Classroom, Microsoft Teams/Education, via LTI 1.3)? Há obrigações de EAD (polos, avaliações presenciais) no escopo inicial?
**Impacto:** ESC, ARQ. Construir um AVA completo é um produto à parte, com esforço comparável a vários módulos do ERP.
**Recomendação:** **Integração via LTI 1.3 e APIs** no primeiro momento, com sincronização de turmas, matrículas e notas; AVA próprio reavaliado após tração.

### Q-13 — Canais de comunicação e custos
**Pergunta:** WhatsApp (API oficial do WhatsApp Business), SMS e push são obrigatórios no MVP? Quem arca com o custo por mensagem (fornecedor, embutido no plano, ou repasse à instituição)?
**Impacto:** ESC, INF, modelo de negócio. Impacta limites por plano e bilhetagem.
**Recomendação:** MVP com **e-mail e push (PWA)**; WhatsApp e SMS como módulos adicionais com bilhetagem por consumo repassada ao tenant.

### Q-14 — Controle de acesso físico e biometria
**Pergunta:** Portaria com QR Code e/ou biometria está no escopo próximo? Existe hardware (catracas, leitores) já definido? Biometria facial/digital de menores será coletada?
**Impacto:** LEG, ARQ. Dado biométrico é **dado pessoal sensível** (LGPD art. 5º, II), e de menores exige consentimento específico do responsável (art. 14) — **A VALIDAR** com jurídico. Integração com hardware requer agentes locais (edge).
**Recomendação:** Iniciar com **QR Code dinâmico** no app; biometria apenas via integração com fornecedor de catraca que armazene templates localmente, sem persistir biometria no ALVORVIA.

### Q-15 — Planos, limites e personalização de marca
**Pergunta:** Como os planos são definidos (faixas de alunos, módulos inclusos, preço fixo ou por aluno ativo)? Domínio próprio e app com marca da instituição (white label nas lojas) são requisitos do MVP? Como o fornecedor cobra a assinatura (gateway próprio, faturamento manual inicial)?
**Impacto:** ARQ, ESC. Define o modelo de feature flags por tenant, contagem de alunos ativos para limites e o esforço de white label (certificados TLS por domínio, builds de app por cliente).
**Recomendação:** Planos por **faixa de alunos ativos + módulos habilitáveis**; MVP com subdomínio `instituicao.alvorvia.com.br`, logo e cores; domínio próprio com TLS automático em release seguinte; app white label nas lojas somente na fase React Native. Cobrança da assinatura manual no início (módulo 5.14 completo no passo 11).

## 4. Respostas e decisões

> Respostas registradas em 2026-12-18. Cada resposta que gere decisão arquitetural relevante originará um ADR na Etapa 3.

| ID | Resposta | Decisão | Data | Origem |
|---|---|---|---|---|
| Q-01 | Recomendação aceita | MVP inicia pela educação básica; modelo de dados parametrizável para o superior desde a Etapa 4 | 2026-12-18 | Product Owner |
| Q-02 | Recomendação aceita | Projeto para até ~1.000 tenants por cluster PostgreSQL, roteamento multi-cluster previsto | 2026-12-18 | Product Owner |
| Q-03 | Recomendação aceita | Tenant = mantenedora; unidades/campi/polos internos ao schema; tipo de ensino por unidade | 2026-12-18 | Product Owner |
| Q-04 | Recomendação aceita | Identidade (credenciais + MFA) no schema público; perfis e dados pessoais no schema do tenant | 2026-12-18 | Product Owner |
| Q-05 | Recomendação aceita | MVP restrito à rede privada; regras por sistema de ensino parametrizáveis (AV-02) | 2026-12-18 | Product Owner |
| Q-06 | Recomendação aceita | Importação CSV/Excel de cadastros e saldo financeiro em aberto, com staging e relatório de rejeições | 2026-12-18 | Product Owner |
| Q-07 | Recomendação aceita | Credenciais de gateway por tenant, padrão Adapter, um gateway no MVP; sem intermediação pelo fornecedor | 2026-12-18 | Product Owner |
| Q-08 | Recomendação aceita | NFS-e via provedor agregador, fora do MVP (release Financeiro 2) | 2026-12-18 | Product Owner |
| Q-09 | Recomendação aceita | Contratos com assinatura eletrônica avançada via provedor externo; diploma digital como épico separado (AV-05) | 2026-12-18 | Product Owner |
| Q-10 | Recomendação aceita | AWS sa-east-1, ECS Fargate, RDS PostgreSQL 16 Multi-AZ, ElastiCache Redis, S3 com SSE-KMS | 2026-12-18 | Product Owner |
| Q-11 | Recomendação aceita | MVP = Fundação + Núcleo + Cadastros + Matrícula + Acadêmico básico + Financeiro essencial + Portal (consulta) | 2026-12-18 | Product Owner |
| Q-12 | Recomendação aceita | AVA por integração LTI 1.3/APIs; AVA próprio reavaliado futuramente | 2026-12-18 | Product Owner |
| Q-13 | Recomendação aceita | MVP com e-mail e push (PWA); WhatsApp/SMS como módulos adicionais com bilhetagem por consumo | 2026-12-18 | Product Owner |
| Q-14 | Recomendação aceita | QR Code dinâmico; biometria apenas via fornecedor de catraca com armazenamento local (AV-06) | 2026-12-18 | Product Owner |
| Q-15 | Recomendação aceita | Planos por faixa de alunos ativos + módulos; MVP com subdomínio, logo e cores; cobrança da assinatura manual inicialmente | 2026-12-18 | Product Owner |

## 5. Itens marcados como A VALIDAR

| ID | Item | Responsável sugerido |
|---|---|---|
| AV-01 | Papéis LGPD (controlador/operador) entre instituição e fornecedor | Jurídico/DPO |
| AV-02 | Regras de frequência mínima, carga horária e documentação por sistema de ensino/estado | Especialista pedagógico |
| AV-03 | Implicações regulatórias de split/intermediação de pagamentos | Jurídico |
| AV-04 | Cronograma de adoção da NFS-e padrão nacional nos municípios-alvo | Contábil/Fiscal |
| AV-05 | Requisitos vigentes do diploma digital (MEC) e nível de assinatura exigido para contratos | Jurídico/Regulatório |
| AV-06 | Tratamento de biometria de menores e bases legais aplicáveis | Jurídico/DPO |

## 6. Riscos identificados nesta etapa

| ID | Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|---|
| R-01 | Escopo muito amplo (14 grandes módulos) diluindo o MVP | Alta | Alto | MVP enxuto definido na Etapa 5; feature flags por módulo |
| R-02 | Divergência de regras entre básico e superior gerando modelo de dados rígido | Média | Alto | Modelagem parametrizável por tipo de unidade na Etapa 4 |
| R-03 | Crescimento de schemas degradando migrações e conexões | Média | Médio | Migrações paralelas por tenant, PgBouncer, plano de sharding por cluster |
| R-04 | Requisitos legais interpretados sem validação especializada | Média | Alto | Marcação “A VALIDAR” e revisão jurídica antes da Etapa 2 |
| R-05 | Dependência de integrações externas (pagamentos, NFS-e, assinatura) | Alta | Médio | Padrão Adapter, contratos de interface e filas com retentativa |

## 7. Próximo passo

Etapa concluída. Seguir para a **Etapa 2 — Requisitos** ([índice de requisitos](README.md)).
