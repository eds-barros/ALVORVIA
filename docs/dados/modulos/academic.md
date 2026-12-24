# Módulo `academic` — Diário, avaliação e resultados

Schema: **tenant**. Implementado até a C5.3 (ver o [dicionário](../dicionario/academic.md)). Requisitos: RF-ACA-001 a 010, RF-ACA-018, RN-ACA-001 a 010. Decisão: [ADR-0014](../../adr/0014-modelo-academico-unificado.md), [ADR-0036](../../adr/0036-diario-por-turma-disciplina-e-frequencia-em-horas-aula.md), [ADR-0037](../../adr/0037-sistemas-de-avaliacao-e-fechamento-de-etapa.md) e [ADR-0038](../../adr/0038-apuracao-do-resultado-final-conselho-e-documentos-escolares.md).

## ER

```mermaid
erDiagram
    GRADING_SCHEME ||--o{ GRADING_SCHEME_STAGE : "pesos por etapa"
    GRADING_SCHEME ||--o{ CONCEPT_SCALE_ITEM : "conceitos"
    GRADING_SCHEME ||--o{ GRADING_SCHEME_ASSIGNMENT : "aplicado a"
    LESSON ||--o{ ATTENDANCE : ""
    ASSESSMENT ||--o{ SCORE : ""
    GRADING_SCHEME ||--o{ DIARY_CLOSURE : "usado em"
    STAGE_RESULT
    CLASS_RESULT ||--o{ ENROLLMENT_RESULT : "alunos"
    ENROLLMENT_RESULT ||--o{ FINAL_RESULT : "disciplinas"
    GRADING_SCHEME ||--o{ FINAL_RESULT : "aplicado em"
    CLASS_RESULT ||--o| CLASS_COUNCIL : ""
    CLASS_COUNCIL ||--o{ COUNCIL_DECISION : ""
    PRIOR_STUDY

    GRADING_SCHEME { uuid id PK
        string name
        string kind
        decimal max_value
        int decimal_places
        string rounding
        decimal passing_grade
        decimal final_passing_grade
        string stage_formula
        string final_formula
        string recovery_policy
        string final_recovery_policy
        decimal final_recovery_passing_grade
        bool is_active }
    GRADING_SCHEME_ASSIGNMENT { uuid id PK
        uuid scheme_id FK
        string kind
        uuid curriculum_id
        uuid level_id }
    LESSON { uuid id PK
        uuid section_id
        uuid unit_id
        uuid academic_period_id
        date date
        decimal class_hours
        text plan
        text content
        uuid teacher_id
        datetime attendance_taken_at }
    ATTENDANCE_ALERT { uuid id PK
        uuid enrollment_id
        uuid student_id
        int threshold_pct
        decimal absent_hours
        decimal limit_hours }
    ATTENDANCE { uuid id PK
        uuid lesson_id FK
        uuid section_enrollment_id
        string status
        decimal absent_hours
        string justification }
    ASSESSMENT { uuid id PK
        uuid section_id
        uuid grading_period_id
        string name
        string kind
        decimal weight
        decimal max_score
        date date }
    EXAM { uuid id PK
        uuid section_id
        uuid class_group_id
        uuid unit_id
        string name
        date date
        time start_time
        text content
        bool is_published }
    SCORE { uuid id PK
        uuid assessment_id FK
        uuid section_enrollment_id
        decimal value
        bool is_exempt }
    STAGE_RESULT { uuid id PK
        uuid section_enrollment_id
        uuid grading_period_id
        decimal average
        decimal recovery_score
        decimal final_average
        string concept
        text report
        decimal given_hours
        decimal absent_hours
        datetime closed_at }
    DIARY_CLOSURE { uuid id PK
        uuid section_id
        uuid grading_period_id
        string status
        uuid scheme_id FK
        datetime closed_at
        datetime reopened_at
        string reopen_reason }
    FINAL_RESULT { uuid id PK
        uuid result_id FK
        uuid component_id
        uuid scheme_id FK
        decimal year_average
        decimal exam_score
        decimal final_average
        string concept
        string status }
    CLASS_RESULT { uuid id PK
        uuid class_group_id UK
        string status
        datetime published_at
        string reopen_reason }
    ENROLLMENT_RESULT { uuid id PK
        uuid class_result_id FK
        uuid enrollment_id UK
        string base_status
        string status
        string notified_status
        decimal attendance_pct }
    CLASS_COUNCIL { uuid id PK
        uuid class_result_id UK
        date held_on
        text participants
        uuid document_id }
    COUNCIL_DECISION { uuid id PK
        uuid council_id FK
        uuid enrollment_id
        string previous_status
        string choice
        string reason }
    PRIOR_STUDY { uuid id PK
        uuid student_id
        int year
        string level_name
        string school_name
        json subjects }
```

## Entidades

| Entidade | Finalidade | Constraints e índices principais |
|---|---|---|
| `GradingScheme` | Sistema de avaliação parametrizável (RF-ACA-003, RN-ACA-003/005) | `kind` em `numeric`, `concept`, `descriptive`; nota máxima maior que zero e mínima dentro da escala |
| `GradingSchemeStage` | Peso de cada etapa na média do ano | Única por (`scheme`, `sequence`) |
| `ConceptScaleItem` | Conceitos e quais são suficientes | Única por (`scheme`, `code`) |
| `GradingSchemeAssignment` | Aplica um sistema a uma matriz ou série | Única por (`curriculum_id`, `level_id`, `kind`), com nulo igual a nulo; a série prevalece |
| `Lesson` | Aula do diário, com plano e conteúdo (RF-ACA-001) | Índice `(section_id, date)`; `class_hours > 0` |
| `Attendance` | Frequência por aluno e aula | Única por (`lesson`, `section_enrollment_id`); `absent_hours` zero só para presente |
| `AttendanceAlert` | Alerta de faltas já enviado (RN-ACA-009) | Única por (`enrollment_id`, `threshold_pct`) |
| `Assessment` | Avaliação ou recuperação da etapa | Nome único por turma-disciplina e etapa; no máximo uma recuperação |
| `Exam` | Prova do calendário, divulgada às famílias (RF-ACA-019); independente de `Assessment` | Única por (`section_id`, `date`, `name`); índices `(unit_id, date)` e `(class_group_id, date)` |
| `Score` | Nota do aluno na avaliação, ou dispensa | Única por (`assessment`, `section_enrollment_id`); nota ou dispensa, nunca as duas |
| `StageResult` | Conceito e parecer em lançamento; média e horas congeladas no fechamento | Única por (`section_enrollment_id`, `grading_period_id`) |
| `ClassResult` | Apuração da turma: não apurada, apurada ou publicada (HU-ACA-004) | Única por `class_group_id` |
| `EnrollmentResult` | Situação do aluno no ano, antes e depois do conselho, e a última avisada à família | Única por `enrollment_id` |
| `FinalResult` | Resultado do aluno em cada disciplina (RF-ACA-007) | Única por (`result`, `component_id`) |
| `DiaryClosure` | Fechamento/reabertura de diário por etapa (RF-ACA-002) | Única por (`section_id`, `grading_period_id`); reabertura exige justificativa |
| `ClassCouncil` | Conselho de classe final e a ata (`document_id`) (RF-ACA-008) | Um por turma |
| `CouncilDecision` | Deliberação sobre um aluno | Única por (`council`, `enrollment_id`); vale enquanto a situação apurada for `previous_status` |
| `PriorStudy` | Ano cursado em outra escola, para o histórico (RF-ACA-010) | Única por (`student_id`, `year`, `level_name`) |

## Justificativas

- **Resultados materializados** (`StageResult`, `FinalResult`) em vez de cálculo em tempo de leitura: o boletim e o portal ficam rápidos e o valor fica congelado no fechamento. Com a etapa aberta, a média é calculada na leitura.
- **Frequência em horas** (`absent_hours`) em vez de contagem de faltas: suporta aulas de carga variável e aproveita o mesmo cálculo para escola e superior (RN-ACA-001, RN-ACA-008).
- Notas como `Decimal(6,2)`; arredondamento e casas decimais pelo `GradingScheme` (RN-ACA-003).
- Alteração de nota após fechamento (RN-ACA-007) é auditada com valor anterior e justificativa; a trilha fica no `audit`, não em tabela de histórico própria.
- Parecer descritivo (Educação Infantil — RF-ACA-004) usa `StageResult.report` com `kind=descriptive`, sem média.
- Escopo do professor (RN-ACA-006) é resolvido por `curriculum.interfaces.sections_taught_by(teacher_id)`.
