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

## `academic_class_council` — ClassCouncil

Conselhos de classe

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `class_result` | `class_result_id` | FK → academic.ClassResult | não | sim | — | Não pessoal | não | Apuração da turma |
| `held_on` | `held_on` | DateField | não | não | — | Não pessoal | não | Data da reunião |
| `participants` | `participants` | TextField | não | não | — | Pessoal | não | Participantes |
| `notes` | `notes` | TextField | não | não | — | Pessoal sensível | não | Registro da reunião |
| `document_id` | `document_id` | UUIDField | sim | não | — | Não pessoal | não | documents.Document: ata |

## `academic_class_result` — ClassResult

Apuração do resultado final por turma

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `class_group_id` | `class_group_id` | UUIDField | não | sim | — | Não pessoal | não | curriculum.ClassGroup |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit (escopo) |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod |
| `status` | `status` | CharField(10) | não | não | `ClassResult.Status.OPEN` | Não pessoal | não | Situação |
| `computed_at` | `computed_at` | DateTimeField | sim | não | — | Não pessoal | não | Última apuração |
| `published_at` | `published_at` | DateTimeField | sim | não | — | Não pessoal | não | Última publicação |
| `reopened_at` | `reopened_at` | DateTimeField | sim | não | — | Não pessoal | não | Última reabertura |
| `reopen_reason` | `reopen_reason` | CharField(1000) | não | não | — | Não pessoal | não | Justificativa da reabertura |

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

## `academic_council_decision` — CouncilDecision

Deliberações do conselho de classe

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `council` | `council_id` | FK → academic.ClassCouncil | não | não | — | Pessoal | não | Conselho |
| `enrollment_id` | `enrollment_id` | UUIDField | não | não | — | Pessoal | não | enrollment.Enrollment |
| `previous_status` | `previous_status` | CharField(20) | não | não | — | Pessoal | não | Situação apurada no dia da reunião |
| `choice` | `choice` | CharField(10) | não | não | — | Pessoal | não | Deliberação |
| `reason` | `reason` | CharField(1000) | não | não | — | Pessoal sensível | não | Motivo |

**Restrições e índices**

- Restrição `council_decision_uniq` (UniqueConstraint): council, enrollment_id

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

## `academic_enrollment_result` — EnrollmentResult

Resultado final por aluno

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `class_result` | `class_result_id` | FK → academic.ClassResult | não | não | — | Pessoal | não | Apuração da turma |
| `enrollment_id` | `enrollment_id` | UUIDField | não | sim | — | Pessoal | não | enrollment.Enrollment |
| `student_id` | `student_id` | UUIDField | não | não | — | Pessoal | não | people.Student |
| `base_status` | `base_status` | CharField(20) | não | não | — | Pessoal | não | Situação apurada, antes do conselho |
| `status` | `status` | CharField(20) | não | não | — | Pessoal | não | Situação que vale |
| `notified_status` | `notified_status` | CharField(20) | não | não | — | Pessoal | não | Situação já avisada à família |
| `given_hours` | `given_hours` | DecimalField | não | não | — | Pessoal | não | Horas-aula dadas no ano |
| `absent_hours` | `absent_hours` | DecimalField | não | não | — | Pessoal | não | Faltas no ano |
| `attendance_pct` | `attendance_pct` | DecimalField | sim | não | — | Pessoal | não | Frequência; nulo = sem aulas |
| `min_attendance_pct` | `min_attendance_pct` | DecimalField | não | não | — | Não pessoal | não | Frequência mínima aplicada |

## `academic_exam` — Exam

Calendário de provas das turmas-disciplina

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `section_id` | `section_id` | UUIDField | não | não | — | Não pessoal | não | curriculum.Section |
| `class_group_id` | `class_group_id` | UUIDField | sim | não | — | Não pessoal | não | curriculum.ClassGroup; nulo = disciplina ofertada fora de turma |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit (escopo) |
| `name` | `name` | CharField(60) | não | não | — | Não pessoal | não | Nome da prova |
| `date` | `date` | DateField | não | não | — | Não pessoal | não | Data da prova |
| `start_time` | `start_time` | TimeField | sim | não | — | Não pessoal | não | Horário de início; nulo = no horário da aula |
| `content` | `content` | TextField | não | não | — | Não pessoal | não | Matéria da prova |
| `is_published` | `is_published` | BooleanField | não | não | `False` | Não pessoal | não | Visível no portal e para os professores |

**Restrições e índices**

- Restrição `exam_section_date_name_uniq` (UniqueConstraint): section_id, date, name
- Índice `exam_unit_date_idx`: unit_id, date
- Índice `exam_class_date_idx`: class_group_id, date

## `academic_final_result` — FinalResult

Resultado final por aluno e disciplina

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `result` | `result_id` | FK → academic.EnrollmentResult | não | não | — | Pessoal | não | Resultado do aluno |
| `component_id` | `component_id` | UUIDField | não | não | — | Pessoal | não | curriculum.CurriculumComponent |
| `section_id` | `section_id` | UUIDField | não | não | — | Pessoal | não | curriculum.Section atual do aluno |
| `subject_name` | `subject_name` | CharField(150) | não | não | — | Pessoal | não | Disciplina (cópia) |
| `workload_hours` | `workload_hours` | DecimalField | não | não | — | Não pessoal | não | Carga horária |
| `scheme` | `scheme_id` | FK → academic.GradingScheme | sim | não | — | Não pessoal | não | Sistema aplicado; nulo = sem avaliação |
| `stages_count` | `stages_count` | PositiveSmallIntegerField | não | não | `0` | Pessoal | não | Etapas com resultado |
| `year_average` | `year_average` | DecimalField | sim | não | — | Pessoal | não | Média do ano |
| `exam_score` | `exam_score` | DecimalField | sim | não | — | Pessoal | não | Nota da recuperação final |
| `final_average` | `final_average` | DecimalField | sim | não | — | Pessoal | não | Nota final |
| `concept` | `concept` | CharField(10) | não | não | — | Pessoal | não | Conceito final (o da última etapa) |
| `given_hours` | `given_hours` | DecimalField | não | não | — | Pessoal | não | Horas-aula dadas |
| `absent_hours` | `absent_hours` | DecimalField | não | não | — | Pessoal | não | Faltas |
| `status` | `status` | CharField(20) | não | não | — | Pessoal | não | Situação na disciplina |

**Restrições e índices**

- Restrição `final_result_uniq` (UniqueConstraint): result, component_id
- Índice `final_result_section_idx`: section_id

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
| `final_recovery_policy` | `final_recovery_policy` | CharField(20) | não | não | `GradingScheme.Recovery.NONE` | Não pessoal | não | Recuperação final ou exame |
| `final_recovery_passing_grade` | `final_recovery_passing_grade` | DecimalField | não | não | `Decimal('6')` | Não pessoal | não | Nota mínima depois da recuperação final |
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

## `academic_prior_study` — PriorStudy

Estudos anteriores em outras escolas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `student_id` | `student_id` | UUIDField | não | não | — | Pessoal | não | people.Student |
| `year` | `year` | PositiveSmallIntegerField | não | não | — | Pessoal | não | Ano letivo |
| `level_name` | `level_name` | CharField(60) | não | não | — | Pessoal | não | Série ou ano |
| `school_name` | `school_name` | CharField(150) | não | não | — | Pessoal | não | Escola |
| `city` | `city` | CharField(100) | não | não | — | Pessoal | não | Cidade |
| `state` | `state` | CharField(2) | não | não | — | Pessoal | não | UF |
| `outcome` | `outcome` | CharField(60) | não | não | — | Pessoal | não | Resultado, como consta no documento |
| `total_hours` | `total_hours` | DecimalField | sim | não | — | Pessoal | não | Carga horária do ano |
| `attendance_pct` | `attendance_pct` | DecimalField | sim | não | — | Pessoal | não | Frequência |
| `subjects` | `subjects` | JSONField | não | não | `list()` | Pessoal | não | Lista de {name, grade, hours} |

**Restrições e índices**

- Restrição `prior_study_uniq` (UniqueConstraint): student_id, year, level_name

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
