<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `enrollment`

Schema: **tenant** · App: `apps.enrollment`

## `enrollment_contract` — Contract

Contratos de prestação de serviços das matrículas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `enrollment` | `enrollment_id` | FK → enrollment.Enrollment | não | não | — | Pessoal | não | Matrícula |
| `template_id` | `template_id` | UUIDField | não | não | — | Não pessoal | não | documents.DocumentTemplate (versão usada) |
| `template_version` | `template_version` | PositiveIntegerField | não | não | — | Não pessoal | não | Versão do modelo |
| `document_id` | `document_id` | UUIDField | não | não | — | Pessoal | não | documents.Document: v1 gerada, v2 assinada |
| `document_sha256` | `document_sha256` | CharField(64) | não | não | — | Não pessoal | não | Hash do PDF enviado para assinatura |
| `signer_person_id` | `signer_person_id` | UUIDField | não | não | — | Pessoal | não | people.Person que assina (responsável financeiro) |
| `provider` | `provider` | CharField(60) | não | não | — | Não pessoal | não | Adaptador, ou manual (papel) |
| `external_id` | `external_id` | CharField(120) | não | não | — | Não pessoal | não | Identificador do envelope no provedor |
| `status` | `status` | CharField(10) | não | não | — | Pessoal | não | Situação |
| `attempts` | `attempts` | PositiveSmallIntegerField | não | não | `0` | Não pessoal | não | Tentativas de envio com falha |
| `next_attempt_at` | `next_attempt_at` | DateTimeField | sim | não | — | Não pessoal | não | Próxima tentativa ou consulta |
| `last_error` | `last_error` | CharField(120) | não | não | — | Não pessoal | não | Última falha (sem dados pessoais) |
| `provider_cancel_pending` | `provider_cancel_pending` | BooleanField | não | não | `False` | Não pessoal | não | Falta cancelar no provedor |
| `sent_at` | `sent_at` | DateTimeField | sim | não | — | Pessoal | não | Envio |
| `expires_at` | `expires_at` | DateTimeField | sim | não | — | Pessoal | não | Prazo para assinar |
| `signed_at` | `signed_at` | DateTimeField | sim | não | — | Pessoal | não | Assinatura concluída |
| `evidence` | `evidence` | JSONField | não | não | `dict()` | Pessoal restrito | não | Trilha de evidências do provedor |
| `cancel_reason` | `cancel_reason` | TextField | não | não | — | Pessoal | não | Motivo do cancelamento |

**Restrições e índices**

- Restrição `contract_one_current_uniq` (UniqueConstraint): enrollment — condição: `(AND: ('status__in', ('queued', 'sent', 'signed', 'failed')))`
- Restrição `contract_external_uniq` (UniqueConstraint): provider, external_id — condição: `(NOT (AND: ('external_id', '')))`
- Índice `contract_queue_idx`: status, next_attempt_at

## `enrollment_document_check` — EnrollmentDocumentCheck

Dispensas e conferências de documentos da matrícula

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `enrollment` | `enrollment_id` | FK → enrollment.Enrollment | não | não | — | Pessoal | não | Matrícula |
| `requirement` | `requirement_id` | FK → enrollment.DocumentRequirement | não | não | — | Não pessoal | não | Exigência |
| `person_id` | `person_id` | UUIDField | não | não | — | Pessoal | não | people.Person titular |
| `status` | `status` | CharField(10) | não | não | — | Pessoal | não | Resultado |
| `person_document_id` | `person_document_id` | UUIDField | sim | não | — | Pessoal | não | people.PersonDocument conferido |
| `reason` | `reason` | TextField | não | não | — | Pessoal | não | Justificativa da dispensa |
| `checked_by` | `checked_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User responsável |

**Restrições e índices**

- Restrição `document_check_uniq` (UniqueConstraint): enrollment, requirement
- Restrição `document_waiver_reason` (CheckConstraint):  — condição: `(OR: (NOT (AND: ('status', 'waived'))), (NOT (AND: ('reason', ''))))`

## `enrollment_document_requirement` — DocumentRequirement

Documentos exigidos para efetivar a matrícula

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `kind` | `kind` | CharField(20) | não | não | — | Não pessoal | não | people.PersonDocument.kind |
| `holder` | `holder` | CharField(20) | não | não | — | Não pessoal | não | Titular do documento |
| `program_id` | `program_id` | UUIDField | sim | não | — | Não pessoal | não | curriculum.Program (nulo = todos) |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Em vigor |

**Restrições e índices**

- Restrição `document_requirement_uniq` (UniqueConstraint): kind, holder, program_id — condição: `(AND: ('is_active', True))`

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
| `payment_plan_id` | `payment_plan_id` | UUIDField | sim | não | — | Pessoal | não | finance.PaymentPlan escolhido; vazio = o principal da série |
| `kind` | `kind` | CharField(14) | não | não | `Enrollment.Kind.NEW` | Pessoal | não | Tipo |
| `status` | `status` | CharField(12) | não | não | `Enrollment.Status.PENDING` | Pessoal | não | Situação |
| `over_capacity` | `over_capacity` | BooleanField | não | não | `False` | Não pessoal | não | Matriculado acima da capacidade (RN-MAT-001) |
| `over_capacity_reason` | `over_capacity_reason` | TextField | não | não | — | Pessoal | não | Justificativa da vaga excedente |
| `notes` | `notes` | TextField | não | não | — | Pessoal | não | Observações da secretaria |
| `imported` | `imported` | BooleanField | não | não | `False` | Não pessoal | não | Já em vigor no sistema anterior: sem contrato nem parcelas aqui (ADR-0050) |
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

## `enrollment_movement` — EnrollmentMovement

Movimentações das matrículas efetivadas

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `enrollment` | `enrollment_id` | FK → enrollment.Enrollment | não | não | — | Pessoal | não | Matrícula |
| `kind` | `kind` | CharField(20) | não | não | — | Pessoal | não | Tipo |
| `status` | `status` | CharField(10) | não | não | — | Pessoal | não | Situação |
| `effective_date` | `effective_date` | DateField | não | não | — | Pessoal | não | Data de efetivação (RN-MAT-005) |
| `reason` | `reason` | TextField | não | não | — | Pessoal | não | Motivo |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Pessoal | não | institution.Unit de origem |
| `class_group_id` | `class_group_id` | UUIDField | sim | não | — | Pessoal | não | curriculum.ClassGroup de origem |
| `to_unit_id` | `to_unit_id` | UUIDField | sim | não | — | Pessoal | não | institution.Unit de destino |
| `to_class_group_id` | `to_class_group_id` | UUIDField | sim | não | — | Pessoal | não | curriculum.ClassGroup de destino |
| `destination_school` | `destination_school` | CharField(200) | não | não | — | Pessoal | não | Escola de destino |
| `applied_at` | `applied_at` | DateTimeField | sim | não | — | Pessoal | não | Quando os efeitos foram aplicados |
| `document_id` | `document_id` | UUIDField | sim | não | — | Pessoal | não | documents.Document: declaração |

**Restrições e índices**

- Restrição `movement_one_scheduled_uniq` (UniqueConstraint): enrollment — condição: `(AND: ('status', 'scheduled'))`
- Restrição `movement_reason_required` (CheckConstraint):  — condição: `(NOT (AND: ('reason', '')))`
- Índice `movement_unit_date_idx`: unit_id, effective_date
- Índice `movement_due_idx`: status, effective_date

## `enrollment_pre_enrollment` — PreEnrollment

Pré-matrículas enviadas pela internet

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `protocol` | `protocol` | CharField(12) | não | sim | — | Pessoal | não | Protocolo informado ao responsável |
| `access_code_hash` | `access_code_hash` | CharField(64) | não | não | — | Pessoal restrito | não | SHA-256 do código de acesso |
| `status` | `status` | CharField(10) | não | não | `PreEnrollment.Status.DRAFT` | Pessoal | não | Situação |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Pessoal | não | institution.Unit |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Pessoal | não | institution.AcademicPeriod |
| `program_id` | `program_id` | UUIDField | não | não | — | Pessoal | não | curriculum.Program |
| `level_id` | `level_id` | UUIDField | não | não | — | Pessoal | não | curriculum.CurriculumLevel (série/ano pretendido) |
| `preferred_shift` | `preferred_shift` | CharField(10) | não | não | — | Pessoal | não | Turno de preferência |
| `student_name` | `student_name` | CharField(200) | não | não | — | Pessoal | não | Nome civil do aluno |
| `student_birth_date` | `student_birth_date` | DateField | não | não | — | Pessoal | não | Nascimento do aluno |
| `student_cpf` | `student_cpf` | CharField(11) | não | não | — | Pessoal restrito | não | CPF do aluno |
| `guardian_name` | `guardian_name` | CharField(200) | não | não | — | Pessoal | não | Nome civil do responsável |
| `guardian_cpf` | `guardian_cpf` | CharField(11) | não | não | — | Pessoal restrito | não | CPF do responsável |
| `guardian_email` | `guardian_email` | CharField(254) | não | não | — | Pessoal | não | E-mail do responsável |
| `guardian_phone` | `guardian_phone` | CharField(13) | não | não | — | Pessoal | não | Celular do responsável |
| `relationship` | `relationship` | CharField(20) | não | não | — | Pessoal | não | Parentesco declarado |
| `submitted_at` | `submitted_at` | DateTimeField | sim | não | — | Pessoal | não | Envio para análise |
| `decided_at` | `decided_at` | DateTimeField | sim | não | — | Pessoal | não | Recusa ou conversão |
| `decided_by` | `decided_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que decidiu |
| `rejection_reason` | `rejection_reason` | TextField | não | não | — | Pessoal | não | Motivo da recusa (uso interno) |
| `enrollment` | `enrollment_id` | FK → enrollment.Enrollment | sim | não | — | Pessoal | não | Matrícula gerada |

**Restrições e índices**

- Restrição `pre_enrollment_rejection_reason` (CheckConstraint):  — condição: `(OR: (NOT (AND: ('status', 'rejected'))), (NOT (AND: ('rejection_reason', ''))))`
- Índice `pre_enrollment_queue_idx`: unit_id, status, submitted_at

## `enrollment_pre_enrollment_document` — PreEnrollmentDocument

Documentos enviados com a pré-matrícula

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `pre_enrollment` | `pre_enrollment_id` | FK → enrollment.PreEnrollment | não | não | — | Pessoal | não | Pré-matrícula |
| `kind` | `kind` | CharField(20) | não | não | — | Pessoal | não | people.PersonDocument.kind |
| `holder` | `holder` | CharField(20) | não | não | — | Pessoal | não | Titular do documento |
| `document_id` | `document_id` | UUIDField | não | não | — | Pessoal | não | documents.Document |

**Restrições e índices**

- Restrição `pre_enrollment_document_uniq` (UniqueConstraint): pre_enrollment, kind, holder

## `enrollment_re_enrollment_campaign` — ReEnrollmentCampaign

Campanhas de rematrícula online

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit |
| `from_period_id` | `from_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod atual |
| `to_period_id` | `to_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod de destino |
| `opens_on` | `opens_on` | DateField | não | não | — | Não pessoal | não | Primeiro dia no portal |
| `closes_on` | `closes_on` | DateField | não | não | — | Não pessoal | não | Último dia no portal |
| `closed_at` | `closed_at` | DateTimeField | sim | não | — | Não pessoal | não | Encerramento antecipado |

**Restrições e índices**

- Restrição `campaign_one_open_uniq` (UniqueConstraint): unit_id, from_period_id — condição: `(AND: ('closed_at__isnull', True))`
- Restrição `campaign_window_valid` (CheckConstraint):  — condição: `(AND: ('closes_on__gte', F(opens_on)))`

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
