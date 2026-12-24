# Módulo `academic` — Diário, avaliação e resultados

Schema: **tenant**. `Lesson`, `Attendance` e `AttendanceAlert` estão implementados (C5.1; ver o [dicionário](../dicionario/academic.md)); o restante é ER e entra na C5.2 e na C5.3. Requisitos: RF-ACA-001 a 010, RF-ACA-018, RN-ACA-001 a 010. Decisão: [ADR-0014](../../adr/0014-modelo-academico-unificado.md) e [ADR-0036](../../adr/0036-diario-por-turma-disciplina-e-frequencia-em-horas-aula.md).

## ER

```mermaid
erDiagram
    GRADING_SCHEME ||--o{ GRADING_SCHEME_STAGE : "pesos por etapa"
    GRADING_SCHEME ||--o{ CONCEPT_SCALE_ITEM : "conceitos"
    GRADING_SCHEME ||--o{ GRADING_SCHEME_ASSIGNMENT : "aplicado a"
    LESSON ||--o{ ATTENDANCE : ""
    ASSESSMENT ||--o{ SCORE : ""
    DIARY_CLOSURE
    STAGE_RESULT
    FINAL_RESULT ||--o| COUNCIL_DECISION : ""

    GRADING_SCHEME { uuid id PK
        string name
        string scale_type
        decimal min_value
        decimal max_value
        int decimal_places
        string rounding
        decimal passing_grade
        string average_formula
        string recovery_policy
        decimal min_attendance_pct
        bool has_final_exam
        jsonb final_exam_rule }
    GRADING_SCHEME_ASSIGNMENT { uuid id PK
        uuid scheme_id FK
        uuid curriculum_id
        uuid level_id
        uuid academic_period_id }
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
        decimal max_score }
    SCORE { uuid id PK
        uuid assessment_id FK
        uuid section_enrollment_id
        decimal value
        string concept
        text descriptive_report }
    STAGE_RESULT { uuid id PK
        uuid section_enrollment_id
        uuid grading_period_id
        decimal average
        decimal recovery_score
        decimal final_stage_average
        decimal absent_hours }
    FINAL_RESULT { uuid id PK
        uuid section_enrollment_id UK
        decimal final_average
        decimal attendance_pct
        string status }
```

## Entidades

| Entidade | Finalidade | Constraints e índices principais |
|---|---|---|
| `GradingScheme` | Sistema de avaliação parametrizável (RF-ACA-003, RN-ACA-003/005) | `scale_type` em `numeric`, `concept`, `descriptive`; `max_value > min_value` |
| `GradingSchemeStage` | Peso de cada etapa no cálculo da média | Única por (`scheme`, `stage_sequence`) |
| `ConceptScaleItem` | Conceitos (A, B, C…) e faixas equivalentes | Única por (`scheme`, `code`) |
| `GradingSchemeAssignment` | Aplica um sistema a matriz/nível/período | Resolução do mais específico ao mais geral (nível → matriz) |
| `Lesson` | Aula do diário, com plano e conteúdo (RF-ACA-001) | Índice `(section_id, date)`; `class_hours > 0` |
| `Attendance` | Frequência por aluno e aula | Única por (`lesson`, `section_enrollment_id`); `absent_hours` zero só para presente |
| `AttendanceAlert` | Alerta de faltas já enviado (RN-ACA-009) | Única por (`enrollment_id`, `threshold_pct`) |
| `Assessment` | Avaliação aplicada em uma etapa | Índice `(section_id, grading_period_id)` |
| `Score` | Nota/conceito/parecer do aluno na avaliação | Única por (`assessment`, `section_enrollment_id`); `ETag` na API |
| `StageResult` | Média consolidada por etapa (materializada pelo service) | Única por (`section_enrollment_id`, `grading_period_id`) |
| `FinalResult` | Resultado final da turma-disciplina (RF-ACA-007) | Única por `section_enrollment_id`; status `in_progress`, `approved`, `failed_grade`, `failed_attendance`, `recovery`, `approved_by_council` |
| `DiaryClosure` | Fechamento/reabertura de diário por etapa (RF-ACA-002) | Única por (`section_id`, `grading_period_id`); reabertura exige justificativa |
| `ClassCouncil` / `CouncilDecision` | Conselho de classe e alterações de resultado (RF-ACA-008) | Decisão referencia ata (`document_id`) |

## Justificativas

- **Resultados materializados** (`StageResult`, `FinalResult`) em vez de cálculo em tempo de leitura: o boletim e o portal ficam rápidos e o valor fica congelado após fechamento; os services recalculam a cada lançamento enquanto a etapa estiver aberta.
- **Frequência em horas** (`absent_hours`) em vez de contagem de faltas: suporta aulas de carga variável e aproveita o mesmo cálculo para escola e superior (RN-ACA-001, RN-ACA-008).
- Notas como `Decimal(6,2)`; arredondamento e casas decimais pelo `GradingScheme` (RN-ACA-003).
- Alteração de nota após fechamento (RN-ACA-007) é auditada com valor anterior e justificativa; a trilha fica no `audit`, não em tabela de histórico própria.
- Parecer descritivo (Educação Infantil — RF-ACA-004) usa `Score.descriptive_report` com `scale_type=descriptive`, sem média.
- Escopo do professor (RN-ACA-006) é resolvido por `curriculum.interfaces.sections_taught_by(teacher_id)`.
