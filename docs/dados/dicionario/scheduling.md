<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `scheduling`

Schema: **tenant** · App: `apps.scheduling`

## `scheduling_bell_schedule` — BellSchedule

Conjuntos de horários de aula

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit |
| `name` | `name` | CharField(60) | não | não | — | Não pessoal | não | Nome, ex.: Manhã |
| `has_saturday` | `has_saturday` | BooleanField | não | não | `False` | Não pessoal | não | Tem aula aos sábados |

**Restrições e índices**

- Restrição `bell_schedule_name_uniq` (UniqueConstraint): F(unit_id), Lower(F(name))

## `scheduling_bell_slot` — BellSlot

Horários de cada conjunto

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `bell_schedule` | `bell_schedule_id` | FK → scheduling.BellSchedule | não | não | — | Não pessoal | não | Conjunto de horários |
| `start_time` | `start_time` | TimeField | não | não | — | Não pessoal | não | Início da aula |
| `end_time` | `end_time` | TimeField | não | não | — | Não pessoal | não | Fim da aula |

**Restrições e índices**

- Restrição `bell_slot_interval` (CheckConstraint):  — condição: `(AND: ('end_time__gt', F(start_time)))`

## `scheduling_timetable` — Timetable

Quadros de horários por turma, com vigência

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `unit_id` | `unit_id` | UUIDField | não | não | — | Não pessoal | não | institution.Unit |
| `academic_period_id` | `academic_period_id` | UUIDField | não | não | — | Não pessoal | não | institution.AcademicPeriod |
| `class_group_id` | `class_group_id` | UUIDField | sim | não | — | Não pessoal | não | curriculum.ClassGroup (escola) |
| `section_id` | `section_id` | UUIDField | sim | não | — | Não pessoal | não | curriculum.Section sem turma (superior) |
| `bell_schedule` | `bell_schedule_id` | FK → scheduling.BellSchedule | não | não | — | Não pessoal | não | Conjunto de horários |
| `status` | `status` | CharField(10) | não | não | `Timetable.Status.DRAFT` | Não pessoal | não | Situação |
| `valid_from` | `valid_from` | DateField | não | não | — | Não pessoal | não | Primeiro dia de vigência |
| `valid_until` | `valid_until` | DateField | sim | não | — | Não pessoal | não | Último dia; nulo = até o fim do período |
| `published_at` | `published_at` | DateTimeField | sim | não | — | Não pessoal | não | Publicação |

**Restrições e índices**

- Restrição `timetable_one_owner` (CheckConstraint):  — condição: `(OR: (AND: ('class_group_id__isnull', True), ('section_id__isnull', False)), (AND: ('class_group_id__isnull', False), ('section_id__isnull', True)))`
- Restrição `timetable_interval` (CheckConstraint):  — condição: `(OR: ('valid_until__isnull', True), ('valid_until__gte', F(valid_from)))`
- Restrição `timetable_group_draft_uniq` (UniqueConstraint): class_group_id — condição: `(AND: ('status', 'draft'))`
- Restrição `timetable_section_draft_uniq` (UniqueConstraint): section_id — condição: `(AND: ('status', 'draft'))`
- Restrição `timetable_group_open_uniq` (UniqueConstraint): class_group_id — condição: `(AND: ('status', 'published'), ('valid_until__isnull', True))`
- Restrição `timetable_section_open_uniq` (UniqueConstraint): section_id — condição: `(AND: ('status', 'published'), ('valid_until__isnull', True))`

## `scheduling_timetable_entry` — TimetableEntry

Aulas do quadro de horários

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `timetable` | `timetable_id` | FK → scheduling.Timetable | não | não | — | Não pessoal | não | Quadro |
| `weekday` | `weekday` | PositiveSmallIntegerField | não | não | — | Não pessoal | não | Dia da semana (1 = segunda, 6 = sábado) |
| `slot` | `slot_id` | FK → scheduling.BellSlot | não | não | — | Não pessoal | não | Horário |
| `section_id` | `section_id` | UUIDField | não | não | — | Não pessoal | não | curriculum.Section |
| `room_id` | `room_id` | UUIDField | sim | não | — | Não pessoal | não | curriculum.Room; nulo = sala padrão |

**Restrições e índices**

- Restrição `timetable_entry_uniq` (UniqueConstraint): timetable, weekday, slot, section_id
- Restrição `timetable_entry_weekday` (CheckConstraint):  — condição: `(AND: ('weekday__gte', 1), ('weekday__lte', 6))`
