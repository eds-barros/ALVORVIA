<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `enrollment`

Schema: **tenant** · App: `apps.enrollment`

## `enrollment_enrollment` — Enrollment

Matrículas dos alunos por período letivo

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `student_id` | `student_id` | UUIDField | não | não | — | Pessoal | não | people.Student |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Pessoal | não | institution.Unit |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Pessoal | não | institution.AcademicPeriod |
| `program_id` | `program_id` | UUIDField | não | não | — | Pessoal | não | curriculum.Program |
| `curriculum_id` | `curriculum_id` | UUIDField | não | não | — | Pessoal | não | curriculum.Curriculum |
| `level_id` | `level_id` | UUIDField | não | não | — | Pessoal | não | curriculum.CurriculumLevel (série/ano) |
| `class_group_id` | `class_group_id` | UUIDField | sim | não | — | Pessoal | não | curriculum.ClassGroup (escola) |
| `financial_guardian_id` | `financial_guardian_id` | UUIDField | não | não | — | Pessoal | não | people.Person responsável financeiro (RN-CAD-004) |
| `kind` | `kind` | CharField(14) | não | não | `Enrollment.Kind.NEW` | Pessoal | não | Tipo |
| `status` | `status` | CharField(12) | não | não | `Enrollment.Status.PENDING` | Pessoal | não | Situação |
| `over_capacity` | `over_capacity` | BooleanField | não | não | `False` | Não pessoal | não | Matriculado acima da capacidade (RN-MAT-001) |
| `over_capacity_reason` | `over_capacity_reason` | TextField | não | não | — | Pessoal | não | Justificativa da vaga excedente |
| `notes` | `notes` | TextField | não | não | — | Pessoal | não | Observações da secretaria |
| `confirmed_at` | `confirmed_at` | DateTimeField | sim | não | — | Pessoal | não | Efetivação |
| `confirmed_by` | `confirmed_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que efetivou |
| `cancelled_at` | `cancelled_at` | DateTimeField | sim | não | — | Pessoal | não | Cancelamento |
| `cancel_reason` | `cancel_reason` | TextField | não | não | — | Pessoal | não | Motivo do cancelamento |

**Restrições e índices**

- Restrição `enrollment_one_current_uniq` (UniqueConstraint): student_id, program_id, level_id, academic_period_id, unit_id — condição: `(AND: ('status__in', ('pending', 'active', 'locked')))`
- Restrição `enrollment_over_capacity_reason` (CheckConstraint):  — condição: `(OR: ('over_capacity', False), (NOT (AND: ('over_capacity_reason', ''))))`
- Índice `enrollment_unit_period_idx`: unit_id, academic_period_id, status
- Índice `enrollment_student_idx`: student_id
- Índice `enrollment_class_group_idx`: class_group_id, status

## `enrollment_section_enrollment` — SectionEnrollment

Alunos nas turmas-disciplina

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `enrollment` | `enrollment_id` | FK → enrollment.Enrollment | não | não | — | Pessoal | não | Matrícula |
| `section_id` | `section_id` | UUIDField | não | não | — | Pessoal | não | curriculum.Section |
| `status` | `status` | CharField(10) | não | não | `SectionEnrollment.Status.ACTIVE` | Pessoal | não | Situação |
| `start_date` | `start_date` | DateField | não | não | — | Pessoal | não | Início na turma-disciplina |
| `end_date` | `end_date` | DateField | sim | não | — | Pessoal | não | Saída da turma-disciplina |

**Restrições e índices**

- Restrição `section_enrollment_uniq` (UniqueConstraint): enrollment, section_id — condição: `(AND: ('status', 'active'))`
- Índice `section_enrollment_section_idx`: section_id, status
