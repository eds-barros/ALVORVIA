<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `institution`

Schema: **tenant** · App: `apps.institution`

## `institution_academic_period` — AcademicPeriod

Ano letivo (básica) ou semestre/período (superior) de uma unidade.

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit` | `unit_id` | FK → institution.Unit | não | não | — | Não pessoal | não | — |
| `education_level` | `education_level` | CharField(10) | não | não | — | Não pessoal | não | Nível de ensino |
| `kind` | `kind` | CharField(10) | não | não | — | Não pessoal | não | Periodicidade |
| `name` | `name` | CharField(40) | não | não | — | Não pessoal | não | Ex.: 2027 ou 2027.1 |
| `year` | `year` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Ano de referência |
| `sequence` | `sequence` | PositiveSmallIntegerField | não | não | `1` | Não pessoal | não | 1 para anual; 1 ou 2 para semestral |
| `start_date` | `start_date` | DateField | não | não | — | Não pessoal | não | Início do período |
| `end_date` | `end_date` | DateField | não | não | — | Não pessoal | não | Fim do período |
| `status` | `status` | CharField(12) | não | não | `AcademicPeriod.Status.PLANNED` | Não pessoal | não | Situação do período |
| `school_weekdays` | `school_weekdays` | ArrayField | não | não | `list()` | Não pessoal | não | Dias da semana letivos (ISO: 1=segunda ... 7=domingo) |

**Restrições e índices**

- Restrição `period_dates_valid` (CheckConstraint):  — condição: `(AND: ('end_date__gt', F(start_date)))`
- Restrição `period_unit_level_seq_uniq` (UniqueConstraint): unit, education_level, year, sequence
- Restrição `period_single_in_progress` (UniqueConstraint): unit, education_level — condição: `(AND: ('status', 'in_progress'))`
- Índice `period_unit_level_idx`: unit, education_level, start_date

## `institution_calendar_event` — CalendarEvent

Evento do calendário acadêmico: feriado, recesso, dia letivo extra, evento, prazo.

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit` | `unit_id` | FK → institution.Unit | não | não | — | Não pessoal | não | — |
| `academic_period` | `academic_period_id` | FK → institution.AcademicPeriod | sim | não | — | Não pessoal | não | Período ao qual o evento se restringe; nulo = todos os períodos da unidade |
| `kind` | `kind` | CharField(20) | não | não | — | Não pessoal | não | Tipo do evento |
| `title` | `title` | CharField(150) | não | não | — | Não pessoal | não | Título |
| `description` | `description` | TextField | não | não | — | Não pessoal | não | Descrição |
| `start_date` | `start_date` | DateField | não | não | — | Não pessoal | não | Primeiro dia |
| `end_date` | `end_date` | DateField | não | não | — | Não pessoal | não | Último dia |
| `suspends_classes` | `suspends_classes` | BooleanField | não | não | `False` | Não pessoal | não | Exclui os dias do cômputo de dias letivos |
| `counts_as_school_day` | `counts_as_school_day` | BooleanField | não | não | `False` | Não pessoal | não | Inclui os dias no cômputo (ex.: sábado letivo) |
| `is_public` | `is_public` | BooleanField | não | não | `True` | Não pessoal | não | Visível no portal |

**Restrições e índices**

- Restrição `calendar_event_dates_valid` (CheckConstraint):  — condição: `(AND: ('end_date__gte', F(start_date)))`
- Restrição `calendar_event_flags_exclusive` (CheckConstraint):  — condição: `(NOT (AND: ('suspends_classes', True), ('counts_as_school_day', True)))`
- Índice `calendar_unit_start_idx`: unit, start_date

## `institution_grading_period` — GradingPeriod

Etapa avaliativa do período letivo (bimestre, trimestre, N1/N2).

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `academic_period` | `academic_period_id` | FK → institution.AcademicPeriod | não | não | — | Não pessoal | não | — |
| `sequence` | `sequence` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Ordem da etapa no período |
| `name` | `name` | CharField(40) | não | não | — | Não pessoal | não | Ex.: 1º bimestre |
| `start_date` | `start_date` | DateField | não | não | — | Não pessoal | não | Início da etapa |
| `end_date` | `end_date` | DateField | não | não | — | Não pessoal | não | Fim da etapa |
| `entry_deadline` | `entry_deadline` | DateField | não | não | — | Não pessoal | não | Prazo para lançamentos do professor (RN-ACA-006) |
| `status` | `status` | CharField(10) | não | não | `GradingPeriod.Status.OPEN` | Não pessoal | não | Situação da etapa |
| `is_final_assessment` | `is_final_assessment` | BooleanField | não | não | `False` | Não pessoal | não | Etapa de recuperação final/exame |

**Restrições e índices**

- Restrição `grading_period_seq_uniq` (UniqueConstraint): academic_period, sequence
- Restrição `grading_period_dates_valid` (CheckConstraint):  — condição: `(AND: ('end_date__gte', F(start_date)))`
- Restrição `grading_period_deadline_valid` (CheckConstraint):  — condição: `(AND: ('entry_deadline__gte', F(end_date)))`

## `institution_parameter_value` — ParameterValue

Valor sobrescrito de um parâmetro definido no registro em código (``parameters.py``).

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `code` | `code` | CharField(80) | não | não | — | Não pessoal | não | Código do parâmetro, ex.: academic.min_attendance_pct |
| `unit` | `unit_id` | FK → institution.Unit | sim | não | — | Não pessoal | não | Nulo = toda a instituição |
| `value` | `value` | JSONField | não | não | — | Não pessoal | não | Valor tipado conforme a definição do parâmetro |

**Restrições e índices**

- Restrição `parameter_code_unit_uniq` (UniqueConstraint): code, unit

## `institution_registration_sequence` — RegistrationSequence

Sequência de numeração de RA por unidade e ano (RF-NUC-007).

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | BigAutoField | não | sim | — | Não pessoal | não | — |
| `unit` | `unit_id` | FK → institution.Unit | não | não | — | Não pessoal | não | — |
| `year` | `year` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Ano de ingresso |
| `next_value` | `next_value` | PositiveIntegerField | não | não | `1` | Não pessoal | não | Próximo número da sequência |

**Restrições e índices**

- Restrição `registration_sequence_uniq` (UniqueConstraint): unit, year

## `institution_unit` — Unit

Unidade, campus ou polo da mantenedora (ADR-0006).

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `deleted_at` | `deleted_at` | DateTimeField | sim | não | — | Não pessoal | não | Data/hora da exclusão lógica |
| `deleted_by` | `deleted_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que excluiu |
| `code` | `code` | CharField(20) | não | não | — | Não pessoal | não | Código interno da unidade |
| `name` | `name` | CharField(150) | não | não | — | Não pessoal | não | Nome da unidade |
| `kind` | `kind` | CharField(20) | não | não | — | Não pessoal | não | Tipo da unidade |
| `offers_basic` | `offers_basic` | BooleanField | não | não | `False` | Não pessoal | não | Oferta educação básica |
| `offers_higher` | `offers_higher` | BooleanField | não | não | `False` | Não pessoal | não | Oferta educação superior |
| `parent` | `parent_id` | FK → institution.Unit | sim | não | — | Não pessoal | não | Unidade à qual o polo ou anexo se vincula |
| `cnpj` | `cnpj` | CharField(14) | não | não | — | Não pessoal | não | CNPJ da unidade (somente dígitos) |
| `inep_code` | `inep_code` | CharField(8) | não | não | — | Não pessoal | não | Código INEP da escola (educação básica) |
| `emec_code` | `emec_code` | CharField(20) | não | não | — | Não pessoal | não | Código e-MEC (educação superior) |
| `timezone` | `timezone` | CharField(40) | não | não | `'America/Sao_Paulo'` | Não pessoal | não | Fuso horário (IANA) |
| `postal_code` | `postal_code` | CharField(8) | não | não | — | Não pessoal | não | CEP (somente dígitos) |
| `street` | `street` | CharField(150) | não | não | — | Não pessoal | não | Logradouro |
| `number` | `number` | CharField(20) | não | não | — | Não pessoal | não | Número |
| `complement` | `complement` | CharField(80) | não | não | — | Não pessoal | não | Complemento |
| `district` | `district` | CharField(80) | não | não | — | Não pessoal | não | Bairro |
| `city_ibge_code` | `city_ibge_code` | CharField(7) | não | não | — | Não pessoal | não | Código IBGE do município |
| `city_name` | `city_name` | CharField(80) | não | não | — | Não pessoal | não | Município |
| `state` | `state` | CharField(2) | não | não | — | Não pessoal | não | UF |
| `phone` | `phone` | CharField(20) | não | não | — | Não pessoal | não | Telefone institucional |
| `email` | `email` | CharField(254) | não | não | — | Não pessoal | não | E-mail institucional |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Unidade em operação |

**Restrições e índices**

- Restrição `unit_code_uniq` (UniqueConstraint): code — condição: `(AND: ('deleted_at__isnull', True))`
- Restrição `unit_offers_some_level` (CheckConstraint):  — condição: `(OR: ('offers_basic', True), ('offers_higher', True), ('kind', 'administrative'))`
