# Acadêmico básico (C5)

Diário de classe, frequência, avaliação e resultados. Decisão: [ADR-0036](../adr/0036-diario-por-turma-disciplina-e-frequencia-em-horas-aula.md). Modelo de dados: [academic.md](../dados/modulos/academic.md).

## 1. Entregas do C5

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C5.1** | App `academic`: aulas, chamada, frequência, alertas de faltas; telas do professor, da Coordenação e do portal | RF-ACA-001, RF-ACA-018, RN-ACA-006, RN-ACA-008, RN-ACA-009 — **Em revisão** |
| **C5.2** | Sistema de avaliação, notas, recuperação e fechamento de etapa | RF-ACA-002 a RF-ACA-006 — Próxima |
| **C5.3** | Resultado final, conselho de classe, boletim e histórico escolar | RF-ACA-007 a RF-ACA-010 — Planejada |

## 2. Fluxo da chamada

```mermaid
sequenceDiagram
    participant P as Professor
    participant API as academic
    participant E as enrollment
    participant T as Tarefa diária
    participant C as communication
    participant D as Direção e família
    P->>API: POST /academic/sections/{id}/lessons/
    API-->>P: 201 aula + lista de alunos (todos presentes)
    P->>API: PUT /academic/lessons/{id}/attendance/
    API->>E: alunos da turma na data da aula
    API-->>P: 200 chamada feita
    T->>API: raise_alerts
    API->>C: AttendanceThresholdReached (outbox)
    C-->>D: e-mail e push
```

## 3. Regras

| Regra | Comportamento |
|---|---|
| RN-ACA-006 | O professor só alcança as turmas em que está alocado e só escreve na vigência da alocação (`403 section_out_of_scope`). Depois do prazo da etapa: `entry_deadline_passed`. |
| Exceção da Direção (e do Administrador) | `academic.diary.override` corrige fora do prazo ou da alocação, com justificativa (`reason_required`) registrada na auditoria. |
| Etapa ou período fechado | Bloqueia todos (`stage_closed`, `period_closed`). |
| Calendário | A data precisa ser letiva (`not_school_day`) e pertencer a uma etapa (`date_without_stage`). |
| Aula futura | Pode ser planejada; a chamada só abre no dia. |
| RN-ACA-008 | Falta justificada exige motivo e conta como falta. |
| Depois da chamada | A data não muda. Mudar a carga ajusta as faltas. Excluir a aula cabe só à Direção, com justificativa. |
| RN-ACA-009 | Limite = carga das disciplinas que contam × (100 − `academic.min_attendance_pct`)%. Alertas em `academic.attendance_first_alert_pct` (50) e `academic.attendance_second_alert_pct` (80). |

## 4. API (`/api/v1/academic/`)

| Rota | Quem | O que faz |
|---|---|---|
| `GET today/`, `GET my-sections/` | Professor | Aulas do dia, aulas sem chamada e turmas |
| `GET sections/`, `GET sections/{id}/` | Coordenação; professor nas próprias turmas | Diários e diário completo |
| `POST sections/{id}/lessons/` | Professor; Direção com justificativa | Registra a aula |
| `GET`, `PUT`, `DELETE lessons/{id}/` | idem | Aula e lista de chamada |
| `PUT lessons/{id}/attendance/` | idem | Grava a chamada inteira |
| `GET attendance-alerts/` | Coordenação | Alunos que atingiram um percentual do limite |
| `GET portal/students/{id}/frequency/` | Aluno e responsável com vínculo | Frequência no período em andamento |

## 5. Telas

| Tela | Rota |
|---|---|
| Hoje (T-301) | `/app/professor` |
| Minhas turmas e diário (T-303) | `/app/professor/turmas` |
| Aula e chamada (T-302) | `/app/professor/aulas/{id}` |
| Avisos | `/app/professor/avisos` |
| Diários (T-140, sem o fechamento) | `/app/academico` |
| Alertas de faltas | `/app/academico/alertas` |
| Frequência no portal (T-404) | `/portal/academico` |

Quem tem só o perfil Professor entra direto em "Hoje". O painel de início da Direção mostra os alunos perto do limite de faltas (alertas dos últimos 7 dias) e as aulas sem chamada.

## 6. LGPD

- O motivo da falta pode citar saúde: é classificado como sensível, não entra na auditoria e só aparece a quem escreve no diário.
- O professor vê a orientação de adaptação em sala, nunca o diagnóstico.
- O push de alerta não traz o nome do aluno, porque aparece com a tela bloqueada. O e-mail traz.
- Responsável com restrição judicial de acesso não recebe alerta nem vê a frequência.

## 7. Limitações

- Sem grade horária (R2): "Hoje" lista as turmas, não um horário.
- Sem uso offline: a chamada exige internet.
- O fechamento de etapa e as notas entram na C5.2.
