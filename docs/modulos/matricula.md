# Matrícula (C4)

Vínculo do aluno com unidade, período letivo e turma, com controle de vagas, documentos exigidos, contrato, pré-matrícula online e rematrícula (HU-MAT-001 a HU-MAT-005; RF-MAT-004 a RF-MAT-007, RF-MAT-009, RF-MAT-010, RF-MAT-012; RN-MAT-001, RN-MAT-003, RN-MAT-004, RN-MAT-006, RN-MAT-008). Decisões: [ADR-0032](../adr/0032-vagas-e-ciclo-da-matricula.md), [ADR-0033](../adr/0033-contrato-por-modelo-e-assinatura-assincrona.md), [ADR-0034](../adr/0034-pre-matricula-publica-e-rematricula-por-campanha.md) e [ADR-0035](../adr/0035-movimentacoes-da-matricula.md). Modelo de dados: [enrollment.md](../dados/modulos/enrollment.md).

## 1. Entregas do C4 (divisão aprovada em 2026-12-24)

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C4.1** | App `enrollment`: matrícula na educação básica, vagas, responsável financeiro, efetivação com turmas-disciplina e evento `EnrollmentConfirmed`; telas | RF-MAT-005, RF-MAT-012, RN-MAT-001, RN-MAT-008 — **Aprovado** |
| **C4.2** | Documentos exigidos e conferência; contrato por modelo com `SignatureProvider`; bloqueio da efetivação. O adaptador real depende do sandbox | RF-MAT-006, RN-MAT-006 — **Aprovado** |
| **C4.3** | Pré-matrícula online em página pública e rematrícula por campanha no portal | RF-MAT-004, RF-MAT-007, RN-MAT-003, RN-MAT-004 — **Aprovado** |
| **C4.4** | Movimentações (transferência, trancamento, cancelamento, reingresso) e declaração de transferência | RF-MAT-009, RF-MAT-010, RN-MAT-005 — **Aprovado** |

Bolsas e descontos (RF-MAT-011) e o spike do gateway (ADR-0017) passaram para junto do Financeiro (C6), onde fica o app `finance`.

## 2. Fluxo da matrícula

```mermaid
stateDiagram-v2
    [*] --> pending: registrar (vaga reservada)
    pending --> active: efetivar (documentos e contrato em dia)
    pending --> cancelled: cancelar com motivo
    active --> [*]: movimentações (seção 11)
    note right of active
        aluno ativo
        turmas-disciplina criadas
        EnrollmentConfirmed no outbox
    end note
```

```mermaid
sequenceDiagram
    participant S as Secretaria
    participant API as enrollment
    participant C as curriculum
    participant P as people
    S->>API: POST /enrollment/enrollments/
    API->>P: aluno completo? responsável válido?
    API->>C: lock_class_group (FOR UPDATE)
    API-->>S: 201 pendente (ou 409 turma lotada / duplicada)
    S->>API: POST /enrollments/{id}/confirm/
    API->>C: turmas-disciplina da turma
    API->>P: aluno → ativo
    API-->>S: 200 ativa + evento EnrollmentConfirmed
```

## 3. Regras

| Regra | Comportamento |
|---|---|
| RN-MAT-001 | Ocupam vaga as matrículas pendentes, ativas e trancadas. Turma lotada devolve `409 class_group_full`; com `enrollment.capacity.override` a matrícula entra com justificativa obrigatória e marca de vaga excedente. |
| RN-MAT-008 | Uma matrícula vigente por aluno, curso, série, período e unidade (`409 enrollment_duplicate`). |
| RN-MAT-006 | Efetivar com pendência devolve `409 enrollment_requirements_pending`, com a lista do que falta. Os parâmetros `enrollment.require_documents` e `enrollment.require_contract` (ligados por padrão) desligam cada exigência por instituição ou unidade. |
| RN-CAD-003 | Cadastro incompleto (menor sem responsável legal) bloqueia (`422 student_incomplete`). |
| RN-CAD-004 | Responsável financeiro: responsável com vínculo vigente na data de início, ou o próprio aluno maior. O padrão é o vínculo marcado como financeiro. |
| Período ou turma encerrados | `422 period_closed` / `class_group_closed`. |
| Ensino superior | Ainda não aceito (`422 higher_education_not_supported`); matrícula por disciplina é R2 (RF-MAT-008). |
| Cancelamento | Só da pendente, com motivo; matrícula ativa sai por movimentação (seção 11). |

A efetivação confere de novo o cadastro do aluno e o responsável financeiro.

### Documentos exigidos

- A Direção define tipo, titular (aluno ou responsável financeiro) e curso (ou todos). Laudo médico, decisão judicial e "outro" não podem ser exigidos.
- Só vale documento **conferido e dentro da validade** no cadastro da pessoa.
- A dispensa exige justificativa, é auditada e pode ser desfeita enquanto a matrícula está pendente.
- Quando o aluno adulto responde por si, o mesmo documento é pedido uma vez só.

### Contrato

```mermaid
stateDiagram-v2
    [*] --> queued: enviar para assinatura
    [*] --> sent: gerar para assinar em papel
    queued --> sent: aceito pelo provedor
    queued --> failed: 5 falhas
    failed --> queued: reenviar
    sent --> signed: assinado (ou papel digitalizado)
    sent --> refused
    sent --> expired
    queued --> cancelled
    sent --> cancelled
    failed --> cancelled
    signed --> cancelled: só com matrícula pendente
```

- Existe no máximo um contrato vigente por matrícula. Recusado, expirado ou cancelado permite gerar outro.
- Cancelar a matrícula cancela o contrato, também no provedor.
- Prazo para assinar: parâmetro `enrollment.contract_sign_days` (15 dias).
- Quem assina é o responsável financeiro, com o nome civil; a assinatura eletrônica exige e-mail no cadastro. O e-mail de **Contatos e endereços** tem prioridade sobre o de **Dados pessoais**, e a tela mostra o destino antes do envio. Contrato já enviado não muda de destinatário: cancela-se e gera-se outro.
- `failed` aparece no painel de início, em "O que precisa da sua atenção".
- Com o Financeiro contratado, o modelo pode citar o plano de pagamento: `plano_nome`, `plano_valor_total`, `plano_parcelas` e `plano_vencimentos`. Sem plano para a série, o contrato não é gerado. O contrato que cita o plano trava as condições dele (C8.2).

### Ativar a assinatura eletrônica

Em desenvolvimento: `manage.py configure_signature --schema <schema> --provider fake`. A tela mostra "Simular assinatura" só com esse provedor.

Com a ZapSign, no ambiente de testes: ver [zapsign.md](../arquitetura/integracoes/zapsign.md#4-configurar). A produção segue bloqueada até o fim da homologação; use o contrato em papel.

## 4. API (`/api/v1/enrollment/`, módulo `enrollment`)

| Rota | Permissão | Uso |
|---|---|---|
| `GET/POST enrollments/` | view / manage | Lista em páginas, com filtros (`unit_id`, `academic_period_id`, `class_group_id`, `status`, `q`) e registro |
| `GET enrollments/summary/` | view | Pendentes de efetivação, contratos com falha no envio, alunos e turmas ativos, para o painel de início |
| `GET enrollments/{id}/` | view | Detalhe |
| `POST enrollments/{id}/confirm/` · `cancel/` | manage | Efetivar · cancelar com `reason` |
| `GET enrollments/{id}/requirements/` | view | Documentos, contrato e pendências |
| `POST/DELETE enrollments/{id}/requirements/{rid}/waiver/` | `enrollment.document.waive` | Dispensar com justificativa · desfazer |
| `POST enrollments/{id}/contract/` | manage | Gerar contrato (eletrônico ou papel) |
| `POST contracts/{id}/sign-on-paper/` · `resend/` · `cancel/` · `download/` | manage | Registrar papel · reenviar · cancelar · abrir PDF |
| `GET/POST document-requirements/`, `DELETE document-requirements/{id}/` | `enrollment.settings.manage` | Documentos exigidos |
| `GET/POST contract-template/` | `enrollment.settings.manage` | Modelo em uso · publicar versão |
| `POST /api/v1/webhooks/{provider}/{token}/` | token da URL e segredo do provedor | Aviso do provedor |
| `GET class-groups/?unit_id&academic_period_id` | view | Turmas com capacidade, ocupadas e livres |
| `GET students/?q=` | manage | Busca de alunos nas unidades do ator |
| `GET students/{id}/guardians/` | manage | Opções de responsável financeiro |

Todas as listas respeitam o escopo por unidade do perfil.

## 5. Telas

- `/app/matriculas`: lista com filtros de aluno, unidade e situação.
- `/app/matriculas/nova`: aluno → turma (com ocupação) → responsável financeiro; justificativa quando a turma está lotada e o perfil permite.
- `/app/matriculas/{id}`: dados, documentos exigidos, contrato, efetivar e cancelar. O botão de efetivar fica desabilitado enquanto houver pendência, com a lista do que falta.
- `/app/matriculas/configuracao`: documentos exigidos e modelo de contrato.
- Painel de início: matrículas pendentes entram em "O que precisa da sua atenção".

## 6. Permissões (A VALIDAR)

| Permissão | Perfis |
|---|---|
| `enrollment.enrollment.view` | Administrador, Direção, Secretaria, Orientação |
| `enrollment.enrollment.manage` | Administrador, Direção, Secretaria |
| `enrollment.capacity.override` | Administrador, Direção |
| `enrollment.document.waive` | Administrador, Direção |
| `enrollment.settings.manage` | Administrador, Direção |

## 7. Limitações conhecidas

- Turma-disciplina criada depois da efetivação não recebe os alunos já matriculados.
- A capacidade da turma pode ser reduzida abaixo da ocupação.
- Matrículas pendentes não expiram sozinhas.
- Não há adaptador real de assinatura eletrônica.
- Rematrícula: não há lembretes às famílias, pagamento da primeira parcela no ato, nem o número de famílias que acessaram a campanha.
- Para trocar o plano depois do pedido, a Secretaria cancela a matrícula pendente e a família pede de novo. Pelo backoffice, vale sempre o plano principal.
- Pré-matrícula: quem perde o código de acesso precisa enviar outro pedido.

## 8. Pré-matrícula online (C4.3)

Página pública `/pre-matricula`, no host da escola. Só aparecem as unidades com `enrollment.online_pre_enrollment` ligado e as séries com turma em período não encerrado.

```mermaid
stateDiagram-v2
    [*] --> draft: dados do aluno e do responsável
    draft --> submitted: documentos anexados e envio
    submitted --> converted: Secretaria converte
    submitted --> rejected: Secretaria recusa com motivo
    draft --> [*]: expurgo após 7 dias
    converted --> [*]: expurgo após 90 dias
    rejected --> [*]: expurgo após 90 dias
```

| Regra | Comportamento |
|---|---|
| Acesso | Protocolo (8 caracteres) e código (12), mostrados uma vez. Só o hash do código é guardado; os dois vão no corpo, nunca na URL. |
| Privacidade | Não informa se a pessoa já existe nem as vagas restantes. O motivo da recusa é interno. Na fila, o CPF sai mascarado sem `people.identity.view`. |
| Abuso | 30 requisições por minuto por IP (`public_form`). |
| Vaga | Não é reservada antes da conversão. |
| Documentos | Os mesmos exigidos na matrícula; sem eles, o pedido não é enviado. |
| Conversão | Tudo ou nada: cria ou reaproveita as pessoas, vincula o responsável financeiro, move os documentos (como "aguardando conferência") e cria a matrícula pendente. |
| Cadastro parecido | Mesmo CPF, ou mesmo nome e nascimento: `409 pre_enrollment_matches` até a Secretaria confirmar. O registro existente não é alterado. |

A Secretaria é avisada pelo painel de início ("O que precisa da sua atenção"); não há envio de e-mail.

## 9. Rematrícula (C4.3)

```mermaid
sequenceDiagram
    participant S as Secretaria
    participant R as Responsável (portal)
    participant API as enrollment
    S->>API: abrir campanha (unidade, períodos, prazo)
    R->>API: GET portal/re-enrollments/
    API-->>R: série proposta, turmas com vaga, planos, bloqueios
    R->>API: pedir (turma e plano escolhidos)
    API->>API: Enrollment re_enrollment pendente, vaga reservada
    API-->>R: documentos que faltam e contrato
    R->>API: enviar documentos
    S->>API: conferir e efetivar
```

| Regra | Comportamento |
|---|---|
| Quem pede | Responsável financeiro vigente, ou o próprio aluno adulto. |
| Série | Mesmo curso, sequência seguinte. É uma proposta: o resultado final só existe a partir do C5. |
| Plano de pagamento (C8.2) | A família vê o plano principal e as opções da série, com parcelas e vencimentos, e escolhe um. Com um só plano, vê os valores. Sem o Financeiro ou sem plano, o pedido segue sem essa etapa. Decisão: [ADR-0047](../adr/0047-plano-principal-e-opcoes-escolhidas-na-rematricula.md). |
| Condições alteradas | Se o plano mudar com a tela aberta, o pedido é recusado (`409 payment_plan_changed`), e a tela mostra os valores novos. |
| Contrato | Gerado na hora se houver modelo, provedor de assinatura e e-mail; senão, pela Secretaria. |
| RN-MAT-003 | `enrollment.block_re_enrollment_with_debt` (desligado) bloqueia o aluno com parcela vencida em aberto. Exige o módulo financeiro contratado; efetivo desde a C6.2. |
| RN-MAT-004 | Débito não restringe documentos nem notas em nenhum ponto deste módulo. |
| Campanha | Uma em aberto por unidade e período de origem. Encerrada, não reabre; crie outra. |
| Secretaria | Pode rematricular direto; a matrícula é marcada como rematrícula automaticamente. |

## 10. API e telas da C4.3

| Rota (`/api/v1/enrollment/`) | Acesso |
|---|---|
| `GET public/offer/` · `POST public/pre-enrollments/`, `lookup/`, `documents/`, `submit/` | Público, com limite por IP |
| `GET pre-enrollments/`, `{id}/` · `POST {id}/reject/`, `convert/`, `documents/{id}/download/` | `enrollment.enrollment.manage` |
| `re-enrollment-campaigns/`, `{id}/`, `{id}/close/` | `enrollment.enrollment.view` para consultar; `manage` para alterar |
| `portal/re-enrollments/`, `{id}/documents/{rid}/`, `{id}/contract/` | Sessão e vínculo de responsável financeiro |

Telas: `/pre-matricula`, `/app/matriculas/pre-matriculas`, `/app/matriculas/pre-matriculas/{id}`, `/app/matriculas/rematricula`, `/app/matriculas/rematricula/{id}` e `/portal/rematricula`.

## 11. Movimentações (C4.4)

| Tipo | De | Para | Turmas-disciplina | Vaga | Aluno |
|---|---|---|---|---|---|
| Transferência interna | ativa | ativa | sai das atuais, entra nas novas | muda de turma | ativo |
| Trancamento | ativa | trancada | sai | continua reservada | inativo |
| Reingresso | trancada | ativa | entra de novo na mesma turma | a mesma | ativo |
| Transferência externa | ativa ou trancada | transferida | sai | liberada | transferido |
| Cancelamento | ativa ou trancada | cancelada | sai | liberada | inativo |

O aluno com outra matrícula ativa continua ativo.

```mermaid
sequenceDiagram
    participant S as Secretaria
    participant API as enrollment
    participant T as Tarefa (a cada hora)
    participant O as Outbox
    S->>API: POST enrollments/{id}/movements/ (tipo, data, motivo)
    alt data até hoje
        API->>API: aplica os efeitos
        API->>O: evento com a data de efetivação
        API-->>S: 201 applied
    else data futura (só saídas)
        API-->>S: 201 scheduled
        T->>API: a data chegou
        API->>O: evento
    end
```

| Regra | Comportamento |
|---|---|
| Data | Da última movimentação (ou da efetivação) até o fim do período. Futura só para saídas (`422`). |
| Agendada | Uma por matrícula (`409 movement_scheduled`); pode ser desfeita até ser aplicada. |
| Destino interno | Mesma série e curso (`transfer_other_level`), período simultâneo (`transfer_other_period`), com vaga ou `enrollment.capacity.override` e justificativa. |
| Outra unidade | Exige `enrollment.enrollment.manage` nas duas. A unidade principal do aluno acompanha a mudança. |
| Outra matrícula vigente | A tela avisa (ex.: rematrícula já pedida); nada é cancelado sozinho. |
| Contrato | O assinado é preservado; o que está em andamento é cancelado nas saídas definitivas. |
| Financeiro | Recebe os eventos e ajusta as parcelas conforme o plano de pagamento (RN-MAT-005): ver [financeiro.md](financeiro.md). |
| Declaração | PDF factual da transferência externa, gerado na primeira abertura e guardado nos documentos do aluno. Não depende de débito (RN-MAT-004). |

| Rota (`/api/v1/enrollment/`) | Permissão |
|---|---|
| `GET/POST enrollments/{id}/movements/` | view / manage |
| `GET enrollments/{id}/transfer-options/` | manage |
| `GET movements/?kind&status&unit_id` | view |
| `POST movements/{id}/withdraw/` · `statement/` | manage |

Telas: **Registrar movimentação** e histórico em `/app/matriculas/{id}`; lista em `/app/matriculas/movimentacoes` (T-125).

Limitações: o histórico escolar é do C5; não há pedido de movimentação pelo portal nem aviso à família; aulas e notas lançadas depois de uma data retroativa serão tratadas no C5.

## 12. Documentos pendentes (C10.3)

Tela `/app/matriculas/documentos`, no menu **Secretaria > Documentos**. Decisão: [ADR-0055](../adr/0055-pendencias-de-documentos-pelo-cadastro-de-hoje.md).

| Regra | Comportamento |
|---|---|
| Quem entra | Matrículas pendentes e ativas de períodos não encerrados, nas unidades do perfil. |
| O que conta | Exigência em vigor sem documento conferido e válido no cadastro, e sem dispensa naquela matrícula. |
| Situações | Aguardando conferência, não entregue, rejeitado e vencido. |
| Ordem | Primeiro as pendentes de efetivação; depois, por nome. |
| Totais | Documentos distintos nas quatro situações. Seguem os filtros, menos o de situação. |
| Efeito | Nenhum sobre a matrícula ativa. "Impede efetivar" aparece só na pendente, se a unidade exigir documentos. |

`GET /api/v1/enrollment/pending-documents/`, permissão `enrollment.enrollment.view`. Filtros: `unit_id`, `q`, `kind`, `situation` e `status`. A resposta tem páginas, `totals` e `kinds`.

O Início mostra os documentos a conferir para quem altera cadastros e vê documentos de identificação.

Limitações: não avisa a família, não exporta a lista e não mostra o que está perto de vencer. O aviso automático depende da rotina de notificações (DT-21).
