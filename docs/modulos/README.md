# Módulos implementados

Documentação técnica dos módulos entregues na Etapa 7 (Parte G de cada ciclo).

| Módulo | Ciclo | Situação | Documento |
|---|---|---|---|
| Fundação (`core`, `platform`*, `identity`*, `audit`) | C1A.1 | Aprovado | [fundacao.md](fundacao.md) |
| Shell do frontend, BFF e design system base | C1A.2 | Aprovado | [frontend-shell.md](frontend-shell.md) |
| Identidade e acesso (`identity`, `access`, auditoria via API) | C1B.1 | Aprovado | [identidade-e-acesso.md](identidade-e-acesso.md) |
| Plataforma (`platform`: resolução de tenant, provisionamento, módulos, Console) | C1B.1 | Aprovado | [plataforma.md](plataforma.md) |
| Frontend de autenticação, acesso, auditoria e Console (BFF de sessão, navegação por permissão) | C1B.2 | Aprovado | [frontend-acesso.md](frontend-acesso.md) |
| Núcleo da instituição (`institution`: unidades, períodos, calendário, parâmetros, RA) e telas | C1C.1 | Aprovado | [nucleo.md](nucleo.md) |
| Cadastro de pessoas (`people`: pessoa única, aluno com RA, responsáveis, saúde cifrada, professor, funcionário, anonimização) — backend | C1C.2 | Aprovado | [pessoas.md](pessoas.md) |
| Documentos (`documents`: versões, validade, foto, antimalware) e telas de pessoas | C1C.3 | Aprovado | [documentos.md](documentos.md) |
| Estrutura acadêmica (`curriculum`: cursos, matrizes versionadas, disciplinas, requisitos, salas) e telas | C2.1 | Aprovado | [estrutura-academica.md](estrutura-academica.md) |
| Turmas (`ClassGroup`), turma-disciplina (`Section`), ofertas do superior, alocação docente e escopo do professor; telas | C2.2 | Aprovado | [estrutura-academica.md](estrutura-academica.md#6-turmas-e-alocacao-docente-c22) |
| Comunicação (`communication`: comunicados segmentados, confirmação de leitura, e-mail, modelos, preferências) e telas | C3.1 | Aprovado | [comunicacao.md](comunicacao.md) |
| Portal PWA (`portal`: contexto, seletor de aluno e de instituição; manifest, service worker, offline) e Web Push | C3.2 | Aprovado | [portal.md](portal.md) |
| Importação de cadastros legados (`imports`: staging, validação, relatório de rejeições, confirmação, origem rastreada) | C3.3 | Aprovado | [importacao.md](importacao.md) |
| Assinatura eletrônica: porta `SignatureProvider` e adaptador falso (spike); painel de início | C3.4 | Aprovado | [ADR-0018](../adr/0018-provedor-assinatura-eletronica.md) |
| Matrícula (`enrollment`: vagas, responsável financeiro, efetivação com turmas-disciplina e evento) e telas | C4.1 | Aprovado | [matricula.md](matricula.md) |
| Documentos exigidos, contrato por modelo e assinatura (adaptador falso e papel); bloqueio da efetivação | C4.2 | Aprovado | [matricula.md](matricula.md) |
| Pré-matrícula online (página pública e fila da Secretaria) e rematrícula por campanha no portal | C4.3 | Aprovado | [matricula.md](matricula.md#8-pre-matricula-online-c43) |
| Movimentações da matrícula (transferência, trancamento, reingresso, cancelamento) e declaração de transferência | C4.4 | Aprovado | [matricula.md](matricula.md#11-movimentacoes-c44) |
| Diário de classe (`academic`: aulas, chamada, frequência, alertas de faltas) e telas do professor, da Coordenação e do portal | C5.1 | Aprovado | [academico.md](academico.md) |
| Sistemas de avaliação, notas, recuperação e fechamento de etapa; telas do professor e da Direção | C5.2 | Aprovado | [academico.md](academico.md#5-avaliacao-e-fechamento-c52) |
| Recuperação final, resultado final, conselho de classe, boletim e histórico escolar | C5.3 | Aprovado | [academico.md](academico.md#6-resultado-conselho-e-documentos-c53) |
| Planos de pagamento, parcelas e ajuste nas movimentações (`finance`) e telas | C6.1 | Aprovado | [financeiro.md](financeiro.md) |
| Descontos com alçada, encargos, baixa manual e estorno (`finance`) e telas | C6.2 | Aprovado | [financeiro.md](financeiro.md) |
| Boleto e PIX pelo gateway, baixa automática e Financeiro no portal (`finance`) | C6.3 | Aprovado | [financeiro.md](financeiro.md#cobranca-no-gateway-c63) |
| Régua de cobrança, inadimplência e saldos importados (`finance`, `imports`) e telas | C6.4 | Aprovado | [financeiro.md](financeiro.md#regua-de-cobranca-c64) |
| Pedidos dos titulares, consentimentos, relatório e eliminação de dados (`privacy`) e telas | C7.1 | Aprovado | [privacidade.md](privacidade.md) |
| Relatórios em Excel e PDF: lista de alunos, frequência, atas de notas, inadimplência e parcelas | C7.2 | Aprovado | [relatorios.md](relatorios.md) |
| Meus dados no portal e aprovação dos campos críticos pela Secretaria (`people`) | C8.1 | Aprovado | [portal.md](portal.md#7-meus-dados-c81) |
| Plano de pagamento na rematrícula (`finance`, `enrollment`) e resumo acadêmico no Início do portal (`academic`) | C8.2 | Aprovado | [matricula.md](matricula.md#9-rematricula-c43), [portal.md](portal.md#8-resumo-academico-no-inicio-c82) |
| Desempenho com volume: listas paginadas, resumos do painel e medição da API (todos os módulos) | C9.1 | Aguardando aprovação | [desempenho.md](../arquitetura/desempenho.md) |
| Contas a pagar, fornecedores e fluxo de caixa (`finance`) e telas | C10.1 | Aprovado | [financeiro.md](financeiro.md#contas-a-pagar-e-fluxo-de-caixa-c101) |
| Ocorrências com análise, comunicação e ciência da família (`pedagogical`) e telas | C10.2 | Aprovado | [pedagogico.md](pedagogico.md) |
| Documentos pendentes de todas as matrículas (`enrollment`) e tela | C10.3 | Aprovado | [matricula.md](matricula.md#12-documentos-pendentes-c103) |
| Quadro de horários por turma, professor e sala (`scheduling`) e telas | C10.4 | Aprovado | [horarios.md](horarios.md) |
| Almoxarifado: itens, saldo por local, movimentos e requisições (`supplies`) e telas | C10.5 | Aguardando aprovação | [almoxarifado.md](almoxarifado.md) |

\* No C1A.1, somente os models necessários à fundação; o restante entrou no C1B.1.

Infraestrutura dos ambientes dev e staging (C1A.2): [infraestrutura/terraform.md](../infraestrutura/terraform.md).

Matriz de permissões por perfil: [seguranca/matriz-permissoes.md](../seguranca/matriz-permissoes.md).
