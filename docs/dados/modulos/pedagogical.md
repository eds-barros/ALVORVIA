# Módulo `pedagogical` — ocorrências

Schema: **tenant**. Nível de detalhe: ER. Requisito: RF-EAD-002. Implementado no C10.2 ([pedagogico.md](../../modulos/pedagogico.md), [ADR-0054](../../adr/0054-ocorrencias-com-relato-interno-e-comunicacao-em-separado.md)); campos completos no [dicionário](../dicionario/pedagogical.md).

## ER

```mermaid
erDiagram
    OCCURRENCE_TYPE ||--o{ OCCURRENCE : ""
    OCCURRENCE ||--o{ OCCURRENCE_ACKNOWLEDGEMENT : ciência
    OCCURRENCE_TYPE { uuid id PK
        string name UK
        string severity
        bool is_active }
    OCCURRENCE { uuid id PK
        uuid type_id FK
        uuid student_id
        uuid unit_id
        uuid class_group_id
        date occurred_on
        time occurred_at_time
        text description
        string status
        string measure
        date suspension_start
        date suspension_end
        text family_message
        bool requires_acknowledgement
        timestamptz published_at
        text closed_reason
        uuid recorded_by
        uuid decided_by
        uuid cancelled_by }
    OCCURRENCE_ACKNOWLEDGEMENT { uuid id PK
        uuid occurrence_id FK
        string channel
        uuid user_id
        string person_name
        text note
        uuid recorded_by }
```

## Entidades e justificativas

| Entidade | Finalidade | Observações |
|---|---|---|
| `OccurrenceType` | Tipos definidos pela escola, com gravidade | Desativado em vez de excluído |
| `Occurrence` | Relato interno, decisão e texto comunicado | Aluno, unidade e turma por UUID, sem FK entre módulos; `unit_id` é a unidade em que o aluno estuda |
| `OccurrenceAcknowledgement` | Prova da ciência, pelo portal ou presencial | Imutável no uso normal; a eliminação de dados apaga só a nota |
