<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `finance`

Schema: **tenant** · App: `apps.finance`

## `finance_enrollment_account` — EnrollmentAccount

Conta financeira de cada matrícula

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `enrollment_id` | `enrollment_id` | UUIDField | não | sim | — | Pessoal | não | enrollment.Enrollment |
| `student_id` | `student_id` | UUIDField | não | não | — | Pessoal | não | people.Student |
| `payer_person_id` | `payer_person_id` | UUIDField | não | não | — | Pessoal | não | people.Person responsável financeiro |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Pessoal | não | institution.Unit atual da matrícula |
| `plan` | `plan_id` | FK → finance.PaymentPlan | não | não | — | Pessoal | não | Plano |
| `total_amount` | `total_amount` | DecimalField | não | não | — | Pessoal | não | Soma das parcelas geradas |

## `finance_installment` — Installment

Parcelas a receber

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `account` | `account_id` | FK → finance.EnrollmentAccount | não | não | — | Pessoal | não | Conta da matrícula |
| `sequence` | `sequence` | PositiveSmallIntegerField | não | não | — | Pessoal | não | Número da parcela no plano |
| `competence` | `competence` | DateField | não | não | — | Pessoal | não | Mês de competência (dia 1) |
| `due_date` | `due_date` | DateField | não | não | — | Pessoal | não | Vencimento |
| `original_amount` | `original_amount` | DecimalField | não | não | — | Pessoal | não | Valor na geração |
| `amount` | `amount` | DecimalField | não | não | — | Pessoal | não | Valor atual, sem descontos e encargos |
| `status` | `status` | CharField(10) | não | não | `Installment.Status.OPEN` | Pessoal | não | Situação |
| `cancel_source` | `cancel_source` | CharField(10) | não | não | — | Pessoal | não | Origem do cancelamento |
| `cancel_reason` | `cancel_reason` | CharField(1000) | não | não | — | Pessoal | não | Motivo do cancelamento |

**Restrições e índices**

- Restrição `installment_sequence_uniq` (UniqueConstraint): account, sequence
- Restrição `installment_amounts` (CheckConstraint):  — condição: `(AND: ('amount__gte', 0), ('original_amount__gte', 0))`
- Índice `installment_status_due_idx`: status, due_date

## `finance_payment_plan` — PaymentPlan

Planos de pagamento por unidade, período e série

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod |
| `name` | `name` | CharField(100) | não | não | — | Não pessoal | não | Nome do plano |
| `total_amount` | `total_amount` | DecimalField | não | não | — | Não pessoal | não | Anuidade ou semestralidade |
| `installments_count` | `installments_count` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Número de parcelas |
| `first_month` | `first_month` | DateField | não | não | — | Não pessoal | não | Mês da primeira parcela (dia 1) |
| `due_day` | `due_day` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Dia do vencimento |
| `first_on_enrollment` | `first_on_enrollment` | BooleanField | não | não | `False` | Não pessoal | não | A primeira parcela vence na efetivação da matrícula |
| `late_entry` | `late_entry` | CharField(10) | não | não | `PaymentPlan.LateEntry.REMAINING` | Não pessoal | não | Cobrança de quem entra depois do início |
| `exit_policy` | `exit_policy` | CharField(15) | não | não | `ChangePolicy.CANCEL_FUTURE` | Não pessoal | não | Parcelas no cancelamento e na transferência externa |
| `lock_policy` | `lock_policy` | CharField(15) | não | não | `ChangePolicy.CANCEL_FUTURE` | Não pessoal | não | Parcelas no trancamento |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Usado nas novas matrículas |

**Restrições e índices**

- Restrição `payment_plan_name_uniq` (UniqueConstraint): unit_id, academic_period_id, name
- Restrição `payment_plan_total_positive` (CheckConstraint):  — condição: `(AND: ('total_amount__gt', 0))`
- Restrição `payment_plan_count_positive` (CheckConstraint):  — condição: `(AND: ('installments_count__gte', 1))`
- Restrição `payment_plan_due_day` (CheckConstraint):  — condição: `(AND: ('due_day__gte', 1), ('due_day__lte', 31))`

## `finance_payment_plan_level` — PaymentPlanLevel

Séries de cada plano de pagamento

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `plan` | `plan_id` | FK → finance.PaymentPlan | não | não | — | Não pessoal | não | Plano |
| `level_id` | `level_id` | UUIDField | não | não | — | Não pessoal | não | curriculum.CurriculumLevel |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit (cópia) |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod (cópia) |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Situação do plano (cópia) |

**Restrições e índices**

- Restrição `payment_plan_level_uniq` (UniqueConstraint): plan, level_id
- Restrição `payment_plan_one_active_uniq` (UniqueConstraint): unit_id, academic_period_id, level_id — condição: `(AND: ('is_active', True))`
