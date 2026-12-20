<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `curriculum`

Schema: **tenant** · App: `apps.curriculum`

## `curriculum_class_group` — ClassGroup

Turmas da educação básica

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `unit` | `unit_id` | FK → institution.Unit | não | não | — | Não pessoal | não | Unidade |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod |
| `level` | `level_id` | FK → curriculum.CurriculumLevel | não | não | — | Não pessoal | não | Série ou ano da matriz |
| `name` | `name` | CharField(40) | não | não | — | Não pessoal | não | Ex.: 5º A |
| `shift` | `shift` | CharField(10) | não | não | — | Não pessoal | não | Turno |
| `capacity` | `capacity` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Vagas (RN-MAT-001) |
| `default_room` | `default_room_id` | FK → curriculum.Room | sim | não | — | Não pessoal | não | Sala padrão |
| `status` | `status` | CharField(10) | não | não | `ClassGroup.Status.PLANNED` | Não pessoal | não | Situação |

**Restrições e índices**

- Restrição `class_group_name_uniq` (UniqueConstraint): unit, academic_period_id, name — condição: `(AND: ('deleted_at__isnull', True))`
- Restrição `class_group_capacity_positive` (CheckConstraint):  — condição: `(AND: ('capacity__gt', 0))`

## `curriculum_component_requisite` — ComponentRequisite

Pré-requisitos e correquisitos

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `component` | `component_id` | FK → curriculum.CurriculumComponent | não | não | — | Não pessoal | não | Componente |
| `required` | `required_id` | FK → curriculum.CurriculumComponent | não | não | — | Não pessoal | não | Componente exigido |
| `kind` | `kind` | CharField(12) | não | não | — | Não pessoal | não | Tipo de requisito |

**Restrições e índices**

- Restrição `requisite_uniq` (UniqueConstraint): component, required
- Restrição `requisite_not_self` (CheckConstraint):  — condição: `(NOT (AND: ('component', F(required))))`

## `curriculum_curriculum` — Curriculum

Matriz curricular versionada

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `program` | `program_id` | FK → curriculum.Program | não | não | — | Não pessoal | não | Curso |
| `code` | `code` | CharField(30) | não | não | — | Não pessoal | não | Código da matriz |
| `version` | `version` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Versão (sequencial por curso) |
| `status` | `status` | CharField(10) | não | não | `Curriculum.Status.DRAFT` | Não pessoal | não | Situação |
| `valid_from_year` | `valid_from_year` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Ano de início de vigência |
| `total_hours` | `total_hours` | DecimalField | sim | não | — | Não pessoal | não | Carga horária total das obrigatórias (calculada na ativação) |
| `min_credits_per_period` | `min_credits_per_period` | PositiveSmallIntegerField | sim | não | — | Não pessoal | não | Mínimo de créditos por período (superior, RN-MAT-007) |
| `max_credits_per_period` | `max_credits_per_period` | PositiveSmallIntegerField | sim | não | — | Não pessoal | não | Máximo de créditos por período (superior, RN-MAT-007) |
| `lesson_duration_minutes` | `lesson_duration_minutes` | PositiveSmallIntegerField | não | não | `50` | Não pessoal | não | Duração da hora-aula |
| `activated_at` | `activated_at` | DateTimeField | sim | não | — | Não pessoal | não | Momento da ativação |

**Restrições e índices**

- Restrição `curriculum_program_version_uniq` (UniqueConstraint): program, version
- Restrição `curriculum_credit_range_valid` (CheckConstraint):  — condição: `(OR: ('max_credits_per_period__isnull', True), ('min_credits_per_period__isnull', True), ('max_credits_per_period__gte', F(min_credits_per_period)))`
- Restrição `curriculum_lesson_duration_positive` (CheckConstraint):  — condição: `(AND: ('lesson_duration_minutes__gte', 1))`

## `curriculum_curriculum_component` — CurriculumComponent

Disciplinas de cada matriz

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `curriculum` | `curriculum_id` | FK → curriculum.Curriculum | não | não | — | Não pessoal | não | Matriz curricular |
| `level` | `level_id` | FK → curriculum.CurriculumLevel | sim | não | — | Não pessoal | não | Nível; nulo = optativa sem período ideal (superior) |
| `subject` | `subject_id` | FK → curriculum.Subject | não | não | — | Não pessoal | não | Disciplina |
| `workload_hours` | `workload_hours` | DecimalField | não | não | — | Não pessoal | não | Carga horária (horas) |
| `credits` | `credits` | DecimalField | sim | não | — | Não pessoal | não | Créditos |
| `kind` | `kind` | CharField(10) | não | não | `CurriculumComponent.Kind.MANDATORY` | Não pessoal | não | Tipo |
| `assessment_type` | `assessment_type` | CharField(12) | não | não | `CurriculumComponent.AssessmentType.NUMERIC` | Não pessoal | não | Forma de avaliação |
| `counts_for_attendance` | `counts_for_attendance` | BooleanField | não | não | `True` | Não pessoal | não | Entra no cálculo de frequência |

**Restrições e índices**

- Restrição `component_curriculum_subject_uniq` (UniqueConstraint): curriculum, subject
- Restrição `component_workload_positive` (CheckConstraint):  — condição: `(AND: ('workload_hours__gt', 0))`

## `curriculum_curriculum_level` — CurriculumLevel

Níveis (séries ou períodos) da matriz

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `curriculum` | `curriculum_id` | FK → curriculum.Curriculum | não | não | — | Não pessoal | não | Matriz curricular |
| `sequence` | `sequence` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Ordem do nível |
| `name` | `name` | CharField(60) | não | não | — | Não pessoal | não | Ex.: 5º ano; 3º período |
| `reference_age` | `reference_age` | PositiveSmallIntegerField | sim | não | — | Não pessoal | não | Idade de referência (RN-MAT-002) |

**Restrições e índices**

- Restrição `curriculum_level_seq_uniq` (UniqueConstraint): curriculum, sequence

## `curriculum_program` — Program

Curso: etapa da educação básica ou curso superior

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `code` | `code` | CharField(20) | não | não | — | Não pessoal | não | Código do curso |
| `name` | `name` | CharField(150) | não | não | — | Não pessoal | não | Nome do curso |
| `education_level` | `education_level` | CharField(10) | não | não | — | Não pessoal | não | Nível de ensino |
| `stage` | `stage` | CharField(20) | não | não | — | Não pessoal | não | Etapa (educação básica) |
| `degree_type` | `degree_type` | CharField(20) | não | não | — | Não pessoal | não | Grau (educação superior) |
| `modality` | `modality` | CharField(10) | não | não | `Program.Modality.IN_PERSON` | Não pessoal | não | Modalidade |
| `emec_course_code` | `emec_course_code` | CharField(20) | não | não | — | Não pessoal | não | Código do curso no e-MEC |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Curso ofertado |

**Restrições e índices**

- Restrição `program_code_uniq` (UniqueConstraint): code — condição: `(AND: ('deleted_at__isnull', True))`
- Restrição `program_level_fields_consistent` (CheckConstraint):  — condição: `(OR: (AND: ('education_level', 'basic'), (NOT (AND: ('stage', ''))), ('degree_type', '')), (AND: ('education_level', 'higher'), ('stage', ''), (NOT (AND: ('degree_type', '')))))`

## `curriculum_program_unit` — ProgramUnit

Unidades que ofertam cada curso

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `program` | `program_id` | FK → curriculum.Program | não | não | — | Não pessoal | não | Curso |
| `unit` | `unit_id` | FK → institution.Unit | não | não | — | Não pessoal | não | Unidade que oferta |

**Restrições e índices**

- Restrição `program_unit_uniq` (UniqueConstraint): program, unit

## `curriculum_room` — Room

Salas, laboratórios e espaços

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `unit` | `unit_id` | FK → institution.Unit | não | não | — | Não pessoal | não | Unidade |
| `code` | `code` | CharField(20) | não | não | — | Não pessoal | não | Código da sala |
| `name` | `name` | CharField(80) | não | não | — | Não pessoal | não | Nome da sala |
| `kind` | `kind` | CharField(12) | não | não | `Room.Kind.CLASSROOM` | Não pessoal | não | Tipo |
| `capacity` | `capacity` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Capacidade (pessoas) |
| `resources` | `resources` | JSONField | não | não | `list()` | Não pessoal | não | Recursos, ex.: ["projetor"] |
| `is_accessible` | `is_accessible` | BooleanField | não | não | `False` | Não pessoal | não | Acessível a pessoas com deficiência |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Disponível para uso |

**Restrições e índices**

- Restrição `room_unit_code_uniq` (UniqueConstraint): unit, code — condição: `(AND: ('deleted_at__isnull', True))`
- Restrição `room_capacity_positive` (CheckConstraint):  — condição: `(AND: ('capacity__gt', 0))`

## `curriculum_section` — Section

Turmas-disciplina (diário, frequência e notas)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `unit` | `unit_id` | FK → institution.Unit | não | não | — | Não pessoal | não | Unidade |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod |
| `component` | `component_id` | FK → curriculum.CurriculumComponent | não | não | — | Não pessoal | não | Disciplina da matriz |
| `class_group` | `class_group_id` | FK → curriculum.ClassGroup | sim | não | — | Não pessoal | não | Turma (escola); nulo no superior |
| `code` | `code` | CharField(30) | não | não | — | Não pessoal | não | Ex.: 5A-MAT ou ADM101-T01 |
| `capacity` | `capacity` | PositiveSmallIntegerField | sim | não | — | Não pessoal | não | Vagas; nulo = as da turma |
| `shift` | `shift` | CharField(10) | não | não | — | Não pessoal | não | Turno |
| `room` | `room_id` | FK → curriculum.Room | sim | não | — | Não pessoal | não | Sala (superior) |
| `status` | `status` | CharField(10) | não | não | `Section.Status.PLANNED` | Não pessoal | não | Situação |

**Restrições e índices**

- Restrição `section_period_code_uniq` (UniqueConstraint): academic_period_id, code — condição: `(AND: ('deleted_at__isnull', True))`
- Restrição `section_group_component_uniq` (UniqueConstraint): class_group, component — condição: `(AND: ('class_group__isnull', False), ('deleted_at__isnull', True))`
- Restrição `section_capacity_defined` (CheckConstraint):  — condição: `(OR: ('class_group__isnull', False), ('capacity__isnull', False))`
- Índice `section_unit_period_idx`: unit, academic_period_id

## `curriculum_subject` — Subject

Catálogo de disciplinas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `code` | `code` | CharField(20) | não | não | — | Não pessoal | não | Código da disciplina |
| `name` | `name` | CharField(150) | não | não | — | Não pessoal | não | Nome da disciplina |
| `knowledge_area` | `knowledge_area` | CharField(80) | não | não | — | Não pessoal | não | Área do conhecimento |
| `syllabus` | `syllabus` | TextField | não | não | — | Não pessoal | não | Ementa |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Disponível para novas matrizes |

**Restrições e índices**

- Restrição `subject_code_uniq` (UniqueConstraint): code — condição: `(AND: ('deleted_at__isnull', True))`

## `curriculum_teaching_assignment` — TeachingAssignment

Professores das turmas-disciplina

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `section` | `section_id` | FK → curriculum.Section | não | não | — | Não pessoal | não | Turma-disciplina |
| `teacher_id` | `teacher_id` | UUIDField | não | não | — | Não pessoal | não | people.Teacher |
| `role` | `role` | CharField(12) | não | não | `TeachingAssignment.Role.LEAD` | Não pessoal | não | Papel |
| `valid_from` | `valid_from` | DateField | não | não | — | Não pessoal | não | Início da alocação |
| `valid_until` | `valid_until` | DateField | sim | não | — | Não pessoal | não | Fim da alocação; nulo = em aberto |
| `weekly_hours` | `weekly_hours` | DecimalField | sim | não | — | Não pessoal | não | Horas semanais |

**Restrições e índices**

- Restrição `teaching_assignment_interval` (CheckConstraint):  — condição: `(OR: ('valid_until__isnull', True), ('valid_until__gte', F(valid_from)))`
