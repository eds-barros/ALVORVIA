<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `academic`

Schema: **tenant** · App: `apps.academic`

## `academic_assessment` — Assessment

Avaliações das turmas-disciplina

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `section_id` | `section_id` | UUIDField | não | não | — | Não pessoal | não | curriculum.Section |
| `grading_period_id` | `grading_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.GradingPeriod |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit (escopo) |
| `name` | `name` | CharField(60) | não | não | — | Não pessoal | não | Nome |
| `kind` | `kind` | CharField(10) | não | não | `Assessment.Kind.REGULAR` | Não pessoal | não | Tipo |
| `weight` | `weight` | DecimalField | não | não | `Decimal('1')` | Não pessoal | não | Peso |
| `max_score` | `max_score` | DecimalField | não | não | — | Não pessoal | não | Valor máximo |
| `date` | `date` | DateField | sim | não | — | Não pessoal | não | Data de aplicação |

**Restrições e índices**

- Restrição `assessment_name_uniq` (UniqueConstraint): section_id, grading_period_id, name
- Restrição `assessment_one_recovery` (UniqueConstraint): section_id, grading_period_id — condição: `(AND: ('kind', 'recovery'))`
- Restrição `assessment_values_positive` (CheckConstraint):  — condição: `(AND: ('max_score__gt', 0), ('weight__gt', 0))`

## `academic_attendance` — Attendance

Frequência dos alunos por aula

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `lesson` | `lesson_id` | FK → academic.Lesson | não | não | — | Pessoal | não | Aula |
| `section_enrollment_id` | `section_enrollment_id` | UUIDField | não | não | — | Pessoal | não | enrollment.SectionEnrollment |
| `status` | `status` | CharField(10) | não | não | — | Pessoal | não | Situação |
| `absent_hours` | `absent_hours` | DecimalField | não | não | — | Pessoal | não | Horas-aula de falta |
| `justification` | `justification` | CharField(300) | não | não | — | Pessoal sensível | não | Motivo da falta justificada (pode citar saúde) |

**Restrições e índices**

- Restrição `attendance_uniq` (UniqueConstraint): lesson, section_enrollment_id
- Restrição `attendance_absent_hours_match` (CheckConstraint):  — condição: `(OR: (AND: ('absent_hours', 0), ('status', 'present')), (AND: (NOT (AND: ('status', 'present'))), ('absent_hours__gt', 0)))`
- Índice `attendance_member_idx`: section_enrollment_id

## `academic_attendance_alert` — AttendanceAlert

Alertas de frequência enviados

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `enrollment_id` | `enrollment_id` | UUIDField | não | não | — | Pessoal | não | enrollment.Enrollment |
| `student_id` | `student_id` | UUIDField | não | não | — | Pessoal | não | people.Student |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Pessoal | não | institution.Unit (escopo) |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Pessoal | não | institution.AcademicPeriod |
| `class_group_id` | `class_group_id` | UUIDField | sim | não | — | Pessoal | não | curriculum.ClassGroup no momento do alerta |
| `threshold_pct` | `threshold_pct` | PositiveSmallIntegerField | não | não | — | Pessoal | não | Percentual do limite que foi atingido |
| `absent_hours` | `absent_hours` | DecimalField | não | não | — | Pessoal | não | Horas-aula de falta no momento |
| `limit_hours` | `limit_hours` | DecimalField | não | não | — | Pessoal | não | Limite de faltas do período |

**Restrições e índices**

- Restrição `attendance_alert_uniq` (UniqueConstraint): enrollment_id, threshold_pct
- Índice `attendance_alert_unit_idx`: unit_id, -created_at

## `academic_concept_scale_item` — ConceptScaleItem

Conceitos dos sistemas de avaliação

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `scheme` | `scheme_id` | FK → academic.GradingScheme | não | não | — | Não pessoal | não | Sistema |
| `position` | `position` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Ordem |
| `code` | `code` | CharField(10) | não | não | — | Não pessoal | não | Conceito |
| `label` | `label` | CharField(80) | não | não | — | Não pessoal | não | Descrição |
| `is_passing` | `is_passing` | BooleanField | não | não | `True` | Não pessoal | não | Conceito suficiente |

**Restrições e índices**

- Restrição `concept_scale_code_uniq` (UniqueConstraint): scheme, code

## `academic_diary_closure` — DiaryClosure

Fechamento do diário por etapa

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `section_id` | `section_id` | UUIDField | não | não | — | Não pessoal | não | curriculum.Section |
| `grading_period_id` | `grading_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.GradingPeriod |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit (escopo) |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod |
| `scheme` | `scheme_id` | FK → academic.GradingScheme | sim | não | — | Não pessoal | não | Sistema usado no fechamento |
| `status` | `status` | CharField(10) | não | não | `DiaryClosure.Status.OPEN` | Não pessoal | não | Situação |
| `closed_at` | `closed_at` | DateTimeField | sim | não | — | Não pessoal | não | Último fechamento |
| `reopened_at` | `reopened_at` | DateTimeField | sim | não | — | Não pessoal | não | Última reabertura |
| `reopen_reason` | `reopen_reason` | CharField(1000) | não | não | — | Não pessoal | não | Justificativa da reabertura |

**Restrições e índices**

- Restrição `diary_closure_uniq` (UniqueConstraint): section_id, grading_period_id
- Índice `diary_closure_period_idx`: academic_period_id, grading_period_id

## `academic_grading_scheme` — GradingScheme

Sistemas de avaliação

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `name` | `name` | CharField(80) | não | sim | — | Não pessoal | não | Nome |
| `kind` | `kind` | CharField(12) | não | não | — | Não pessoal | não | Escala |
| `max_value` | `max_value` | DecimalField | não | não | — | Não pessoal | não | Nota máxima da etapa |
| `decimal_places` | `decimal_places` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Casas decimais da média |
| `rounding` | `rounding` | CharField(10) | não | não | — | Não pessoal | não | Arredondamento |
| `passing_grade` | `passing_grade` | DecimalField | não | não | — | Não pessoal | não | Nota mínima da etapa |
| `final_passing_grade` | `final_passing_grade` | DecimalField | não | não | — | Não pessoal | não | Nota mínima do ano |
| `stage_formula` | `stage_formula` | CharField(10) | não | não | — | Não pessoal | não | Cálculo da etapa |
| `final_formula` | `final_formula` | CharField(10) | não | não | — | Não pessoal | não | Cálculo do ano |
| `recovery_policy` | `recovery_policy` | CharField(20) | não | não | — | Não pessoal | não | Recuperação da etapa |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Disponível para uso |

**Restrições e índices**

- Restrição `grading_scheme_range_valid` (CheckConstraint):  — condição: `(AND: ('max_value__gt', 0), ('passing_grade__gte', 0), ('passing_grade__lte', F(max_value)))`
- Restrição `grading_scheme_places_max` (CheckConstraint):  — condição: `(AND: ('decimal_places__lte', 2))`

## `academic_grading_scheme_assignment` — GradingSchemeAssignment

Aplicação dos sistemas de avaliação

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `scheme` | `scheme_id` | FK → academic.GradingScheme | não | não | — | Não pessoal | não | Sistema |
| `kind` | `kind` | CharField(12) | não | não | — | Não pessoal | não | Escala (cópia) |
| `curriculum_id` | `curriculum_id` | UUIDField | não | não | — | Não pessoal | não | curriculum.Curriculum |
| `level_id` | `level_id` | UUIDField | sim | não | — | Não pessoal | não | curriculum.CurriculumLevel; nulo = todas |

**Restrições e índices**

- Restrição `grading_assignment_uniq` (UniqueConstraint): curriculum_id, level_id, kind

## `academic_grading_scheme_stage` — GradingSchemeStage

Pesos das etapas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `scheme` | `scheme_id` | FK → academic.GradingScheme | não | não | — | Não pessoal | não | Sistema |
| `sequence` | `sequence` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Ordem da etapa no período |
| `weight` | `weight` | DecimalField | não | não | — | Não pessoal | não | Peso |

**Restrições e índices**

- Restrição `grading_scheme_stage_uniq` (UniqueConstraint): scheme, sequence
- Restrição `grading_scheme_stage_weight_positive` (CheckConstraint):  — condição: `(AND: ('weight__gt', 0))`

## `academic_lesson` — Lesson

Aulas registradas no diário de classe

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `section_id` | `section_id` | UUIDField | não | não | — | Não pessoal | não | curriculum.Section |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit (escopo) |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod |
| `date` | `date` | DateField | não | não | — | Não pessoal | não | Data da aula |
| `class_hours` | `class_hours` | DecimalField | não | não | — | Não pessoal | não | Carga da aula (horas-aula) |
| `plan` | `plan` | TextField | não | não | — | Não pessoal | não | Plano de aula |
| `content` | `content` | TextField | não | não | — | Não pessoal | não | Conteúdo dado |
| `teacher_id` | `teacher_id` | UUIDField | sim | não | — | Não pessoal | não | people.Teacher que registrou |
| `attendance_taken_at` | `attendance_taken_at` | DateTimeField | sim | não | — | Não pessoal | não | Última chamada; nulo = pendente |

**Restrições e índices**

- Restrição `lesson_class_hours_positive` (CheckConstraint):  — condição: `(AND: ('class_hours__gt', 0))`
- Índice `lesson_section_date_idx`: section_id, date
- Índice `lesson_pending_idx`: unit_id, date — parcial: `(AND: ('attendance_taken_at__isnull', True))`

## `academic_score` — Score

Notas por avaliação

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `assessment` | `assessment_id` | FK → academic.Assessment | não | não | — | Pessoal | não | Avaliação |
| `section_enrollment_id` | `section_enrollment_id` | UUIDField | não | não | — | Pessoal | não | enrollment.SectionEnrollment |
| `value` | `value` | DecimalField | sim | não | — | Pessoal | não | Nota |
| `is_exempt` | `is_exempt` | BooleanField | não | não | `False` | Pessoal | não | Dispensado: fora do cálculo |

**Restrições e índices**

- Restrição `score_uniq` (UniqueConstraint): assessment, section_enrollment_id
- Restrição `score_value_or_exempt` (CheckConstraint):  — condição: `(OR: (AND: ('is_exempt', True), ('value__isnull', True)), (AND: ('is_exempt', False), ('value__gte', 0)))`
- Índice `score_member_idx`: section_enrollment_id

## `academic_stage_result` — StageResult

Resultado por aluno, disciplina e etapa

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `section_enrollment_id` | `section_enrollment_id` | UUIDField | não | não | — | Pessoal | não | enrollment.SectionEnrollment |
| `grading_period_id` | `grading_period_id` | UUIDField | não | não | — | Pessoal | não | institution.GradingPeriod |
| `average` | `average` | DecimalField | sim | não | — | Pessoal | não | Média |
| `recovery_score` | `recovery_score` | DecimalField | sim | não | — | Pessoal | não | Nota de recuperação |
| `final_average` | `final_average` | DecimalField | sim | não | — | Pessoal | não | Média após a recuperação |
| `concept` | `concept` | CharField(10) | não | não | — | Pessoal | não | Conceito |
| `report` | `report` | TextField | não | não | — | Pessoal sensível | não | Parecer descritivo (pode citar saúde) |
| `closed_concept` | `closed_concept` | CharField(10) | não | não | — | Pessoal | não | Conceito no último fechamento |
| `closed_report` | `closed_report` | TextField | não | não | — | Pessoal sensível | não | Parecer no último fechamento |
| `given_hours` | `given_hours` | DecimalField | sim | não | — | Pessoal | não | Aulas dadas |
| `absent_hours` | `absent_hours` | DecimalField | sim | não | — | Pessoal | não | Faltas |
| `closed_at` | `closed_at` | DateTimeField | sim | não | — | Pessoal | não | Fechamento; nulo = rascunho |

**Restrições e índices**

- Restrição `stage_result_uniq` (UniqueConstraint): section_enrollment_id, grading_period_id
