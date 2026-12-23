# Matrícula (C4)

Vínculo do aluno com unidade, período letivo e turma, com controle de vagas, documentos exigidos e contrato (HU-MAT-002, HU-MAT-003; RF-MAT-005, RF-MAT-006, RF-MAT-012; RN-MAT-001, RN-MAT-006, RN-MAT-008). Decisões: [ADR-0032](../adr/0032-vagas-e-ciclo-da-matricula.md) e [ADR-0033](../adr/0033-contrato-por-modelo-e-assinatura-assincrona.md). Modelo de dados: [enrollment.md](../dados/modulos/enrollment.md).

## 1. Entregas do C4 (proposta, a confirmar)

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C4.1** | App `enrollment`: matrícula na educação básica, vagas, responsável financeiro, efetivação com turmas-disciplina e evento `EnrollmentConfirmed`; telas | RF-MAT-005, RF-MAT-012, RN-MAT-001, RN-MAT-008 — **Em revisão** |
| **C4.2** | Documentos exigidos e conferência; contrato por modelo com `SignatureProvider`; bloqueio da efetivação. O adaptador real depende do sandbox | RF-MAT-006, RN-MAT-006 — **Em revisão** |
| C4.3 | Pré-matrícula online no portal e rematrícula com regras de bloqueio | RF-MAT-004, RF-MAT-007, RN-MAT-003, RN-MAT-004 |
| C4.4 | Movimentações (transferência, trancamento, cancelamento, reingresso); bolsas e descontos; spike do gateway (ADR-0017) | RF-MAT-009, RF-MAT-010, RF-MAT-011, RN-MAT-005 |

**Revisão da divisão (2026-12-23), a confirmar:** a C4.4 está grande e mistura assuntos. Recomenda-se deixar nela só as movimentações e levar bolsas, descontos e o spike do gateway para junto do Financeiro (C6): o modelo de dados coloca `DiscountGrant` no app `finance`, que ainda não existe.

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
