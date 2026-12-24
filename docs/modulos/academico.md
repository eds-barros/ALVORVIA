# Acadêmico básico (C5)

Diário de classe, frequência, avaliação e resultados. Decisões: [ADR-0036](../adr/0036-diario-por-turma-disciplina-e-frequencia-em-horas-aula.md) e [ADR-0037](../adr/0037-sistemas-de-avaliacao-e-fechamento-de-etapa.md). Modelo de dados: [academic.md](../dados/modulos/academic.md).

## 1. Entregas do C5

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C5.1** | App `academic`: aulas, chamada, frequência, alertas de faltas; telas do professor, da Coordenação e do portal | RF-ACA-001, RF-ACA-018, RN-ACA-006, RN-ACA-008, RN-ACA-009 — **Aprovado** |
| **C5.2** | Sistema de avaliação, notas, recuperação e fechamento de etapa | RF-ACA-002 a RF-ACA-006, RN-ACA-003, RN-ACA-005, RN-ACA-007 — **Em revisão** |
| **C5.3** | Resultado final, conselho de classe, boletim e histórico escolar | RF-ACA-007 a RF-ACA-010 — Próxima |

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
| `GET`, `PUT sections/{id}/grades/` | Coordenação consulta; professor e Direção lançam | Grade da etapa com médias e pendências (`?stage_id=`) |
| `POST sections/{id}/assessments/`, `PUT`, `DELETE assessments/{id}/` | Professor; Direção com justificativa | Avaliações e recuperação |
| `POST sections/{id}/closing/` | Professor; Direção | Fecha a etapa |
| `POST sections/{id}/reopening/` | Direção | Reabre, com justificativa |
| `GET closings/` | Coordenação | Situação e pendências de cada diário (`?unit_id=`, `?sequence=`) |
| `grading-schemes/`, `options/`, `simulate/` | Direção (`academic.grading.manage`) | Sistemas de avaliação e simulador |
| `GET portal/students/{id}/frequency/` | Aluno e responsável com vínculo | Frequência no período em andamento |

## 5. Avaliação e fechamento (C5.2)

```mermaid
sequenceDiagram
    participant D as Direção
    participant P as Professor
    participant API as academic
    participant C as communication
    participant F as Aluno e família
    D->>API: cria o sistema de avaliação e escolhe as séries
    P->>API: cadastra avaliações e lança notas
    API-->>P: grade com médias e pendências
    P->>API: fecha a etapa
    API-->>P: resultados congelados
    D->>API: reabre com justificativa
    P->>API: corrige e fecha de novo
    API->>C: StageGradesChanged (outbox), só de quem mudou
    C-->>F: e-mail e push
```

| Regra | Comportamento |
|---|---|
| Sistema de cada disciplina | O da série; na falta dele, o da matriz; sempre do mesmo tipo da disciplina (nota, conceito ou parecer). |
| RN-ACA-003 | Média ponderada, simples ou soma dos pontos, por etapa e no ano. Arredondamento: mais próximo, corte ou meio ponto. |
| RN-ACA-005 | Recuperação: não há, substitui se for maior, faz média ou sempre substitui. |
| Médias | Cada nota é levada à escala do sistema antes da média. Na soma, os pontos entram como estão. |
| Dispensa | Letra D na célula. A avaliação sai da conta do aluno. |
| Uso em diário fechado | As regras do sistema travam (`grading_scheme_in_use`). |
| Para fechar | Todas as aulas com chamada, nenhuma aula planejada para depois, todas as notas, conceitos ou pareceres lançados (`closing_pending`). Na soma, os pontos precisam completar a nota máxima. |
| Etapa fechada | Bloqueia todos (`diary_closed`), inclusive a Direção. |
| RN-ACA-007 | Reabertura com justificativa; resultado alterado vai para a auditoria e gera aviso ao aluno e à família. |

## 6. Telas

| Tela | Rota |
|---|---|
| Hoje (T-301) | `/app/professor` |
| Minhas turmas e diário (T-303) | `/app/professor/turmas` |
| Aula e chamada (T-302) | `/app/professor/aulas/{id}` |
| Avisos | `/app/professor/avisos` |
| Notas e fechamento (T-304, T-305) | `/app/professor/turmas/{id}/notas`, `/app/academico/diarios/{id}/notas` |
| Diários (T-140) | `/app/academico` |
| Fechamento de etapa por diário (T-140) | `/app/academico/fechamento` |
| Sistemas de avaliação e simulador (T-171) | `/app/academico/avaliacao` |
| Alertas de faltas | `/app/academico/alertas` |
| Frequência no portal (T-404) | `/portal/academico` |

Quem tem só o perfil Professor entra direto em "Hoje". O painel de início da Direção mostra os alunos perto do limite de faltas (alertas dos últimos 7 dias), as aulas sem chamada e os diários com fechamento atrasado.

## 7. LGPD

- O motivo da falta pode citar saúde: é classificado como sensível, não entra na auditoria e só aparece a quem escreve no diário.
- O professor vê a orientação de adaptação em sala, nunca o diagnóstico.
- O push de alerta não traz o nome do aluno, porque aparece com a tela bloqueada. O e-mail traz.
- Responsável com restrição judicial de acesso não recebe alerta nem vê a frequência.

- O parecer descritivo é sensível: o texto só aparece a quem escreve no diário; a auditoria registra que mudou, sem o conteúdo.
- O aviso de correção não traz a nota; o push também não traz o nome do aluno.

## 8. Limitações

- Sem grade horária (R2): "Hoje" lista as turmas, não um horário.
- Sem uso offline: a chamada exige internet.
- As notas aparecem no portal a partir da C5.3, com o boletim.
- As notas não acompanham o aluno que troca de turma no meio da etapa: o novo professor lança ou dispensa.
- Recuperação final e exame entram na C5.3.
