# Matrícula (C4)

Vínculo do aluno com unidade, período letivo e turma, com controle de vagas, documentos exigidos, contrato, pré-matrícula online e rematrícula (HU-MAT-001 a HU-MAT-004; RF-MAT-004 a RF-MAT-007, RF-MAT-012; RN-MAT-001, RN-MAT-003, RN-MAT-004, RN-MAT-006, RN-MAT-008). Decisões: [ADR-0032](../adr/0032-vagas-e-ciclo-da-matricula.md), [ADR-0033](../adr/0033-contrato-por-modelo-e-assinatura-assincrona.md) e [ADR-0034](../adr/0034-pre-matricula-publica-e-rematricula-por-campanha.md). Modelo de dados: [enrollment.md](../dados/modulos/enrollment.md).

## 1. Entregas do C4 (divisão aprovada em 2026-12-24)

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C4.1** | App `enrollment`: matrícula na educação básica, vagas, responsável financeiro, efetivação com turmas-disciplina e evento `EnrollmentConfirmed`; telas | RF-MAT-005, RF-MAT-012, RN-MAT-001, RN-MAT-008 — **Aprovado** |
| **C4.2** | Documentos exigidos e conferência; contrato por modelo com `SignatureProvider`; bloqueio da efetivação. O adaptador real depende do sandbox | RF-MAT-006, RN-MAT-006 — **Aprovado** |
| **C4.3** | Pré-matrícula online em página pública e rematrícula por campanha no portal | RF-MAT-004, RF-MAT-007, RN-MAT-003, RN-MAT-004 — **Em revisão** |
| C4.4 | Movimentações (transferência, trancamento, cancelamento, reingresso) | RF-MAT-009, RF-MAT-010, RN-MAT-005 |

Bolsas e descontos (RF-MAT-011) e o spike do gateway (ADR-0017) passaram para junto do Financeiro (C6), onde fica o app `finance`.

## 2. Fluxo da matrícula

```mermaid
stateDiagram-v2
    [*] --> pending: registrar (vaga reservada)
    pending --> active: efetivar (documentos e contrato em dia)
    pending --> cancelled: cancelar com motivo
    active --> [*]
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
| Cancelamento | Só da pendente, com motivo; matrícula ativa sai por movimentação (C4.4). |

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
- Quem assina é o responsável financeiro, com o nome civil; a assinatura eletrônica exige e-mail no cadastro.
- `failed` aparece no painel de início, em "O que precisa da sua atenção".

### Ativar a assinatura eletrônica

Em desenvolvimento: `manage.py configure_signature --schema <schema> --provider fake`. A tela mostra "Simular assinatura" só com esse provedor. Em produção ainda não há provedor disponível; use o contrato em papel.

## 4. API (`/api/v1/enrollment/`, módulo `enrollment`)

| Rota | Permissão | Uso |
|---|---|---|
| `GET/POST enrollments/` | view / manage | Lista com filtros (`unit_id`, `academic_period_id`, `class_group_id`, `status`, `q`) e registro |
| `GET enrollments/{id}/` | view | Detalhe |
| `POST enrollments/{id}/confirm/` · `cancel/` | manage | Efetivar · cancelar com `reason` |
| `GET enrollments/{id}/requirements/` | view | Documentos, contrato e pendências |
| `POST/DELETE enrollments/{id}/requirements/{rid}/waiver/` | `enrollment.document.waive` | Dispensar com justificativa · desfazer |
| `POST enrollments/{id}/contract/` | manage | Gerar contrato (eletrônico ou papel) |
| `POST contracts/{id}/sign-on-paper/` · `resend/` · `cancel/` · `download/` | manage | Registrar papel · reenviar · cancelar · abrir PDF |
| `GET/POST document-requirements/`, `DELETE document-requirements/{id}/` | `enrollment.settings.manage` | Documentos exigidos |
| `GET/POST contract-template/` | `enrollment.settings.manage` | Modelo em uso · publicar versão |
| `POST /api/v1/webhooks/{provider}/{token}/` | token da URL e HMAC | Aviso do provedor |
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
- Rematrícula: não há lembretes às famílias, edição de dados cadastrais no portal (RF-POR-006), escolha de plano de pagamento, primeira parcela, nem o número de famílias que acessaram a campanha.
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
    API-->>R: série proposta, turmas com vaga, bloqueios
    R->>API: pedir (turma escolhida)
    API->>API: Enrollment re_enrollment pendente, vaga reservada
    API-->>R: documentos que faltam e contrato
    R->>API: enviar documentos
    S->>API: conferir e efetivar
```

| Regra | Comportamento |
|---|---|
| Quem pede | Responsável financeiro vigente, ou o próprio aluno adulto. |
| Série | Mesmo curso, sequência seguinte. É uma proposta: o resultado final só existe a partir do C5. |
| Contrato | Gerado na hora se houver modelo, provedor de assinatura e e-mail; senão, pela Secretaria. |
| RN-MAT-003 | `enrollment.block_re_enrollment_with_debt` (desligado) só tem efeito com o módulo financeiro (C6). |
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
