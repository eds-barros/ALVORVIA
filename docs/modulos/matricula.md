# Matrícula (C4)

Vínculo do aluno com unidade, período letivo e turma, com controle de vagas (HU-MAT-002; RF-MAT-005, RF-MAT-012; RN-MAT-001, RN-MAT-008). Decisão: [ADR-0032](../adr/0032-vagas-e-ciclo-da-matricula.md). Modelo de dados: [enrollment.md](../dados/modulos/enrollment.md).

## 1. Entregas do C4 (proposta, a confirmar)

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C4.1** | App `enrollment`: matrícula na educação básica, vagas, responsável financeiro, efetivação com turmas-disciplina e evento `EnrollmentConfirmed`; telas | RF-MAT-005, RF-MAT-012, RN-MAT-001, RN-MAT-008 — **Em revisão** |
| C4.2 | Documentos exigidos e conferência; contrato por modelo com `SignatureProvider` (fake e adaptador real); bloqueio da efetivação (RN-MAT-006) | RF-MAT-006, RN-MAT-006 |
| C4.3 | Pré-matrícula online no portal e rematrícula com regras de bloqueio | RF-MAT-004, RF-MAT-007, RN-MAT-003, RN-MAT-004 |
| C4.4 | Movimentações (transferência, trancamento, cancelamento, reingresso); bolsas e descontos; spike do gateway (ADR-0017) | RF-MAT-009, RF-MAT-010, RF-MAT-011, RN-MAT-005 |

## 2. Fluxo da C4.1

```mermaid
stateDiagram-v2
    [*] --> pending: registrar (vaga reservada)
    pending --> active: efetivar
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
| RN-CAD-003 | Cadastro incompleto (menor sem responsável legal) bloqueia (`422 student_incomplete`). |
| RN-CAD-004 | Responsável financeiro: responsável com vínculo vigente na data de início, ou o próprio aluno maior. O padrão é o vínculo marcado como financeiro. |
| Período ou turma encerrados | `422 period_closed` / `class_group_closed`. |
| Ensino superior | Ainda não aceito (`422 higher_education_not_supported`); matrícula por disciplina é R2 (RF-MAT-008). |
| Cancelamento | Só da pendente, com motivo; matrícula ativa sai por movimentação (C4.4). |

## 4. API (`/api/v1/enrollment/`, módulo `enrollment`)

| Rota | Permissão | Uso |
|---|---|---|
| `GET/POST enrollments/` | view / manage | Lista com filtros (`unit_id`, `academic_period_id`, `class_group_id`, `status`, `q`) e registro |
| `GET enrollments/{id}/` | view | Detalhe |
| `POST enrollments/{id}/confirm/` · `cancel/` | manage | Efetivar · cancelar com `reason` |
| `GET class-groups/?unit_id&academic_period_id` | view | Turmas com capacidade, ocupadas e livres |
| `GET students/?q=` | manage | Busca de alunos nas unidades do ator |
| `GET students/{id}/guardians/` | manage | Opções de responsável financeiro |

Todas as listas respeitam o escopo por unidade do perfil.

## 5. Telas

- `/app/matriculas`: lista com filtros de aluno, unidade e situação.
- `/app/matriculas/nova`: aluno → turma (com ocupação) → responsável financeiro; justificativa quando a turma está lotada e o perfil permite.
- `/app/matriculas/{id}`: dados, efetivar e cancelar.
- Painel de início: matrículas pendentes entram em "O que precisa da sua atenção".

## 6. Permissões (A VALIDAR)

| Permissão | Perfis |
|---|---|
| `enrollment.enrollment.view` | Administrador, Direção, Secretaria, Orientação |
| `enrollment.enrollment.manage` | Administrador, Direção, Secretaria |
| `enrollment.capacity.override` | Administrador, Direção |
