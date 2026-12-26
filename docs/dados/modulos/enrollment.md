# Módulo `enrollment` — Captação e matrícula

Schema: **tenant**. Implementados: `Enrollment` e `SectionEnrollment` (C4.1); `DocumentRequirement`, `EnrollmentDocumentCheck` e `Contract` (C4.2); `PreEnrollment`, `PreEnrollmentDocument` e `ReEnrollmentCampaign` (C4.3). Dicionário: [enrollment](../dicionario/enrollment.md). `EnrollmentMovement` (C4.4). Requisitos: RF-MAT-004 a 012, RN-MAT-001 a 008, RN-CAD-004.

## ER

```mermaid
erDiagram
    PRE_ENROLLMENT ||--o| ENROLLMENT : "converte em"
    PRE_ENROLLMENT ||--o{ PRE_ENROLLMENT_DOCUMENT : ""
    ENROLLMENT ||--o{ SECTION_ENROLLMENT : ""
    ENROLLMENT ||--o{ ENROLLMENT_MOVEMENT : histórico
    ENROLLMENT ||--o{ ENROLLMENT_DOCUMENT_CHECK : ""
    DOCUMENT_REQUIREMENT ||--o{ ENROLLMENT_DOCUMENT_CHECK : ""
    ENROLLMENT ||--o{ CONTRACT : ""

    PRE_ENROLLMENT { uuid id PK
        uuid unit_id FK
        uuid academic_period_id
        uuid level_id
        string student_name
        date student_birth_date
        string guardian_name
        string guardian_cpf
        string access_code_hash
        string status
        string protocol UK }
    PRE_ENROLLMENT_DOCUMENT { uuid id PK
        uuid pre_enrollment_id FK
        string kind
        string holder
        uuid document_id }
    RE_ENROLLMENT_CAMPAIGN { uuid id PK
        uuid unit_id
        uuid from_period_id
        uuid to_period_id
        date opens_on
        date closes_on
        timestamptz closed_at }
    ENROLLMENT { uuid id PK
        uuid student_id
        uuid unit_id FK
        uuid academic_period_id
        uuid program_id
        uuid curriculum_id
        uuid level_id
        uuid class_group_id "escola"
        uuid financial_guardian_id
        uuid payment_plan_id
        uuid payment_plan_id
        string kind
        string status
        timestamptz confirmed_at }
    SECTION_ENROLLMENT { uuid id PK
        uuid enrollment_id FK
        uuid section_id
        string status
        date start_date
        date end_date }
    ENROLLMENT_MOVEMENT { uuid id PK
        uuid enrollment_id FK
        string kind
        string status
        date effective_date
        text reason
        uuid class_group_id
        uuid to_class_group_id
        string destination_school
        uuid document_id }
    CONTRACT { uuid id PK
        uuid enrollment_id FK
        uuid template_id
        uuid document_id
        string provider
        string external_id
        string status
        timestamptz signed_at }
```

## Entidades

| Entidade | Finalidade | Constraints e índices principais |
|---|---|---|
| `PreEnrollment` | Pré-matrícula online com dados do candidato e documentos (RF-MAT-004) | `protocol` único; status `draft`, `submitted`, `rejected`, `converted`. Colunas tipadas no lugar do JSON previsto; expurgo por tarefa diária |
| `PreEnrollmentDocument` | Arquivo enviado com a pré-matrícula | Na conversão, o documento passa para a pessoa |
| `ReEnrollmentCampaign` | Janela de rematrícula de uma unidade, do período atual para o próximo (RF-MAT-007) | Uma em aberto por unidade e período de origem |
| `Enrollment` | Vínculo do aluno com período, unidade e nível/curso | Única ativa por aluno + nível + programa + período (RN-MAT-008), parcial em `status in (pending, active, locked)`; índices `(unit, academic_period_id, status)`, `(student_id)`; `class_group_id` obrigatório quando nível básico (validado no service) |
| `SectionEnrollment` | Aluno em turma-disciplina; base do diário e das notas | Única por (`enrollment`, `section_id`) ativa; índice `(section_id, status)` |
| `EnrollmentMovement` | Transferência, trancamento, cancelamento, reingresso (RF-MAT-009/010) | Sem edição; status `scheduled`, `applied`, `withdrawn`; uma agendada por matrícula; publica eventos ao ser aplicada (RN-MAT-005). Colunas tipadas no lugar do JSON previsto |
| `DocumentRequirement` | Documentos exigidos por titular e curso (nulo = todos) | Única por (`kind`, `holder`, `program_id`) em vigor; desativada, nunca excluída |
| `EnrollmentDocumentCheck` | Conferência de documento para a matrícula | Status `verified`, `waived` (dispensa exige justificativa — RN-MAT-006). Sem linha enquanto pendente: a situação vem de `people.PersonDocument` |
| `Contract` | Contrato gerado e enviado para assinatura (RF-MAT-006) | `(provider, external_id)` único quando preenchido; um contrato vigente por matrícula; status `queued`, `sent`, `signed`, `refused`, `expired`, `failed`, `cancelled` |

## Justificativas

- `payment_plan_id` (`finance.PaymentPlan`) guarda a escolha da família; vazio, vale o plano principal da série (ADR-0047).
- `financial_guardian_id` (`people.Person`) fica **na matrícula**, não no aluno: o responsável financeiro pode mudar entre anos (RN-CAD-004).
- `payment_plan_id` registra o plano vigente na data da matrícula (RN-FIN-001); o Financeiro gera parcelas a partir do evento `EnrollmentConfirmed`.
- Vagas (RN-MAT-001) são verificadas com `SELECT ... FOR UPDATE` na turma (`curriculum.interfaces.lock_class_group_capacity`), contando matrículas ativas.
- Contrato assinado em papel (contingência do provedor, ADR-0018) usa `provider = "manual"`, `external_id` vazio e o arquivo digitalizado como versão 2 de `document_id`; a transição para `signed` exige o anexo e é auditada.
- Bolsas e descontos concedidos na matrícula (RF-MAT-011) são registrados no Financeiro (`DiscountGrant`), referenciando `enrollment_id`.
- Rematrícula é uma nova `Enrollment` (`kind=re_enrollment`) no período seguinte, preservando o histórico.
- Leads/CRM e processo seletivo ficam em apps próprios no R2 (`crm`, `admissions`).
