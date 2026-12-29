# Matriz de permissões

Matriz das permissões atômicas (`<módulo>.<recurso>.<ação>`) por perfil padrão, conforme [ADR-0007](../adr/0007-autorizacao-rbac-abac.md) e [perfis.md](../requisitos/perfis.md).

**Fonte da verdade:** o código. Cada app declara `PERMISSIONS` em `<app>/permissions.py`. A função `apps.access.catalog.sync_catalog` sincroniza o catálogo e os perfis padrão em cada tenant no provisionamento e após cada `migrate_schemas`. Esta página deve ser atualizada no mesmo PR que alterar um catálogo (verificação manual por enquanto; a geração automática está prevista com o dicionário de dados, conforme [ADR-0016](../adr/0016-dicionario-gerado-dos-models.md)).

Legenda: ● concedida · — não concedida · **S** permissão sensível, sinalizada na tela de perfis. A marca **não** exige MFA por si só: quem exige é o perfil (RN-IAM-003). Administrador, Secretaria, Financeiro, Orientação e Encarregado têm MFA obrigatório; Direção e Supervisão, opcional (**A VALIDAR**, porque também têm permissões sensíveis).

## 1. Perfis da instituição (tenant)

Situação em C3.1. Os documentos de pessoas não têm permissão própria: o laudo médico segue `people.health.*`, os demais seguem `people.identity.view` e `people.person.manage`. As permissões dos módulos acadêmicos, financeiros e demais entram nos ciclos seguintes.

| Permissão | S | Admin | Direção | Supervisão | Secretaria | Financeiro | Professor | Orientação | Aluno | Responsável | Funcionário | Encarregado | Suporte¹ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `access.user.view` |  | ● | — | — | ● | — | — | — | — | — | — | — | ● |
| `access.user.manage` |  | ● | — | — | — | — | — | — | — | — | — | — | — |
| `access.role.view` |  | ● | — | — | ● | — | — | — | — | — | — | — | ● |
| `access.role.manage` |  | ● | — | — | — | — | — | — | — | — | — | — | — |
| `access.support_grant.manage` |  | ● | — | — | — | — | — | — | — | — | — | — | — |
| `audit.entry.view` | S | ● | — | — | — | — | — | — | — | — | — | — | — |
| `audit.entry.export` | S | ● | — | — | — | — | — | — | — | — | — | — | — |
| `institution.unit.view` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `institution.unit.manage` |  | ● | — | — | — | — | — | — | — | — | — | — | — |
| `institution.parameter.view` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `institution.parameter.manage` |  | ● | — | — | — | — | — | — | — | — | — | — | — |
| `institution.calendar.view` |  | ● | ● | ● | ● | ● | ● | ● | ● | ● | — | — | — |
| `institution.calendar.manage` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `institution.period.reopen` |  | ● | ● | — | — | — | — | — | — | — | — | — | — |
| `people.person.view` |  | ● | ● | — | ● | ● | — | ● | — | — | — | ● | — |
| `people.person.manage` |  | ● | — | — | ● | — | — | — | — | — | — | — | — |
| `people.identity.view` | S | ● | ● | — | ● | ● | — | — | — | — | — | — | — |
| `people.health.view` | S | ● | ● | — | — | — | — | ● | — | — | — | — | — |
| `people.health.manage` | S | — | — | — | — | — | — | ● | — | — | — | — | — |
| `people.accommodation.view` |  | ● | ● | — | — | — | ● | ● | — | — | — | — | — |
| `people.person.anonymize` | S | ● | — | — | — | — | — | — | — | — | — | ● | — |
| `curriculum.structure.view` |  | ● | ● | ● | ● | — | ● | ● | — | — | — | — | — |
| `curriculum.structure.manage` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `curriculum.room.view` |  | ● | ● | — | ● | — | ● | — | — | — | — | — | — |
| `curriculum.room.manage` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `curriculum.class.view` |  | ● | ● | ● | ● | — | —² | ● | — | — | — | — | — |
| `curriculum.class.manage` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `communication.announcement.view` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `communication.announcement.manage` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `communication.template.manage` |  | ● | ● | — | — | — | — | — | — | — | — | — | — |
| `imports.job.manage` |  | ● | — | — | ● | — | — | — | — | — | — | — | — |
| `enrollment.enrollment.view` |  | ● | ● | — | ● | — | — | ● | — | — | — | — | — |
| `enrollment.enrollment.manage` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `enrollment.report.export` | S | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `enrollment.capacity.override` |  | ● | ● | — | — | — | — | — | — | — | — | — | — |
| `enrollment.document.waive` |  | ● | ● | — | — | — | — | — | — | — | — | — | — |
| `enrollment.settings.manage` |  | ● | ● | — | — | — | — | — | — | — | — | — | — |
| `academic.diary.view` |  | ● | ● | ● | ● | — | — | ● | — | — | — | — | — |
| `academic.diary.edit` |  | ● | — | — | — | — | ● | — | — | — | — | — | — |
| `academic.diary.override` |  | ● | ● | — | — | — | — | — | — | — | — | — | — |
| `academic.grading.manage` |  | ● | ● | — | — | — | — | — | — | — | — | — | — |
| `academic.result.manage` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `academic.council.manage` |  | ● | ● | — | — | — | — | ● | — | — | — | — | — |
| `academic.report.export` | S | ● | ● | ● | ● | — | — | — | — | — | — | — | — |
| `academic.exam.manage` |  | ● | ● | ● | ● | — | — | — | — | — | — | — | — |
| `pedagogical.occurrence.register` |  | ● | ● | — | — | — | ● | ● | — | — | — | — | — |
| `pedagogical.occurrence.manage` | S | ● | ● | — | — | — | — | ● | — | — | — | — | — |
| `scheduling.timetable.view` |  | ● | ● | ● | ● | — | — | ● | — | — | — | — | — |
| `scheduling.timetable.manage` |  | ● | ● | — | ● | — | — | — | — | — | — | — | — |
| `supplies.stock.view` |  | ● | ● | — | ● | ● | — | — | — | — | — | — | — |
| `supplies.stock.manage` |  | ● | — | — | ● | — | — | — | — | — | — | — | — |
| `supplies.request.create` |  | ● | ● | ● | ● | ● | ● | ● | — | — | ● | — | — |
| `privacy.request.manage` | S | ● | — | — | — | — | — | — | — | — | — | ● | — |
| `privacy.consent.manage` | S | ● | — | — | — | — | — | — | — | — | — | ● | — |

¹ O perfil **Suporte da plataforma** é oculto e só vale durante uma autorização temporária concedida pelo Administrador (HU-IAM-005). Mesmo com permissões de consulta, a sessão de suporte é **somente leitura**: o `HasPermission` recusa métodos de escrita (escopo a validar, marcado **A VALIDAR**).

**Núcleo (`institution`):** derivado da matriz de [perfis.md §4](../requisitos/perfis.md): "Parametrização da instituição" (T/L/L) cobre unidades e parâmetros; "Calendário acadêmico" (T/E/E/L/L/L/L/L) cobre períodos, etapas e eventos. Quem não tem `institution.calendar.manage` vê só os eventos públicos. `institution.unit.view` libera a lista completa de unidades; os seletores de unidade usam `units/options/`, liberado por `institution.calendar.view`. A reabertura de período cabe à Direção (RN-NUC-004). O perfil Funcionário não aparece na matriz de perfis e não recebe permissões do núcleo (**A VALIDAR**).

**Supervisão escolar:** perfil criado em 2026-12-25 para a Supervisora. Marca provas e consulta o calendário, a estrutura, as turmas e os diários; não vê o cadastro de pessoas, a saúde nem o financeiro. Fora `academic.exam.manage`, a distribuição está **A VALIDAR**. MFA opcional, como na Direção.

**Pessoas (`people`):** derivado de [perfis.md §4](../requisitos/perfis.md). "Cadastro de pessoas" e "Vínculos familiares" → `person.view`/`person.manage`; sem `identity.view`, CPF e RG saem mascarados. Saúde: Direção e Administrador leem com justificativa obrigatória (nota 2); a Orientação edita e lê; toda leitura gera `view_sensitive`. O Administrador não edita saúde (`admin=False`), mas atribui e retira o perfil Orientação (`admin_delegates=True`, exceção da RN-IAM-006 no [ADR-0007](../adr/0007-autorizacao-rbac-abac.md)). O Professor vê só adaptações (nota 3); a visão "nome, foto e matrícula das suas turmas" (nota 1) entra no C2. Aluno e Responsável (P) entram com o portal. Anonimização: Administrador até existir o perfil de Encarregado (C7). `identity.view` e `health.view` são sensíveis; o MFA segue o perfil (na Direção, é opcional).

**Adaptações pedagógicas:** `people.accommodation.view` sem `people.person.view` (o professor) alcança só os alunos das turmas em que a pessoa leciona hoje; os demais respondem 404 (C9.3).

**Meus dados no portal (C8.1):** não há permissão de perfil para a família; valem a própria pessoa e o responsável legal do menor. A fila de alterações pedidas usa `people.person.manage`. Como o cadastro é único (RN-CAD-008), a fila não é separada por unidade. Sem `people.identity.view`, CPF e RG saem mascarados. **A VALIDAR** com o Product Owner.

**Relatórios (C7.2):** exportar exige a permissão de exportação do módulo **e** a da consulta, na mesma unidade. `enrollment.report.export` exporta a lista de alunos (Direção e Secretaria); `academic.report.export`, frequência e atas de notas (Direção, Supervisão e Secretaria); `finance.report.export`, inadimplência, parcelas e contas a pagar (Direção e Financeiro). A Direção não consulta parcelas e, por isso, não as exporta. As três são sensíveis. Distribuição **A VALIDAR**.

**Privacidade (`privacy`, C7.1):** `privacy.request.manage` atende os pedidos dos titulares; `privacy.consent.manage` publica termos e revoga consentimentos. Cabem ao perfil Encarregado de dados, que também consulta e anonimiza pessoas, e ao Administrador. Só valem com o perfil em todas as unidades (403 `unit_out_of_scope`). O relatório do titular traz dados de saúde. No portal não há permissão: valem o próprio titular e o responsável legal do menor. Distribuição **A VALIDAR (DPO)**.

**MFA obrigatório por perfil (RN-IAM-003):** Administrador, Secretaria, Financeiro, Orientação, Encarregado de dados e Suporte. Direção e Supervisão escolar seguem com MFA opcional, por decisão do Product Owner em 2026-12-26 ("por enquanto não"). Como os dois perfis têm permissões sensíveis, a revisão antes da produção é recomendada.

**Perfis personalizados:** a instituição pode criar perfis próprios com qualquer subconjunto das permissões ativas (RF-IAM-006). Os perfis padrão não são editáveis.

**Escopo por unidade (ABAC):** toda atribuição de perfil pode ser restrita a uma unidade (`RoleAssignment.unit_id`). Sem unidade, vale para todas as unidades da mantenedora.

## 2. Perfis da plataforma (Console)

São `Group` do Django no schema public e são atribuídos pelo superusuário. Toda sessão do Console exige MFA (`amr` contém `otp` ou `rec`).

| Permissão | Superadmin | Suporte | Financeiro |
|---|---|---|---|
| `platform.tenant.view` | ● | ● | ● |
| `platform.tenant.manage` | ● | — | — |
| `platform.plan.view` | ● | ● | ● |
| `platform.plan.manage` | ● | — | — |
| `platform.invoice.view` | ● | — | ● |
| `platform.invoice.manage` | ● | — | ● |
| `platform.audit.view` | ● | — | — |

O superusuário do Django (`is_superuser`) recebe todas as permissões da plataforma.

**Comunicação (`communication`, C3.1):** Direção e Secretaria redigem, publicam e acompanham comunicados, no escopo de unidade da atribuição: um comunicado só é visível a quem tem a permissão em todas as unidades do público, e o público "todas as unidades" exige escopo global. A Direção mantém os modelos de mensagem. A caixa de entrada (`/inbox/`) e as preferências (`/preferences/`) não exigem permissão: valem para o próprio usuário. Tudo exige o módulo `communication` contratado. Distribuição **A VALIDAR**.

**Contas a pagar (`finance`, C10.1):** `finance.payable.view` consulta contas e fornecedores e `finance.cashflow.view`, o fluxo de caixa (Direção e Financeiro); `finance.payable.manage` lança, altera, cancela, paga e estorna (Financeiro); `finance.payable.approve` decide as que passam do limite (Direção). Quem lançou não aprova, inclusive o Administrador. Distribuição **A VALIDAR**.

**Almoxarifado (`supplies`, C10.5):** `supplies.stock.manage` cadastra itens e locais, movimenta e atende requisições nas unidades do perfil (Secretaria); `supplies.stock.view` só consulta (também Direção e Financeiro); `supplies.request.create` pede material e vê apenas os próprios pedidos, sem o saldo. O cadastro de itens vale para a escola inteira. Exige o módulo `supplies` contratado. Distribuição **A VALIDAR** (Product Owner).

**Quadro de horários (`scheduling`, C10.4):** `scheduling.timetable.manage` cadastra os horários de aula, monta e publica (Direção e Secretaria, como na alocação de professores); `scheduling.timetable.view` consulta turmas, professores e salas nas unidades do perfil (também Supervisão e Orientação). O professor vê o próprio horário com `academic.diary.edit`. No portal, vale o vínculo vigente com o aluno. Distribuição **A VALIDAR** (Product Owner).

**Ocorrências (`pedagogical`, C10.2):** com `pedagogical.occurrence.register` só, a pessoa registra para os alunos que ensina hoje e vê apenas os próprios registros. `pedagogical.occurrence.manage` alcança as unidades do perfil: lê, comunica, arquiva, cancela, registra ciência presencial e mantém os tipos. No portal não há permissão: valem o responsável legal do menor e o aluno maior, sem restrição de acesso. Supervisão e Secretaria ficam sem acesso. Distribuição **A VALIDAR** (Product Owner).

**Inadimplência e régua (`finance`, C6.4):** `finance.delinquency.view` consulta quem está em atraso (perfis Direção e Financeiro); `finance.dunning.manage` configura a régua e envia lembretes (Financeiro). Na importação, `imports.balance.manage` traz saldos em aberto (Financeiro) e `imports.enrollment.manage` traz matrículas em vigor (só o Administrador, porque dispensa documentos e contrato, ADR-0050); a Secretaria importa só cadastros. Distribuição **A VALIDAR**.

**Gateway e portal (`finance`, C6.3):** `finance.gateway.manage` configura a conta e a chave do gateway (só Administrador). Emitir cobrança e conferir pagamento usam `finance.payment.manage`. No portal não há permissão: vale ser o responsável financeiro da matrícula e ainda ter acesso ao aluno.

**Descontos e pagamentos (`finance`, C6.2):** `finance.payment.manage` registra e estorna pagamentos; `finance.discount.grant` concede e encerra descontos (perfil Financeiro). `finance.discount.approve` decide os que passam do limite (perfil Direção) e dá acesso só à lista de descontos, sem as parcelas. Quem pediu não aprova, mesmo com as duas permissões, inclusive o Administrador. Distribuição **A VALIDAR**.

**Financeiro (`finance`, C6.1):** `finance.plan.manage` configura os planos; `finance.installment.manage` gera e cancela parcelas e muda vencimentos (perfil Financeiro); `finance.installment.view` consulta (Financeiro e Secretaria). O Administrador recebe todas, porque ninguém concede uma permissão que não tem (RN-IAM-006), embora a matriz de perfis o descreva só como leitor do financeiro. Distribuição **A VALIDAR**.

**Calendário de provas (`academic`):** `academic.exam.manage` marca, altera e publica. Cabe à Direção, à Supervisão e à Secretaria (decisão do Product Owner em 2026-12-25). Quem tem `academic.diary.view` ou `academic.diary.edit` consulta só as publicadas, nas unidades do perfil. No portal, vale o vínculo vigente com o aluno.

**Resultados (`academic`, C5.3):** `academic.result.manage` apura, publica e emite boletins e históricos; `academic.council.manage` registra o conselho de classe. Consultar o resultado exige `academic.diary.view`; reabrir um resultado publicado exige `academic.diary.override`. A recuperação final é lançada pelo professor alocado. Distribuição **A VALIDAR**.

**Avaliação (`academic`, C5.2):** `academic.grading.manage` configura os sistemas de avaliação. Notas e fechamento usam as permissões do diário: o professor alocado lança e fecha; só quem tem `academic.diary.override` reabre. O texto do parecer só aparece a quem escreve no diário; os demais veem que ele existe. Distribuição **A VALIDAR**.

**Acadêmico (`academic`, C5.1):** o professor escreve só nas turmas em que está alocado na data da aula e até o prazo da etapa; a permissão sozinha não basta. A Direção corrige em exceção, com justificativa auditada. Secretaria e Orientação consultam, sem ver o motivo das faltas justificadas. O Administrador tem as três permissões porque a RN-IAM-006 só deixa conceder o que se possui; sem alocação ele não lança, e corrigir exige a mesma justificativa da Direção. No portal, a autorização é o vínculo vigente com o aluno. Exige o módulo `academic` contratado. Distribuição **A VALIDAR**.

**Matrícula (`enrollment`, C10.3):** a lista de documentos pendentes usa `enrollment.enrollment.view`; a Orientação também consulta. Abrir ou conferir o documento segue exigindo `people.identity.view` e `people.person.manage`. Distribuição **A VALIDAR**.

**Matrícula (`enrollment`, C4.4):** as movimentações usam `enrollment.enrollment.manage`. Transferir entre unidades exige a permissão nas duas; turma lotada exige `enrollment.capacity.override` na unidade de destino. Orientação consulta. Distribuição **A VALIDAR**.

**Matrícula (`enrollment`, C4.3):** a fila de pré-matrículas e a campanha de rematrícula usam as permissões que já existem: `enrollment.enrollment.manage` para analisar, converter, recusar e abrir campanha. A página pública não tem sessão: exige protocolo e código e tem limite por IP. No portal, a autorização é o vínculo vigente de responsável financeiro, e não uma permissão. Distribuição **A VALIDAR**.

**Matrícula (`enrollment`, C4.2):** dispensar documento exigido e configurar exigências e modelo de contrato cabem à Direção; gerar, reenviar, cancelar e baixar o contrato seguem `enrollment.enrollment.manage`. O webhook não usa sessão: confere o token da URL e o HMAC do corpo. Distribuição **A VALIDAR**.

**Matrícula (`enrollment`, C4.1):** Direção e Secretaria registram, efetivam e cancelam matrículas pendentes nas unidades do escopo; Orientação consulta. Matricular acima da capacidade da turma exige `enrollment.capacity.override` (Direção) e justificativa (RN-MAT-001). Exige o módulo `enrollment` contratado. Distribuição **A VALIDAR**.

**Importação (`imports`, C3.3):** Administrador e Secretaria enviam planilhas, conferem o relatório, confirmam e cancelam lotes (T-180, T-181). Os lotes são do tenant, sem escopo por unidade, porque uma planilha pode trazer alunos de várias unidades. Exige o módulo `imports` contratado. Distribuição **A VALIDAR**.

**Turmas (`curriculum`, C2.2):** ² o Professor não recebe `curriculum.class.view`; vê apenas as turmas-disciplina em que tem alocação vigente, por `GET /api/v1/curriculum/my-sections/` (RN-ACA-006). Direção e Secretaria montam turmas e alocam professores; Orientação consulta. Distribuição **A VALIDAR**.

**Estrutura acadêmica (`curriculum`, C2.1):** a matriz de perfis não tem linha para cursos, matrizes, disciplinas e salas. Proposta **A VALIDAR**: Direção e Secretaria cadastram (HU-CAD-007 cita a Secretaria; a Direção, por ser gestão pedagógica); Professor e Orientação consultam a estrutura; Professor consulta as salas. Cursos, matrizes e disciplinas são catálogo do tenant; salas seguem o escopo por unidade.
