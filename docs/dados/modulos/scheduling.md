# Módulo `scheduling` — quadro de horários

Schema: **tenant**. Nível de detalhe: ER. Requisitos: RF-ACA-012, RN-ACA-011. Implementado no C10.4 ([horarios.md](../../modulos/horarios.md), [ADR-0056](../../adr/0056-quadro-de-horarios-por-versao-com-professor-da-alocacao.md)); campos completos no [dicionário](../dicionario/scheduling.md).

## ER

```mermaid
erDiagram
    BELL_SCHEDULE ||--|{ BELL_SLOT : horários
    BELL_SCHEDULE ||--o{ TIMETABLE : ""
    TIMETABLE ||--o{ TIMETABLE_ENTRY : aulas
    BELL_SLOT ||--o{ TIMETABLE_ENTRY : ""
    BELL_SCHEDULE { uuid id PK
        uuid unit_id
        string name
        bool has_saturday }
    BELL_SLOT { uuid id PK
        uuid bell_schedule_id FK
        time start_time
        time end_time }
    TIMETABLE { uuid id PK
        uuid unit_id
        uuid academic_period_id
        uuid class_group_id
        uuid section_id
        uuid bell_schedule_id FK
        string status
        date valid_from
        date valid_until
        timestamptz published_at }
    TIMETABLE_ENTRY { uuid id PK
        uuid timetable_id FK
        int weekday
        uuid slot_id FK
        uuid section_id
        uuid room_id }
```

## Entidades e justificativas

| Entidade | Finalidade | Observações |
|---|---|---|
| `BellSchedule` | Conjunto de horários de aula da unidade | Nome único na unidade |
| `BellSlot` | Início e fim de cada aula | O intervalo é o espaço entre dois horários |
| `Timetable` | Versão do quadro, com vigência | De uma turma ou de uma oferta sem turma, nunca das duas; no máximo um rascunho e uma versão sem fim |
| `TimetableEntry` | Aula da semana | Professor fora do quadro: vem de `curriculum.TeachingAssignment` |

Turma, disciplina, sala, unidade e período são referenciados por UUID, sem FK entre módulos (ADR-0006). O módulo não guarda dado pessoal: o vínculo com o professor e com o aluno está em `curriculum` e `enrollment`.
