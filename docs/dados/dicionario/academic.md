<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `academic`

Schema: **tenant** · App: `apps.academic`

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
