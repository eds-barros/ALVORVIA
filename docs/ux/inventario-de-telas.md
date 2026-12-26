# Inventário de telas (R1)

- **Onda:** 1 (comercial, 15/10/2027) ou 2 (acadêmica, 10/12/2027), conforme o [roadmap](../roadmap.md).
- **Prioridade:** M = obrigatória, S = desejável.
- **WF:** link para o wireframe, quando existe. Telas sem wireframe seguem os padrões de lista e detalhe do [backoffice](wireframes/backoffice.md#padrao-lista-e-detalhe).

## Autenticação (T-00x)

| ID | Tela | Perfis | Requisitos | Onda | Prior. | WF |
|---|---|---|---|---|---|---|
| T-001 | Login | Todos | HU-IAM-001 | 1 | M | [✓](wireframes/autenticacao.md#t-001-login) |
| T-002 | Código MFA | Todos com MFA | HU-IAM-002 | 1 | M | [✓](wireframes/autenticacao.md#t-002-codigo-mfa) |
| T-003 | Escolher instituição | Usuários com vários vínculos | HU-IAM-004 | 1 | M | [✓](wireframes/autenticacao.md#t-003-escolher-instituicao) |
| T-004 | Recuperar senha | Todos | HU-IAM-003 | 1 | M | — |
| T-005 | Configurar MFA (QR Code e códigos de recuperação) | Todos | HU-IAM-002 | 1 | M | [✓](wireframes/autenticacao.md#t-005-configurar-mfa) |

## Console da Plataforma (T-05x)

| ID | Tela | Perfis | Requisitos | Onda | Prior. | WF |
|---|---|---|---|---|---|---|
| T-050 | Tenants (lista e situação) | Superadmin | HU-PLT-001 | 1 | M | [✓](wireframes/plataforma.md#t-050-tenants) |
| T-051 | Provisionar instituição | Superadmin | HU-PLT-001, 002, 003 | 1 | M | [✓](wireframes/plataforma.md#t-051-provisionar-instituicao) |
| T-052 | Faturas manuais da assinatura | Financeiro da plataforma | RF-PLT-010 | 1 | M | — |
| T-053 | Acessos de suporte ativos | Suporte | HU-PLT-005 | 1 | M | — |

## Backoffice (T-1xx)

| ID | Tela | Perfis | Requisitos | Onda | Prior. | WF |
|---|---|---|---|---|---|---|
| T-101 | Início (painel por perfil) | Backoffice | — | 1 | M | [✓](wireframes/backoffice.md#t-101-inicio) |
| T-110 | Alunos (lista) | Secretaria, Coordenação | HU-CAD-001 | 1 | M | [✓](wireframes/backoffice.md#t-110-alunos) |
| T-111 | Cadastro de aluno (assistente) | Secretaria | HU-CAD-001..004, 006 | 1 | M | [✓](wireframes/backoffice.md#t-111-cadastro-de-aluno) |
| T-112 | Ficha do aluno (abas) | Conforme a aba | HU-CAD-*, HU-AUD-002 | 1 | M | [✓](wireframes/backoffice.md#t-112-ficha-do-aluno) |
| T-113 | Responsáveis, professores e funcionários | Secretaria | HU-CAD-003, 005 | 1 | M | — |
| T-114 | Alterações pedidas no portal (fila e detalhe) | Secretaria | HU-POR-003 | 1 | S | — |
| T-120 | Matrículas (lista) | Secretaria | HU-MAT-002 | 1 | M | — |
| T-121 | Nova matrícula (assistente) | Secretaria | HU-MAT-002, 006 | 1 | M | [✓](wireframes/backoffice.md#t-121-nova-matricula) |
| T-122 | Pré-matrículas (fila de conferência) | Secretaria | HU-MAT-001 | 1 | M | — |
| T-123 | Campanha de rematrícula (abertura e acompanhamento) | Secretaria, Direção | HU-MAT-004 | 1 | M | [✓](wireframes/backoffice.md#t-123-campanha-de-rematricula) |
| T-124 | Contratos (status de assinatura) | Secretaria | HU-MAT-003 | 1 | M | — |
| T-125 | Movimentações (transferência, trancamento, cancelamento) | Secretaria | HU-MAT-005 | 1 | M | — |
| T-130 | Turmas e turmas-disciplina | Secretaria, Coordenação | HU-CAD-007 | 1 | M | — |
| T-140 | Acompanhamento de diários e fechamento | Coordenação | RF-ACA-002 | 2 | M | [✓](wireframes/backoffice.md#t-140-acompanhamento-de-fechamento) |
| T-141 | Conselho de classe | Coordenação | RF-ACA-008 | 2 | M | — |
| T-142 | Boletins e históricos (emissão em lote) | Secretaria | HU-ACA-005, RF-ACA-010 | 2 | M | — |
| T-150 | Parcelas e cobranças | Financeiro | HU-FIN-002, 003 | 1 | M | [✓](wireframes/financeiro.md#t-150-parcelas) |
| T-151 | Inadimplência | Financeiro, Direção | HU-FIN-005, RF-BI-002 | 1 | M | [✓](wireframes/financeiro.md#t-151-inadimplencia) |
| T-152 | Planos de pagamento | Financeiro | HU-FIN-001 | 1 | M | [✓](wireframes/financeiro.md#t-152-plano-de-pagamento) |
| T-153 | Baixa manual e estorno (janela em T-150 e na matrícula) | Financeiro | HU-FIN-003, HU-FIN-004 | 1 | M | — |
| T-154 | Descontos, bolsas e aprovações por alçada | Financeiro, Direção | HU-FIN-004, HU-MAT-006 | 1 | M | — |
| T-155 | Cobranças a resolver | Financeiro | HU-FIN-003 | 1 | M | — |
| T-156 | Conta do gateway | Administrador | HU-FIN-002 | 1 | M | — |
| T-157 | Régua de cobrança | Financeiro | HU-FIN-005 | 1 | M | — |
| T-158 | Importar saldos | Financeiro | HU-IMP-002 | 1 | M | — |
| T-160 | Comunicados (lista e criação) | Secretaria, Coordenação | HU-COM-001 | 1 | M | — |
| T-161 | Acompanhamento de leitura | Secretaria, Coordenação | HU-COM-001 | 1 | M | — |
| T-170 | Instituição, unidades, períodos e calendário (com provas) | Administrador, Direção, Supervisão (provas), Secretaria | HU-NUC-001..004, HU-ACA-007 | 1 | M | — |
| T-171 | Sistema de avaliação | Administrador, Coordenação | HU-ACA-002 | 2 | M | [✓](wireframes/backoffice.md#t-171-sistema-de-avaliacao) |
| T-172 | Usuários e perfis | Administrador | HU-IAM-005, 006 | 1 | M | — |
| T-173 | Integrações (gateway, assinatura) | Administrador | ADR-0017, ADR-0018 | 1 | M | — |
| T-174 | Marca da instituição | Administrador | HU-PLT-004 | 1 | S | — |
| T-175 | Auditoria (consulta) | Administrador | HU-AUD-001, 002 | 1 | M | — |
| T-176 | Conceder acesso ao suporte | Administrador | HU-PLT-005 | 1 | M | — |
| T-180 | Importação (envio) | Administrador, Secretaria | HU-IMP-001 | 1 | M | — |
| T-181 | Relatório de validação da importação | Administrador, Secretaria | HU-IMP-001 | 1 | M | [✓](wireframes/backoffice.md#t-181-relatorio-de-importacao) |
| T-195 | Relatórios (lista de alunos, frequência, atas, inadimplência e parcelas) | Direção, Supervisão, Secretaria, Financeiro | RF-BI-002 | 1 | M | — |
| T-190 | Privacidade: pedidos dos titulares e termos | Encarregado, Administrador | HU-CAD-008, HU-POR-004 | 1 | M | — |

## Área do Professor (T-3xx)

| ID | Tela | Perfis | Requisitos | Onda | Prior. | WF |
|---|---|---|---|---|---|---|
| T-301 | Hoje (aulas do dia) | Professor | HU-ACA-001 | 2 | M | [✓](wireframes/professor.md#t-301-hoje) |
| T-302 | Aula: conteúdo e chamada | Professor | HU-ACA-001 | 2 | M | [✓](wireframes/professor.md#t-302-aula-chamada) |
| T-303 | Turma-disciplina (visão geral) | Professor | RF-ACA-001 | 2 | M | — |
| T-304 | Grade de notas | Professor | HU-ACA-003 | 2 | M | [✓](wireframes/professor.md#t-304-grade-de-notas) |
| T-305 | Fechar etapa | Professor | RF-ACA-002 | 2 | M | [✓](wireframes/professor.md#t-305-fechar-etapa) |
| T-306 | Alunos da turma e adaptações pedagógicas | Professor | HU-CAD-004 | 2 | M | — |

## Portal (T-4xx)

| ID | Tela | Perfis | Requisitos | Onda | Prior. | WF |
|---|---|---|---|---|---|---|
| T-401 | Início | Aluno, Responsável | HU-POR-001, RF-POR-002 | 1 | M | [✓](wireframes/portal.md#t-401-inicio) |
| T-402 | Seletor de aluno | Responsável | HU-POR-001 | 1 | M | [✓](wireframes/portal.md#t-401-inicio) |
| T-403 | Notas e boletim | Aluno, Responsável | HU-ACA-005, RF-POR-002 | 2 | M | [✓](wireframes/portal.md#t-403-notas-e-boletim) |
| T-404 | Frequência e calendário de provas | Aluno, Responsável | RF-POR-002, HU-ACA-006, HU-ACA-007 | 2 | M | — |
| T-405 | Avisos | Aluno, Responsável | RF-POR-004 | 1 | M | — |
| T-406 | Meus dados | Aluno maior, Responsável | HU-POR-003 | 1 | S | [✓](wireframes/portal.md#t-406-meus-dados) |
| T-407 | Preferências de notificação | Todos | RF-COM-003 | 1 | M | — |
| T-410 | Financeiro (parcelas) | Responsável financeiro | HU-POR-002 | 1 | M | [✓](wireframes/portal.md#t-410-financeiro) |
| T-411 | Parcela: PIX e boleto | Responsável financeiro | HU-POR-002, HU-FIN-002 | 1 | M | [✓](wireframes/portal.md#t-411-parcela) |
| T-420..424 | Rematrícula (verificação, dados, turma/plano, resumo, concluído) | Responsável financeiro | HU-MAT-004, HU-MAT-003, RF-POR-005 | 1 | M | [✓](wireframes/portal.md#t-420-a-t-424-rematricula) |
| T-430 | Privacidade (direitos do titular) | Aluno, Responsável | HU-POR-004 | 1 | M | — |

**Total:** 68 telas (T-420..424 contam como 5), sendo 56 da Onda 1 e 12 da Onda 2. Há wireframe para 33 delas, cobrindo todas as jornadas críticas.
