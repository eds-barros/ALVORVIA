# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); versionamento semântico.

## [Não lançado]

### Adicionado — demonstração e aviso da ZapSign (2026-12-31)

- Comando `fill_demo_tenant`: preenche uma escola vazia com dados fictícios coerentes. Só funciona em homologação ou no computador local.
- `configure_signature` cadastra o aviso na conta da ZapSign e apaga o anterior.
- ADR-0058 aceito.

### Adicionado — publicação no Dokploy (2026-12-30)

- Pilha para o painel Dokploy (`infra/dokploy`): cópia do banco antes de cada migração e todo dia, restauração pelo terminal do painel e caixa de e-mails com senha. ADR-0058.
- Comando `create_demo_tenant`, que cria uma escola fictícia em homologação.
- Workflow `dokploy`, que sobe a pilha atrás de um Traefik e a testa.

### Adicionado — publicação em um único servidor (2026-12-30)

- Arquivos para homologação e demonstração em um VPS com Docker Compose (`infra/hostinger`): HTTPS por escola, cópia diária, restauração e volta de versão. ADR-0058.
- Configuração `homologation`: como a de produção, com arquivos no disco e sem assinatura ou cobrança de verdade.
- Workflow `hostinger`, que sobe a pilha inteira e a testa.

### Corrigido — imagens (2026-12-30)

- O `.dockerignore` deixava o `backend/.env` e os arquivos locais entrarem em uma imagem construída no computador de desenvolvimento.

### Adicionado — assinatura eletrônica com a ZapSign (2026-12-29)

- Adaptador da ZapSign, em homologação no ambiente de testes; produção bloqueada (`SIGNATURE_ALLOW_PRODUCTION`). ADR-0018.
- A matrícula mostra o e-mail que vai receber o contrato eletrônico, com atalho para trocá-lo, antes do envio.
- A data de assinatura do contrato é a informada pelo provedor, e não a da consulta.
- Contrato com prazo vencido é encerrado pelo sistema, também no provedor.
- O aviso do provedor de assinatura passa a responder HTTP 200, em vez de 202.

### Adicionado — ciclo C10.5 (2026-12-29)

- Almoxarifado (`/app/almoxarifado`): itens, locais por unidade, saldo, estoque mínimo, entradas, saídas, transferências e contagens. ADR-0057.
- Requisições: a equipe pede material (`/app/almoxarifado/pedidos` e `/app/professor/material`); a Secretaria entrega, no todo ou em parte, ou recusa com motivo.
- App `supplies`, três permissões e módulo contratável "Almoxarifado", desligado por padrão.
- Proposta de regras para vendas, sem implementação.

### Adicionado — ciclo C10.4 (2026-12-28)

- Quadro de horários (`/app/academico/horarios`): horários de aula por unidade, montagem por turma, vigência, versões e turma dividida. ADR-0056.
- Conflito de professor e de sala mostrado na montagem; a publicação é bloqueada até resolver.
- Consulta da semana por professor ou sala; horário de hoje e da semana para o professor; horário de aulas no portal.
- App `scheduling` e permissões `scheduling.timetable.view` e `scheduling.timetable.manage`.

### Adicionado — ciclo C10.3 (2026-12-28)

- Documentos pendentes (`/app/matriculas/documentos`): o que falta entregar, conferir, reenviar ou renovar em todas as matrículas pendentes e ativas, com totais e filtros. ADR-0055.
- Início: documentos entregues à espera de conferência.
- O link da lista abre a pessoa direto na aba Documentos.

### Alterado — painéis de números (2026-12-28)

- Os números dos painéis contam do zero até o valor quando aparecem: Início e gráficos, Financeiro, Contas a pagar, Inadimplência, Rematrícula, Período letivo e, no portal, frequência e última nota. Quem usa "reduzir movimento" no aparelho vê o valor direto.

### Adicionado — ciclo C10.2 (2026-12-27)

- Ocorrências (`/app/ocorrencias` e `/app/professor/ocorrencias`): registro pelo professor, análise pela Direção ou Orientação, medida, comunicação à família, arquivamento e cancelamento. ADR-0054.
- Portal (`/portal/ocorrencias`): o responsável legal lê e dá ciência; a chamada aparece no Início.
- Ciência presencial, prazo de ciência (`pedagogical.acknowledgement_days`) e pendências no Início da Direção.
- Tipos de ocorrência definidos pela escola, categoria de aviso `occurrences` e duas permissões novas.
- Ambiente dos testes de ponta a ponta sem conexões persistentes com o banco: o servidor de teste esgotava o limite.

### Alterado — Material Design 3 (2026-12-27)

- Visual de toda a aplicação no Material Design 3, nos temas claro e escuro: moldura, menu, botões, campos, tabelas, cartões, diálogos e barra inferior. ADR-0053.
- A cor da escola gera a paleta inteira, pela biblioteca oficial do Google. Estados e gráficos seguem com cores fixas.
- Login, recuperação de senha, nova senha e convite com painel na cor da escola, no lugar dos azulejos.
- Menu lateral escuro nos dois temas, do topo ao fim da tela e com rolagem própria. O logotipo da escola saiu do cabeçalho e fica fixo no topo do menu, também na gaveta do celular; sem logotipo, aparece o nome.
- Diálogos longos, como "Novo comunicado", rolam por dentro em vez de passar da altura da tela.
- Campos de texto, datas e seletores totalmente arredondados; campos de texto longo com cantos de 16 px. O seletor tem seta própria.
- O sino do cabeçalho abre um painel de notificações, em vez de ir direto a Meus comunicados. Por ora, mostra os comunicados não lidos; os avisos do sistema são tarefa futura (DT-21).
- Fonte Roboto no lugar de Besley e Atkinson Hyperlegible Next.
- No celular, o menu da conta vira um ícone e sobra espaço para o nome da escola.

### Adicionado — ciclo C10.1 (2026-12-27)

- Contas a pagar (`/app/financeiro/contas-a-pagar`): lançamento único, mensal ou parcelado, aprovação da Direção acima do limite, pagamento, estorno e exportação. ADR-0052.
- Cadastros de fornecedores e de categorias de despesa.
- Fluxo de caixa (`/app/financeiro/fluxo-de-caixa`): entradas, saídas e saldo previsto de seis meses.
- Início: contas aguardando aprovação e contas vencidas.
- Parâmetro `finance.payable_approval_limit` e quatro permissões novas.

### Alterado — telas de acesso (2026-12-27)

- Envio do logotipo da escola, no menu "Cor e logotipo" (HU-PLT-004). Aparece nas telas de acesso e no cabeçalho.
- Login, recuperação de senha, nova senha e convite com novo visual: cartão com o logotipo sobre azulejos na cor da escola, nos temas claro e escuro.
- As telas de acesso mostram o nome da escola, e não mais o código do endereço. `GET /institution/branding/` passa a trazer `display_name` e `logo_version`.

### Adicionado — preparo do go/no-go (2026-12-27)

- Teste de intrusão interno (`perf/intrusion.py`), carga simultânea (`perf/load.py`) e ensaio de recuperação pontual (`ops/pitr_drill.py`), com os resultados locais.
- Minuta do contrato de tratamento de dados e roteiro com termo de aceite do piloto, ambos para revisão e assinatura.

### Corrigido — preparo do go/no-go

- Erro 500 com caractere nulo no endereço, com filtro inválido na auditoria, com corpo inválido na prévia de comunicado e com cliques simultâneos na régua sugerida.
- **Segurança:** a API passa a enviar `Cache-Control: no-store` por padrão.

### Adicionado — ciclo C9.4 (2026-12-27)

- Importação das matrículas em vigor (`/app/importacao/matriculas`): o aluno migrado entra na turma, ativo, sem contrato nem parcelas. ADR-0050 proposto.
- Comando `migration_report`: confere os totais do sistema anterior e cada linha rejeitada.
- Terraform de produção (`envs/prod`), conta da segunda cópia (`backup-account`) e módulo `email` (Amazon SES).
- Envio de e-mail pela API do SES, sem senha guardada.
- Deploy: `backend/ops/deploy.py` e workflow manual `deploy`, com migração antes e volta por versão. ADR-0051 proposto.
- Guias de implantação, migração e virada; plano de treinamento com exercícios e planilhas.

### Corrigido — ciclo C9.4

- Terraform: PgBouncer declarado como HTTP no Service Connect; permissão de deploy que a AWS recusaria; dois agendadores ativos durante o deploy; e-mails de alarme só preenchíveis em arquivo versionado.

### Adicionado — ciclo C9.3 (2026-12-27)

- Varredura de acesso em todas as rotas da API: sem login, com sessão de outra escola e com cada perfil padrão.
- Testes de ponta a ponta com Playwright (`frontend/e2e`) e workflow `e2e` no CI. ADR-0049 proposto.
- Documentos de segurança: verificação ASVS, modelo de ameaças e escopo do pentest.

### Corrigido — ciclo C9.3

- **Segurança:** o professor via as adaptações pedagógicas de qualquer aluno da unidade. Agora, só dos alunos das suas turmas.
- **Segurança:** depois de "Sair", um token copiado valia por até 15 minutos. A saída agora encerra a sessão inteira.
- **Segurança:** o site passa a enviar `Strict-Transport-Security`.
- Chamadas da tela com filtro passavam por um redirecionamento a mais.
- Acessibilidade: nome dos botões de busca e de exportação, tabelas largas alcançáveis pelo teclado, tamanho dos eventos no calendário. Ícone do site na aba do navegador.
- Teste de restauração: funciona com cliente do PostgreSQL mais novo que o servidor.

### Adicionado — ciclo C9.2 (2026-12-27)

- Relatório de saúde a cada cinco minutos e comando `health_report`: eventos, e-mails, auditoria e filas parados em qualquer escola.
- OpenTelemetry no backend (ADR-0026), ligado por `OTEL_EXPORTER_OTLP_ENDPOINT`; `trace_id` nos logs.
- Teste de restauração do backup em `backend/ops`, com comparação do conteúdo de todas as tabelas.
- Comando `rotate_field_keys` para trocar a chave dos campos cifrados.
- Terraform: módulos `monitoring` (alarmes) e `backup` (cópia diária, 35 dias, cofre com trava).
- Guias de operação: monitoramento, incidentes, backup e rotação de chaves. ADR-0048 proposto.

### Corrigido — ciclo C9.2

- **Segurança:** em respostas de erro, o log guardava a URL com a busca digitada, que pode ter o nome do aluno. O log de acesso do gunicorn fazia o mesmo e foi desligado.
- **Segurança:** o Celery trocava o formato dos logs dos workers e tirava a máscara de dados pessoais.

### Adicionado — gráficos do Início e busca geral (2026-12-26)

- Início: gráficos de desempenho acadêmico (quatro faixas), previsto e recebido em seis meses, frequência média e últimas matrículas. Cada um aparece só para quem tem a permissão da tela correspondente.
- Início: indicadores de alunos matriculados, turmas com alunos e professores.
- Busca geral no cabeçalho, também por `Ctrl+K` ou `⌘K`: alunos, responsáveis e equipe, turmas e páginas do menu.
- Sino no cabeçalho com os comunicados que faltam ler.
- API: `GET academic/charts/`, `GET finance/monthly/`, `POST people/search/`; `enrollments/summary/` passa a trazer alunos e turmas ativos.

### Corrigido — Início e busca geral (2026-12-27)

- O cabeçalho mostrava só a lupa. Em telas largas, a busca agora aparece como um campo.
- Os gráficos cresciam junto com a tela. Têm tamanho limitado e, em monitores largos, ficam lado a lado.
- O resumo acadêmico do Início caiu de 549 para 228 ms (p95) com 4.500 alunos.

### Corrigido — Início no celular

- O título da pendência ficava sobre o link da ação. Os indicadores agora ocupam duas colunas.

### Adicionado — ciclo C9.1 (2026-12-26)

- Medição de desempenho em `backend/perf`: base com 4.500 alunos (piloto × 3) e tempo e número de consultas de cada leitura do contrato (RNF-DES-01).
- `GET enrollment/enrollments/summary/` e `GET academic/overview/`: contagens do painel de início feitas no banco.
- Filtro `only_open` e totais da etapa em `GET academic/closings/`.
- Pasta `material-cliente`: apresentação comercial, documentação da aplicação e dez manuais por perfil, com telas de uma escola fictícia.

### Alterado — ciclo C9.1

- **Contrato da API:** usuários, pessoas, alunos, professores, funcionários, matrículas, movimentações, pré-matrículas, diários, alertas de faltas, fechamento, resultados e destinatários de comunicado respondem em páginas (`count`, `next`, `previous`, `results`), com 25 itens por padrão e 100 no máximo (RNF-DES-03). As telas mostram o total e a navegação.
- Os destinatários que ainda não leram o comunicado aparecem primeiro.
- ADR-0047 aceito; C8.2 aprovada pelo Product Owner.

### Corrigido — ciclo C9.1

- As listas paravam em 100 pessoas, 500 alunos, matrículas, diários e alertas, 1.000 usuários ou 5.000 destinatários, sem aviso. O painel de início contava só o que recebia.
- A busca por aluno, em matrículas, e por responsável, no Financeiro, considerava só os 500 primeiros nomes encontrados.

### Adicionado — ciclo C8.2 (2026-12-26)

- Plano de pagamento na rematrícula: a família vê parcelas e vencimentos e escolhe entre o plano principal e as opções da série (RF-POR-005). A escolha trava as condições do plano.
- Uso do plano, no cadastro do Financeiro: principal da série ou opção na rematrícula.
- Campos do plano no modelo de contrato: `plano_nome`, `plano_valor_total`, `plano_parcelas` e `plano_vencimentos`.
- Frequência e última nota no Início do portal (RF-POR-002).
- ADR-0047 (proposto).

### Alterado — ciclo C8.2

- ADR-0046 aceito; C8.1 e divisão do C8 aprovadas pelo Product Owner.
- MFA de Direção e Supervisão mantido opcional, por decisão do Product Owner.
- O Início do portal faz as consultas em paralelo.

### Corrigido — ciclo C8.2

- Nove links do portal, de Comunicados, Turmas e Importações estavam sem a cor de link desde a troca do visual.

### Adicionado — ciclo C8.1 (2026-12-26)

- Meus dados no portal: contatos, endereço e contatos de emergência mudam na hora; nome, nascimento, CPF, RG e filiação viram pedido à Secretaria, com comprovante opcional (RF-POR-006, HU-POR-003).
- Fila "Alterações pedidas" em Pessoas, com aprovação, recusa com motivo e aviso a quem pediu; pendência no painel de início.
- ADR-0046 (proposto).

### Alterado — ciclo C8.1

- ADR-0045 aceito; C7.2 aprovada pelo Product Owner.
- A rematrícula leva a Meus dados e, com parcela em aberto, ao Financeiro.
- O erro em contatos e endereços diz qual item precisa de correção.

### Corrigido — ciclo C8.1

- No celular, o detalhe do curso e os modelos de mensagem passavam da largura da tela.

### Adicionado — ciclo C7.2 (2026-12-26)

- Relatórios em Excel e PDF: lista de alunos, frequência por turma, ata de notas da etapa, ata de resultados finais, inadimplência e parcelas por período (RF-BI-002).
- Tela Relatórios no menu e botões de exportação em Inadimplência, Parcelas e Resultado final.
- Permissões `enrollment.report.export`, `academic.report.export` e `finance.report.export`, exigidas junto com a da consulta; toda exportação fica na auditoria (RN-LGPD-006).
- ADR-0045 (proposto).

### Alterado — ciclo C7.2

- ADR-0044 aceito; C7.1 aprovada pelo Product Owner.
- A neutralização de fórmulas em planilhas passou a ter uma implementação só, em `core.tabular`, usada por importação, auditoria e relatórios.

### Adicionado — ciclo C7.1 (2026-12-26)

- Privacidade: pedidos dos titulares com protocolo e prazo, no portal ou registrados pela escola; relatório em PDF e JSON; resposta, recusa e histórico (RF-POR-011, HU-POR-004).
- Eliminação de dados em todos os módulos, na mesma transação, com a lista do que foi eliminado e mantido (RF-CAD-016, HU-CAD-008).
- Termos de consentimento por finalidade e versão, com autorização e revogação no portal (RN-LGPD-003).
- Perfil padrão Encarregado de dados, com MFA obrigatório; permissões `privacy.request.manage` e `privacy.consent.manage`; parâmetros `privacy.request_days` e `privacy.report_days`; preferência "Privacidade e dados pessoais".
- Pedido em aberto ou fora do prazo no painel de início; ADR-0044 (proposto).

### Alterado — ciclo C7.1

- A anonimização pelo cadastro também é bloqueada por parcela em aberto, matrícula em andamento, pré-matrícula em análise e pedido de titular em andamento. Sem registro a manter, elimina também nome, nascimento, CPF e documentos.
- Documentos eliminados saem também do armazenamento.

### Adicionado — decisões do Product Owner (2026-12-25)

- Aviso por e-mail e push ao aluno e aos responsáveis quando uma prova é publicada, alterada ou retirada do calendário; preferência "Calendário de provas" (HU-ACA-007).
- Perfil padrão Supervisão escolar, que marca provas e consulta turmas e diários.

### Alterado — decisões do Product Owner (2026-12-25)

- O Administrador atribui e retira o perfil Orientação sem ganhar a edição de dados de saúde (exceção da RN-IAM-006, ADR-0007).
- Exceção no portão `security` só para a CVE-2026-137940 do `pillow`, válida até 2027-03-31 (ADR-0033).
- ADR-0042 e ADR-0043 aceitos.

### Adicionado — ciclo C6.4 (2026-12-25)

- Régua de cobrança: até 10 lembretes antes e depois do vencimento, uma mensagem por responsável e etapa, só no horário de contato (RF-FIN-008, HU-FIN-005, RN-FIN-009).
- Inadimplência por responsável, com faixas de atraso, taxa de 12 meses e lembrete manual; "Em atraso" no painel de início (T-151).
- Importação de saldos em aberto de outro sistema, sem encargos novos (RF-IMP-003, HU-IMP-002).
- Permissões `finance.delinquency.view`, `finance.dunning.manage` e `imports.balance.manage`; parâmetros `finance.dunning_start_hour`, `finance.dunning_end_hour` e `finance.dunning_weekdays_only`; preferência "Lembretes de pagamento"; ADR-0042 e ADR-0043 (propostos).

### Alterado — ciclo C6.4

- ADR-0041 aceito.
- `enrollment_id` das parcelas pode ser nulo na API, e as parcelas ganham `description` (saldos importados).

### Adicionado — calendário de provas (2026-12-24)

- Provas por turma e disciplina no calendário acadêmico, com horário, matéria, rascunho e publicação (RF-ACA-019, HU-ACA-007).
- Provas publicadas no portal: "Calendário de provas" em Acadêmico e "Próxima prova" no Início (RF-POR-002).
- Tabela `academic_exam`, rotas `/api/v1/academic/exams/` e permissão `academic.exam.manage` (Direção e Secretaria, **A VALIDAR**).

### Alterado — menu por categoria (2026-12-24)

- Menu lateral do backoffice em seis categorias que podem ser fechadas: Secretaria, Pedagógico, Financeiro, Comunicação, Escola, e Acesso e segurança. Com o menu recolhido, um traço separa as categorias.
- Itens renomeados para não repetir a categoria: "Acadêmico" virou "Diários", "Financeiro" virou "Parcelas e cobranças" e "Comunicação" virou "Comunicados". As rotas não mudaram.

### Corrigido

- Gaveta do menu no celular passa a rolar; antes, os últimos itens ficavam fora da tela.

### Adicionado — ciclo C6.3 (2026-12-24)

- Boleto com PIX emitido na conta da escola, dias antes do vencimento ou a pedido; PIX do dia para parcela vencida (RF-FIN-004, HU-FIN-002).
- Baixa automática por webhook e consulta diária; "Cobranças a resolver" para o que não bate (RF-FIN-005, HU-FIN-003).
- Financeiro no portal para quem paga, com PIX e boleto (RF-POR-003, HU-POR-002), e aviso de pagamento recebido.
- Gateway de demonstração e adaptador do Asaas, **ainda não validado em sandbox** (produção bloqueada). Permissão `finance.gateway.manage`; parâmetro `finance.charge_lead_days`; ADR-0041 (proposto).

### Alterado — identidade visual (2026-12-24)

- Novo visual nos temas claro, escuro e automático: verde-lousa como cor padrão, fontes Besley e Atkinson Hyperlegible Next servidas pela aplicação, item ativo do menu em forma de divisória de fichário, cartões sem sombra e tabelas com cabeçalho mais firme. A estrutura do menu não mudou.
- Menu "Cor da escola" no cabeçalho, para quem tem `institution.parameter.manage`: dez cores prontas ou qualquer outra, com prévia (HU-PLT-004, parcial: falta o logo). Parâmetro `appearance.brand_color` e rota pública `GET /api/v1/institution/branding/`.

### Adicionado — ciclo C6.2 (2026-12-24)

- Bolsas e descontos por matrícula, com tipos, período, justificativa e aprovação da Direção acima do limite (RF-FIN-003, RF-MAT-011, HU-MAT-006).
- Multa, juros, desconto de pontualidade e regra de acumulação no plano de pagamento (RF-FIN-006, HU-FIN-004).
- Registro de pagamento integral, dispensa de encargos com motivo e estorno por lançamento contrário (RN-FIN-007).
- Parcelas pagas marcadas para revisão quando a matrícula muda depois do pagamento.
- Telas "Bolsas e descontos" e "Tipos de desconto"; total recebido; descontos a aprovar no painel de início.
- Permissões `finance.payment.manage`, `finance.discount.grant` e `finance.discount.approve`; parâmetro `finance.discount_approval_limit_pct`; ADR-0040 (proposto).

### Alterado — ciclo C6.2

- ADR-0039 aceito.
- `enrollment.block_re_enrollment_with_debt` passa a ter efeito: consulta as parcelas vencidas em aberto do aluno.

### Adicionado — ciclo C6.1 (2026-12-24)

- App `finance`: planos de pagamento por unidade, período e série, com simulação das parcelas (RF-FIN-001, HU-FIN-001).
- Parcelas geradas na efetivação da matrícula (RF-FIN-002) e recalculadas em transferência, trancamento, reingresso e cancelamento (RF-FIN-014, HU-MAT-005).
- Telas "Financeiro", "Planos de pagamento" e "Matrículas sem parcelas"; quadro de parcelas na matrícula; pendência no painel de início.
- Permissões `finance.plan.manage`, `finance.installment.view` e `finance.installment.manage`; ADR-0039 (proposto).

### Alterado — ciclo C6.1

- ADR-0038 aceito.
- O item Financeiro sai do menu do portal até a tela existir (C6.3).

### Adicionado — ciclo C5.3 (2026-12-24)

- Recuperação final configurável no sistema de avaliação e lançada pelo professor (RF-ACA-006).
- Resultado final por turma: apuração, publicação e reabertura com justificativa (RF-ACA-007, HU-ACA-004).
- Conselho de classe com ata em PDF (RF-ACA-008); parâmetro `academic.council_overrides_attendance`.
- Boletim em PDF por aluno ou por turma e notas das etapas fechadas no portal (RF-ACA-009, RF-POR-002, HU-ACA-005).
- Histórico escolar com estudos em outras escolas e versões arquivadas (RF-ACA-010).
- Eventos `ReportCardAvailable` e `FinalResultPublished`, com aviso ao aluno e à família.
- Permissões `academic.result.manage` e `academic.council.manage`; ADR-0038 (proposto).

### Alterado — ciclo C5.3

- ADR-0037 aceito.
- A rematrícula propõe a mesma série ao aluno reprovado.
- Etapa não pode ser reaberta enquanto o resultado da turma estiver publicado.
- Backoffice no celular: tabelas largas rolam dentro do próprio quadro, sem empurrar a página.

### Adicionado — ciclo C5.2 (2026-12-24)

- Sistemas de avaliação por matriz ou série, com nota, conceito ou parecer, fórmulas, arredondamento, recuperação e simulador (RF-ACA-003, RF-ACA-004, HU-ACA-002).
- Avaliações, notas, conceitos e pareceres por etapa, com médias calculadas no servidor (RF-ACA-005, RF-ACA-006, HU-ACA-003).
- Fechamento e reabertura da etapa, com pendências, auditoria e aviso à família quando um resultado muda (RF-ACA-002, RN-ACA-007): evento `StageGradesChanged` e categoria de notificação "Correções de resultado".
- Telas "Notas e fechamento", "Fechamento de etapa" e "Sistemas de avaliação"; diários com fechamento atrasado no painel de início.
- Permissão `academic.grading.manage`; ADR-0037 (proposto).

### Alterado — ciclo C5.2

- ADR-0036 aceito.
- Etapa com diário fechado bloqueia aulas e chamadas daquela turma-disciplina.

### Adicionado — ciclo C5.1 (2026-12-24)

- Diário de classe: aulas com plano e conteúdo, e chamada com todos presentes por padrão (RF-ACA-001, HU-ACA-001).
- Área do professor: Hoje, Minhas turmas, diário, aula e avisos. Quem só tem o perfil Professor entra direto em "Hoje".
- Acompanhamento dos diários em `/app/academico` e frequência do aluno em `/portal/academico`.
- Alertas de faltas à Direção e à família em 50% e 80% do limite (RF-ACA-018, HU-ACA-006), com evento `AttendanceThresholdReached` e a categoria de notificação "Alertas de frequência".
- Alunos perto do limite de faltas e aulas sem chamada no painel de início.
- Permissões `academic.diary.view`, `academic.diary.edit` e `academic.diary.override`; parâmetros `academic.attendance_first_alert_pct` e `academic.attendance_second_alert_pct`; ADR-0036 (proposto).

### Alterado — ciclo C5.1

- ADR-0035 aceito.

### Adicionado — ciclo C4.4 (2026-12-24)

- Movimentações da matrícula efetivada: transferência interna e externa, trancamento, reingresso e cancelamento, com motivo e data de efetivação (RF-MAT-009, RF-MAT-010, HU-MAT-005).
- Saídas com data futura ficam agendadas e são aplicadas por tarefa; o agendamento pode ser desfeito.
- Eventos `EnrollmentTransferred`, `EnrollmentLocked`, `EnrollmentResumed` e `EnrollmentCancelled` (RN-MAT-005).
- Declaração de transferência em PDF; tela `/app/matriculas/movimentacoes`; ADR-0035 (proposto).

### Alterado — ciclo C4.4

- ADR-0034 aceito.

### Adicionado — ciclo C4.3 (2026-12-24)

- Pré-matrícula online em `/pre-matricula`, sem login, com protocolo e código de acesso, envio de documentos e acompanhamento (RF-MAT-004, HU-MAT-001). Desligada por padrão: parâmetro `enrollment.online_pre_enrollment`.
- Fila de pré-matrículas para a Secretaria, com aviso de cadastro parecido, conversão em matrícula e recusa; item no painel de início.
- Rematrícula por campanha, com pedido, documentos e contrato no portal (RF-MAT-007, HU-MAT-004).
- Porta `FinancialStandingPort` e parâmetro `enrollment.block_re_enrollment_with_debt`, sem efeito até o módulo financeiro (RN-MAT-003).
- Expurgo diário das pré-matrículas; limite `public_form` de 30 requisições por minuto por IP; ADR-0034 (proposto).

### Alterado — ciclo C4.3

- Matrícula registrada pela Secretaria é marcada como rematrícula quando o aluno já tem matrícula em outro período.
- ADR-0032 e ADR-0033 aceitos.

### Adicionado — ciclo C4.2 (2026-12-23)

- Documentos exigidos por titular e curso, com conferência pelo cadastro da pessoa e dispensa justificada (RN-MAT-006).
- Contrato gerado de modelo versionado, em PDF, com envio para assinatura eletrônica, novas tentativas, reenvio, cancelamento e contingência em papel (RF-MAT-006, HU-MAT-003). Só o adaptador falso existe; o real depende de sandbox.
- Webhook `/api/v1/webhooks/<provider>/<token>/`, varredura periódica e evento `ContractSigned`.
- Efetivação bloqueada com pendências (`409 enrollment_requirements_pending`).
- Tela `/app/matriculas/configuracao`; documentos e contrato no detalhe da matrícula; coluna Contrato na lista; contratos com falha no painel de início.
- Permissões `enrollment.document.waive` e `enrollment.settings.manage`; parâmetros `enrollment.require_documents`, `enrollment.require_contract` e `enrollment.contract_sign_days`.
- Comando `configure_signature`; dependência `reportlab`; ADR-0033 (proposto).
- Terraform: o ALB encaminha `/api/v1/webhooks/*` à API nos hosts das escolas.

### Alterado — ciclo C4.2

- Porta `SignatureProvider` movida de `apps/core` para `apps/enrollment/adapters`.

### Corrigido — revisão da C4.1 (2026-12-23)

- Registrar matrícula pelo ID de um aluno de unidade fora do escopo revelava nome e RA; agora é recusado.
- A efetivação confere de novo o cadastro do aluno e o responsável financeiro.
- Filtro de situação inválido devolve 422, e não uma lista vazia.

### Adicionado — ciclo C4.1 (2026-12-21)

- App `enrollment` (schema do tenant), API em `/api/v1/enrollment/`, exige o módulo `enrollment` (HU-MAT-002):
  - matrícula pendente com vaga reservada e contagem sob trava da turma (RN-MAT-001), exceção com `enrollment.capacity.override` e justificativa;
  - uma matrícula vigente por aluno, curso, série, período e unidade (RN-MAT-008);
  - responsável financeiro entre os responsáveis vigentes ou o próprio aluno maior (RN-CAD-004);
  - efetivação: aluno ativo, `SectionEnrollment` em cada turma-disciplina e evento `EnrollmentConfirmed` no outbox (RF-MAT-012);
  - cancelamento da pendente com motivo; ocupação das turmas; busca de alunos e responsáveis.
- Telas `/app/matriculas`, `/app/matriculas/nova` e `/app/matriculas/{id}`; matrículas pendentes no painel de início.
- `ConfirmDialog` aceita campos extras (ex.: motivo).
- Interfaces `curriculum.class_group_info`, `lock_class_group`, `class_groups_for`, `class_group_names`, `class_group_section_ids`; `people.student_info`, `student_infos`, `search_students`, `financial_guardian_options`, `person_names`, `set_student_status`.
- ADR-0032 (proposto).

### Adicionado — ciclo C3.4 e painel de início (2026-12-21)

- Porta `SignatureProvider` e adaptador `FakeSignatureProvider` (`apps/core/signature.py`):
  - envelopes com signatários em ordem e idempotência por referência externa;
  - webhooks assinados por HMAC-SHA256;
  - download do PDF assinado e do log de evidências.
- Teste de contrato da porta. O resultado do spike fica no ADR-0018: Clicksign como primeira opção e ZapSign como segunda, ainda sem confirmação em sandbox.
- Painel na tela de início (`/app`), com saudação e três blocos:
  - **O que precisa da sua atenção**, ordenado por urgência: períodos que já deveriam ter começado ou terminado, ou que terminam em até 15 dias; comunicados em rascunho; comunicados com menos de 80% de confirmação; confirmações pendentes na caixa do usuário; importações aguardando confirmação ou com falha.
  - **Indicadores**: períodos, comunicados, importações e eventos.
  - **Próximos eventos**: calendário dos próximos 30 dias.
- O painel só mostra o que o perfil e os módulos permitem. Se uma fonte falhar, o restante continua visível e a tela avisa o que não carregou.

### Adicionado — calendário visual (2026-12-21)

- Tela `/app/calendario` ganhou uma grade mensal acima da lista: eventos coloridos por tipo, legenda, destaque de hoje e navegação entre os meses do intervalo filtrado. A lista continua igual.
- A grade abre no mês do primeiro evento quando hoje está fora do intervalo, navega livremente (meses fora do filtro são buscados na API, com os filtros de unidade e tipo), oferece atalhos para os meses com eventos e mostra os detalhes do dia ao clicar num evento.

### Adicionado — ciclo C3.3 (2026-12-20)

- App `imports` (schema do tenant), API em `/api/v1/imports/`, exige o módulo `imports` e `imports.job.manage` (HU-IMP-001):
  - modelo de planilha XLSX ou CSV com uma linha por aluno e até dois responsáveis (RF-IMP-001);
  - leitura e validação no envio, com prévia, relatório por linha e campo e download das rejeitadas com o motivo (RF-IMP-002);
  - confirmação com gravação assíncrona, uma transação por linha, pelos services de `people`;
  - origem rastreada em `ExternalReference` e reimportação idempotente (RF-IMP-004);
  - expurgo diário do conteúdo das linhas após 90 dias e no cancelamento.
- Telas `/app/importacao` (T-180) e `/app/importacao/{id}` (T-181); item "Importação" no menu.
- Interfaces `people.import_person`, `import_student`, `import_guardianship`, `persons_by_cpf`, `student_person_ids`, `has_possible_duplicate`; `institution.unit_ids_by_code`.
- Dependência `openpyxl` (ADR-0031).

### Adicionado — ciclo C3.2 (2026-12-20)

- App `portal` (schema do tenant), exige o módulo `portal`: `GET /api/v1/portal/context/` (alunos acompanhados e instituições) e `GET /api/v1/portal/students/{id}/` (HU-POR-001).
- Shell PWA: manifest, service worker com cache só do app shell, página offline e faixa sem conexão (ADR-0019).
- Telas `/portal`, `/portal/avisos` e `/portal/mais`, com seletor de aluno e de instituição.
- Web Push (RFC 8291/8292): `PushSubscription`, fila `PushDelivery`, `push/config/` e `push/subscriptions/`; comando `generate_vapid_keys`; segredo `vapid-private-key` no Terraform (RF-COM-002).
- Interfaces `people.portal_students`, `identity.active_tenant_ids`, `platform.primary_domains`.

### Alterado — ciclo C3.2

- Usuário com perfis só de aluno ou responsável é redirecionado de `/app` para `/portal`.

### Adicionado — ciclo C3.1 (2026-12-20)

- App `communication` (schema do tenant), API em `/api/v1/communication/`, exige o módulo `communication`:
  - comunicados com público por unidades, perfis e turmas, resolvido e gravado na publicação (RF-COM-001, ADR-0030);
  - confirmação de leitura, caixa de entrada do usuário e acompanhamento por destinatário;
  - e-mail na publicação por fila `EmailDelivery`, com reenvio periódico e provedor pelo `EMAIL_BACKEND` (SES por SMTP) (RF-COM-002);
  - modelos de mensagem com variáveis `${nome}`; modelo `announcement.published` semeado;
  - preferências de notificação por categoria e canal (RF-COM-003).
- Permissões `communication.announcement.view`, `communication.announcement.manage` e `communication.template.manage`.
- Telas `/app/comunicacao`, `/app/comunicacao/{id}`, `/app/comunicacao/modelos` e `/app/comunicados`.
- Interfaces `access.users_with_roles`, `visible_roles`; `identity.active_member_contacts`; `curriculum.class_group_units`, `class_group_teacher_ids`, `open_class_groups`; `people.teacher_user_ids`; `institution.active_units`.

### Alterado — ciclo C3.1

- Item "Comunicação" do menu usa `communication.announcement.view`; novo item "Meus comunicados".

### Adicionado — ciclo C2.2 (2026-12-20)

- Turmas da educação básica (`ClassGroup`): criadas por série da matriz vigente, geram uma turma-disciplina por disciplina; situação planejada, aberta e encerrada (HU-CAD-007).
- Turma-disciplina (`Section`, ADR-0014); no superior, oferta direta por disciplina, com vagas e sala próprias.
- Alocação docente (`TeachingAssignment`): titular, auxiliar ou substituto, com vigência dentro do período, sem sobreposição; `GET /api/v1/curriculum/my-sections/` para o professor (RN-ACA-006).
- Capacidade de turma e oferta (RN-MAT-001), limitada à da sala (A VALIDAR).
- `GET /api/v1/curriculum/offer-options/`; permissões `curriculum.class.view` e `curriculum.class.manage`.
- Telas `/app/turmas`, `/app/turmas/{id}` e `/app/ofertas`.
- Interfaces `institution.period_info`, `period_names`, `unit_periods` e `people.teacher_is_active`, `teacher_names`, `teacher_for_user`, `active_teachers`.

### Alterado — ciclo C2.2

- Sala usada por turma ou oferta não encerrada não pode ser excluída (`room_in_use`).

### Adicionado — ciclo C2.1 (2026-12-20)

- App `curriculum` (schema do tenant), com API em `/api/v1/curriculum/`:
  - cursos da educação básica (por etapa) e do superior (por grau), com as unidades que os ofertam (RF-CAD-013, RF-CAD-014);
  - catálogo de disciplinas; disciplina em uso só pode ser desativada;
  - matriz curricular versionada (rascunho, vigente, descontinuada), com níveis, disciplinas, créditos, forma de avaliação e cópia para nova versão (ADR-0014);
  - pré-requisitos e correquisitos no superior, sem ciclos;
  - salas e espaços por unidade, com capacidade e recursos (RF-CAD-015).
- Permissões `curriculum.*` (distribuição por perfil A VALIDAR).
- Telas `/app/cursos`, `/app/matrizes/{id}`, `/app/disciplinas` e `/app/salas`.
- `institution.interfaces.unit_offers`; `docs/modulos/estrutura-academica.md`; seção 10 da rastreabilidade; dicionário do `curriculum`.

### Corrigido — fechamento do C1C (2026-12-19)

- Terraform: a API recebia `FILES_BUCKET`, mas o backend exige `DOCUMENTS_BUCKET`. Agora recebe `DOCUMENTS_BUCKET`, `DOCUMENTS_REGION` e `DOCUMENTS_KMS_KEY_ID`, e o papel da tarefa pode ler as etiquetas dos objetos (`s3:GetObjectTagging`).

### Adicionado — fechamento do C1C

- Plano do GuardDuty Malware Protection for S3 no módulo `storage`, com papel IAM próprio (ADR-0029).
- ADR-0029 aceito; C1C.3 aprovado.

### Adicionado — ciclo C1C.3 (2026-12-19)

- App `documents`: versões imutáveis com SHA-256, tipo pelos bytes (PDF, JPEG, PNG, WebP), limite de 8 MB, S3 com SSE-KMS ou disco local, verificação pelo GuardDuty e download por URL pré-assinada de 300 s (RF-CAD-011).
- Documentos da pessoa com validade, conferência e novas versões; foto; laudo médico restrito à saúde (HU-CAD-006).
- Telas de pessoas: lista e busca, cadastro com duplicidade, ficha com contatos, aluno e responsáveis, saúde restrita, professor, funcionário e documentos.
- ADR-0029 (proposto); `docs/modulos/documentos.md`.

### Alterado — ciclo C1C.3

- ADR-0028 aceito; C1C.2 aprovado.

### Adicionado — ciclo C1C.2 (2026-12-19)

- App `people` (schema do tenant), com API em `/api/v1/people/`:
  - pessoa única com contatos, endereços e consulta de CEP pela porta `AddressLookup` (ViaCEP, com cache; a falha não bloqueia) (RF-CAD-001);
  - duplicidade por CPF (409 com a pessoa existente) e alerta por nome, nascimento e mãe, com confirmação (RN-CAD-001);
  - busca por nome, nome social, CPF ou RA; índice trigram criado só quando `pg_trgm` existe;
  - aluno com RA pela máscara da unidade; cadastro incompleto e aluno não ativável sem responsável legal quando menor (RN-CAD-002, RN-CAD-003);
  - vínculos de responsáveis com papéis legal, pedagógico e financeiro e restrição com documento (RN-CAD-004, RN-CAD-005);
  - saúde e necessidades especiais cifradas, leitura auditada com justificativa para quem só lê; adaptações pedagógicas visíveis ao Professor (RN-CAD-006);
  - contatos de emergência e autorizados a buscar; professor com formação e funcionário com lotação na mesma pessoa (RN-CAD-008);
  - anonimização bloqueada por vínculo ativo (RN-CAD-007, RN-LGPD-004);
  - rotina diária que publica `StudentReachedMajority`.
- Permissões `people.*`; `people.identity.view` e `people.health.view` são sensíveis e exigem MFA.
- ADR-0028 (proposto); `docs/modulos/pessoas.md`; seção 9 da rastreabilidade; dicionário de dados do `people`.

### Alterado — ciclo C1C.2

- ADR-0027 aceito.

### Adicionado — ciclo C1C.1 (2026-12-19)

- App `institution` (schema do tenant), com API em `/api/v1/institution/`:
  - unidades com tipo, níveis ofertados, vínculo de polo, CNPJ, INEP, e-MEC e endereço (HU-NUC-001);
  - períodos letivos com dias da semana letivos e situação planejado → em andamento → encerrado, com reabertura pela Direção mediante justificativa auditada (HU-NUC-002, RN-NUC-001, RN-NUC-004);
  - etapas avaliativas dentro do período, com prazo de lançamento (RF-NUC-003);
  - calendário acadêmico com efeito no cômputo derivado do tipo do evento; eventos internos ou públicos (RF-NUC-004);
  - dias letivos, carga prevista e alerta de mínimo por período (RF-NUC-005, RN-NUC-002, RN-NUC-003);
  - parâmetros tipados definidos em código, sobrescritos por instituição ou unidade, com histórico na auditoria (RF-NUC-006, HU-NUC-004);
  - numeração de RA por unidade e ano com `SELECT ... FOR UPDATE` e máscara parametrizável (RF-NUC-007).
- Permissões `institution.*` nos perfis padrão, conforme a matriz de perfis.
- `assign_role` recusa unidade inexistente (`unit_not_found`).
- Telas: Unidades, Períodos letivos (lista e detalhe com etapas e dias letivos), Calendário e Parâmetros, nos temas claro e escuro, com tabelas zebradas.
- Nomes estáveis para enums homônimos no OpenAPI (`ENUM_NAME_OVERRIDES`).
- ADR-0027 (proposto); `docs/modulos/nucleo.md`; seção 8 da rastreabilidade; dicionário de dados do `institution`.

### Corrigido — ciclo C1C.1

- Testes: dados do schema de tenant vazavam entre testes, porque o `flush` só alcança o `search_path` corrente. A fixture `tenants` agora esvazia os schemas e ressincroniza o catálogo.

### Alterado — ciclo C1C.1

- Menu: o item "Configurações" (permissão prevista `institution.settings.view`) deu lugar a Unidades, Períodos letivos, Calendário e Parâmetros, com as permissões reais.

### Adicionado — ciclo C1B.2 (2026-12-18)

- BFF de autenticação (ADR-0025):
  - rota `/api/auth/[action]` com as ações `login`, `mfa-verify`, `select`, `mfa-setup`, `mfa-confirm`, `password-forgot`, `password-reset`, `invitation-accept`, `logout` e `logout-all`;
  - corpo validado com zod, limite de 16 KB e CSRF por mesma origem;
  - tokens e pré-autenticação só em cookies `__Host-` httpOnly (`alv_at`, `alv_rt`, `alv_pa`);
  - renovação do access no `proxy.ts` e no BFF genérico, com uma única chamada de refresh por processo;
  - no host do Console, só sessão de plataforma; as instituições aparecem como links para o host de cada uma.
- Telas:
  - login em etapas (senha, MFA, código de recuperação, escolha de contexto) e ativação obrigatória do MFA com QR Code e códigos de recuperação;
  - recuperação e redefinição de senha, aceite de convite, conta (troca de senha, MFA, logout global);
  - backoffice: usuários, perfis, autorização do suporte, auditoria com filtros, cursor e CSV;
  - Console: instituições (lista, provisionamento, detalhe, ciclo de vida, módulos, faturas), planos, auditoria e conta.
- Navegação filtrada por permissões e módulos reais (`/access/me`, `/platform/me`) e faixa de sessão de suporte.
- Leitura no servidor (`serverApiGet`, `getTenantAccess`, `getPlatformAccess`) com redirecionamento por status.
- Backend:
  - `TRUSTED_PROXY_COUNT` (também no `NUM_PROXIES` do DRF);
  - `MeTenantSerializer`;
  - `paginated_schema`;
  - log `http_request` por requisição (método, padrão da rota, status, duração).
- Modo local sem Docker nem Redis (`ALVORVIA_LOCAL_INMEMORY` em `config/settings/local.py`).
- `ALVORVIA_MFA_ENFORCED` (padrão `true`): `false` dispensa o MFA obrigatório (RN-IAM-003) só em testes manuais locais. `production.py` sempre força `True`. Quem já ativou o MFA continua precisando informar o código.
- Modo escuro:
  - seletor no cabeçalho com as opções Claro, Escuro e Automático (sistema);
  - preferência guardada no cookie `alv_theme` e aplicada pelo servidor, sem piscar e sem script inline;
  - cores semânticas próprias para o tema escuro e toolbar "Tema" no Storybook.
- Menu lateral escuro (`#0e182c`), com item ativo em `#1d65f1`.
- Zebrado leve nas tabelas e na lista de permissões dos perfis, visível nos dois temas: tabelas e grupos de permissões sobre `--surface`, listra clara `#f1f5f9` e `--warning` claro ajustado para `#975a07` (contraste de 5,07:1 sobre a listra).
- Links com a cor própria `--link` em vez da cor da marca, para manter o contraste nos dois temas.
- Portas locais: frontend em **3010** (`pnpm dev` e Compose) e API em **8010** no host. Dentro do Compose e na AWS, a API continua em `api:8000`, e a imagem de produção do frontend em 3000.
- Terraform: `TRUSTED_PROXY_COUNT` na `api` e no `web`; `ALVORVIA_PUBLIC_SCHEME` no `web`.
- ADR-0025 e ADR-0026 (propostos); `docs/modulos/frontend-acesso.md`; seção 7 da rastreabilidade.

### Corrigido — ciclo C1B.2

- **Segurança — tokens nos logs:** o Celery registrava os argumentos da tarefa de e-mail, incluindo o link de convite ou de redefinição de senha com o token e o endereço do destinatário. Agora:
  - as tarefas são enfileiradas por `enqueue_identity_email`, com `argsrepr`/`kwargsrepr` ocultos;
  - o mascaramento dos logs também remove `token=`, `uid=`, `code=` e parâmetros semelhantes em URLs, o que cobre o modo eager local e outros caminhos.

- **Segurança:** o IP do cliente vinha do primeiro endereço do `X-Forwarded-For`, que o cliente pode forjar. Isso permitia contornar o bloqueio por tentativas e o *rate limiting* e falsificava a trilha. Agora o IP é contado a partir do fim, pelo número de proxies confiáveis.
- **Links entre hosts sem a porta:** os links dos e-mails (convite, redefinição de senha) e os links do Console para as instituições não incluíam a porta, o que quebrava o uso local em `:3000`. Agora existe a variável `ALVORVIA_PUBLIC_PORT`, vazia em staging e produção.
- **Contrato:** listas paginadas do Console (instituições e faturas) estavam declaradas como lista simples no OpenAPI.

### Alterado — ciclo C1B.2

- ADR-0023 e ADR-0024 aceitos; C1B.1 aprovado.
- Removidos `components/auth/login-form.tsx` e as rotas `/api/auth/login` e `/api/auth/logout`, substituídos pela rota dinâmica.

### Adicionado — ciclo C1B.1 (2026-12-18)

- Resolução de tenant (`TenantResolutionMiddleware`):
  - por domínio, ou por `X-Tenant` somente nos hosts internos (`TENANT_HEADER_HOSTS`);
  - host do Console sempre no `public`;
  - 404 `tenant_not_found` e 403 `tenant_unavailable`;
  - tenant suspenso fica somente leitura, exceto a autenticação;
  - cache global invalidado por sinais.
- Autenticação (ADR-0023):
  - login por e-mail ou CPF em etapas (`authenticated`, `mfa_required`, `select_tenant`, `mfa_setup_required`), com tokens de pré-autenticação assinados e de uso único;
  - JWT com claims `ctx`, `tid` e `amr`; refresh com rotação e blacklist; logout e logout global;
  - MFA TOTP (`pyotp`, QR em SVG) com 10 códigos de recuperação;
  - bloqueio após 5 falhas em 15 minutos, com aviso por e-mail;
  - rate limiting (`auth` 20/min, `auth_sensitive` 5/min);
  - recuperação e troca de senha, convite por e-mail e vínculos com a instituição.
- App `access` (tenant):
  - catálogo de permissões declarado por app e sincronizado em cada migração;
  - 10 perfis padrão (MFA obrigatório para Administrador, Secretaria, Financeiro, Orientação e Suporte);
  - perfis personalizados, atribuição com escopo por unidade e `EffectiveAccess` em cache;
  - permissões `HasPermission` e `ModuleEnabled`, negando por padrão e auditando recusas;
  - convite de membros e acesso temporário do suporte, somente leitura.
- `platform`:
  - provisionamento de tenant assíncrono e idempotente (schema, catálogo, convite do administrador), com remoção do schema em caso de falha;
  - transições de situação; módulos por plano e por tenant; catálogo de módulos semeado;
  - faturas manuais e API do Console, com perfis da equipe da plataforma e MFA obrigatório.
- Auditoria:
  - consulta com filtros e paginação por cursor;
  - exportação CSV com neutralização de fórmulas;
  - trilha da plataforma no `public`.
- Portas entre apps `public` e de tenant (`apps.core.ports`, ADR-0024).
- Validadores de CNPJ (inclusive alfanumérico) e CPF.
- E-mails transacionais (convite, redefinição e troca de senha, bloqueio, MFA ativado) por tarefa Celery; Mailpit no Compose.
- Segredo `jwt-signing-key` e variáveis de domínio no Terraform.
- ADR-0023 e ADR-0024, propostos.
- Documentação: `docs/modulos/identidade-e-acesso.md`, `docs/modulos/plataforma.md`, `docs/seguranca/matriz-permissoes.md`.

### Alterado — ciclo C1B.1

- `audit` passa a ser app compartilhado (public e tenant). As partições usam nomes qualificados pelo schema; antes, uma partição do `public` podia ser encontrada pelo `search_path`.
- O contrato OpenAPI é gerado com `--urlconf config.urls_openapi` e reúne as rotas do `public` e do tenant.
- C1A.2 aprovado; ADR-0021 e ADR-0022 aceitos.
- DT-01, DT-04 e DT-09 resolvidos.

### Adicionado — ciclo C1A.2 (2026-12-18)

- Frontend Next.js 16 (React 19, TypeScript estrito, pnpm):
  - `proxy.ts` com resolução de tenant pelo host, áreas por tipo de host, sessão obrigatória, CSP com nonce e `X-Request-ID`;
  - BFF `/api/bff/*` → `/api/v1/*` com Bearer do cookie, `X-Tenant`, lista branca de cabeçalhos, proteção contra CSRF e erros padronizados;
  - cookies de sessão `__Host-` httpOnly e logout;
  - shells do backoffice, da área do professor, do portal e do console;
  - páginas de login, sem permissão, módulo indisponível, 404 e erro.
- Design system base: tokens (Tailwind 4), Button, Input, Field, Card, StatusBadge, InlineAlert, EmptyState, Skeleton, Dialog/ConfirmDialog, Tabs, AppShell, PageHeader e SkipLink; validação de contraste da marca do tenant.
- Storybook 11 com addon a11y e seletor de marca; axe em todas as stories no CI.
- Contrato OpenAPI versionado em `docs/api/openapi.yaml` e tipos TypeScript gerados, ambos conferidos no CI.
- Dockerfile do frontend (`standalone`, usuário não root) e serviço `web` no Compose.
- Terraform (AWS sa-east-1):
  - bootstrap do estado (S3 com bloqueio nativo);
  - módulos de rede, KMS, ECR, RDS, ElastiCache, S3, Secrets Manager, ALB com WAF, cluster e serviços ECS (incluindo PgBouncer e tarefa de migração) e OIDC do GitHub;
  - ambientes dev e staging;
  - testes de plano com provedor simulado.
- CI: workflows `frontend` e `infra` (fmt, validate, test, checkov); `pnpm audit` no workflow de segurança; contrato OpenAPI conferido no workflow `backend`.
- ADR-0021 (Terraform) e ADR-0022 (frontend: segurança e testes), propostos.
- Documentação: `docs/modulos/frontend-shell.md`, `docs/infraestrutura/`, `docs/api/`.

### Alterado — ciclo C1A.2

- ADR-0019 e ADR-0020 aceitos; protótipos (docs/ux) aprovados na versão 1.0.0.
- DT-03 (observabilidade) movido para o C1B.

### Adicionado — ciclo C1A.1 (2026-12-18)

- Backend Django 5.2 com django-tenants (schema por tenant), settings por ambiente e Celery ciente de tenant.
- `core`:
  - `BaseModel`/`SoftDeleteModel` com UUIDv7;
  - classificação LGPD por campo com system checks `core.E001`/`core.E002`;
  - `EncryptedTextField` (MultiFernet com rotação) e HMAC de identificadores;
  - contexto de requisição e `X-Request-ID`;
  - outbox transacional e inbox idempotente;
  - logs JSON com mascaramento de dados pessoais;
  - formato de erro padrão da API;
  - `/healthz` e `/readyz`;
  - gerador do dicionário de dados.
- `audit`: tabela append-only particionada por mês, com gatilho de imutabilidade, mascaramento de campos restritos e sensíveis e manutenção de partições.
- Models iniciais de `platform` (`Module`, `Plan`, `PlanModule`, `Tenant`, `Domain`) e `identity` (`User`).
- Testes de isolamento entre tenants e de `search_path` sob concorrência (R-A03).
- Docker Compose (PostgreSQL 16, PgBouncer em modo transação, Redis, API, worker, beat) e Dockerfile.
- CI:
  - qualidade (ruff, mypy, import-linter, checks, migrações, dicionário);
  - testes com cobertura mínima de 85%;
  - testes via PgBouncer;
  - segurança (gitleaks, pip-audit, SAST);
  - documentação (`mkdocs build --strict`).
- MkDocs Material e documentação do módulo de fundação.

### Alterado

- Documentação de dados alinhada à implementação:
  - `User.email` passa a ser único;
  - o gatilho de auditoria é escrito em SQL;
  - o formato de `changes` foi definido;
  - `Tenant.contact_email` foi classificado.
