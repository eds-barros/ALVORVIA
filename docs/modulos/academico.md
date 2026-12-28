# Acadêmico básico (C5)

Diário de classe, frequência, avaliação e resultados. Decisões: [ADR-0036](../adr/0036-diario-por-turma-disciplina-e-frequencia-em-horas-aula.md), [ADR-0037](../adr/0037-sistemas-de-avaliacao-e-fechamento-de-etapa.md) e [ADR-0038](../adr/0038-apuracao-do-resultado-final-conselho-e-documentos-escolares.md). Modelo de dados: [academic.md](../dados/modulos/academic.md).

## 1. Entregas do C5

| Entrega | Escopo | Requisitos |
|---|---|---|
| **C5.1** | App `academic`: aulas, chamada, frequência, alertas de faltas; telas do professor, da Coordenação e do portal | RF-ACA-001, RF-ACA-018, RN-ACA-006, RN-ACA-008, RN-ACA-009 — **Aprovado** |
| **C5.2** | Sistema de avaliação, notas, recuperação e fechamento de etapa | RF-ACA-002 a RF-ACA-006, RN-ACA-003, RN-ACA-005, RN-ACA-007 — **Aprovado** |
| **C5.3** | Recuperação final, resultado final, conselho de classe, boletim e histórico escolar | RF-ACA-006 a RF-ACA-010, RF-POR-002, RN-ACA-001, RN-ACA-002, RN-ACA-004 — **Aprovado** |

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
| `GET sections/`, `GET sections/{id}/` | Coordenação; professor nas próprias turmas | Diários, em páginas, e diário completo |
| `POST sections/{id}/lessons/` | Professor; Direção com justificativa | Registra a aula |
| `GET`, `PUT`, `DELETE lessons/{id}/` | idem | Aula e lista de chamada |
| `PUT lessons/{id}/attendance/` | idem | Grava a chamada inteira |
| `GET attendance-alerts/` | Coordenação | Alunos que atingiram um percentual do limite, em páginas |
| `GET overview/` | Coordenação | Contagens do painel de início: aulas sem chamada, alunos com alerta recente, etapas atrasadas, turmas por apurar e por publicar (C9.1) |
| `GET`, `PUT sections/{id}/grades/` | Coordenação consulta; professor e Direção lançam | Grade da etapa com médias e pendências (`?stage_id=`) |
| `POST sections/{id}/assessments/`, `PUT`, `DELETE assessments/{id}/` | Professor; Direção com justificativa | Avaliações e recuperação |
| `POST sections/{id}/closing/` | Professor; Direção | Fecha a etapa |
| `POST sections/{id}/reopening/` | Direção | Reabre, com justificativa |
| `GET closings/` | Coordenação | Situação e pendências de cada diário, em páginas (`?unit_id=`, `?sequence=`, `?only_open=true`), com o total de diários fechados e da etapa |
| `grading-schemes/`, `options/`, `simulate/` | Direção (`academic.grading.manage`) | Sistemas de avaliação e simulador |
| `GET`, `POST exams/`, `PUT`, `DELETE exams/{id}/` | Direção, Supervisão e Secretaria (`academic.exam.manage`); professor e Coordenação só consultam as publicadas | Calendário de provas; o cadastro é por turma, em lote |
| `GET exams/options/`, `POST exams/publish/` | Direção e Secretaria | Turmas e disciplinas disponíveis; publica rascunhos |
| `GET portal/students/{id}/exams/` | Aluno e responsável com vínculo | Provas publicadas do aluno |
| `GET portal/students/{id}/frequency/` | Aluno e responsável com vínculo | Frequência no período em andamento |
| `GET charts/` | `academic.diary.view` | Gráficos do Início: alunos por faixa de desempenho e frequência média, nos períodos em andamento e nas unidades do perfil. Resultado guardado por 15 minutos |
| `GET portal/students/{id}/summary/` | Aluno e responsável com vínculo | Frequência e última nota fechada, para o Início do portal (C8.2) |
| `GET results/`, `GET results/{turma}/` | Coordenação | Situação das turmas, em páginas; pendências e resultado por aluno |
| `POST results/{turma}/compute/`, `publish/` | Direção e Secretaria (`academic.result.manage`) | Apura e publica |
| `POST results/{turma}/reopen/` | Direção | Reabre o resultado, com justificativa |
| `PUT results/{turma}/council/`, `GET council/document/` | Direção e Orientação (`academic.council.manage`) | Registra o conselho e baixa a ata |
| `GET`, `PUT sections/{id}/final-recovery/` | Professor; Direção | Notas da recuperação final |
| `GET results/{turma}/report-cards/`, `GET enrollments/{id}/report-card/` | Direção e Secretaria | Boletins da turma ou de um aluno (PDF) |
| `GET`, `POST students/{id}/transcript/` | Direção e Secretaria | Histórico escolar: conferência e emissão |
| `POST students/{id}/prior-studies/`, `PUT`, `DELETE prior-studies/{id}/` | Direção e Secretaria | Estudos em outras escolas |
| `GET portal/students/{id}/report-cards/[{matrícula}/]` | Aluno e responsável com vínculo | Notas das etapas fechadas e boletim em PDF |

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

## 6. Resultado, conselho e documentos (C5.3)

```mermaid
flowchart TD
    A[Todos os diários fechados] --> B{Frequência mínima?}
    B -- não --> F[Reprovado por frequência]
    B -- sim --> C{Média do ano suficiente?}
    C -- sim --> P[Aprovado]
    C -- não --> D{Há recuperação final?}
    D -- sim --> E[Em recuperação final]
    E -- nota suficiente --> P
    E -- nota insuficiente --> G[Reprovado por nota]
    D -- não --> G
    G --> H{Conselho aprova?}
    H -- sim --> I[Aprovado pelo conselho]
    H -- não --> G
```

| Regra | Comportamento |
|---|---|
| Para apurar | Todos os diários da turma fechados (`results_pending` lista o que falta). |
| RN-ACA-001 | Frequência do ano em horas-aula, somadas as disciplinas que contam. Truncada em duas casas: 74,99% não vira 75%. |
| Educação Infantil | O aluno sempre conclui o período. |
| Recuperação final | Regra do sistema de avaliação, com nota mínima própria. Só recebe nota quem ficou abaixo da média do ano. |
| RN-ACA-004 | O conselho aprova com motivo; a nota não muda. Reprovação por frequência só entra se `academic.council_overrides_attendance` estiver ligado. |
| Ata | PDF gerado a cada registro do conselho, arquivado com versões. |
| Publicar | Exige situação definida para todos (`results_undefined`). Refaz a conta, congela e avisa só quem mudou. |
| Publicado | Etapas não podem ser reabertas (`result_published`). A Direção reabre o resultado com justificativa. |
| Boletim | Só etapas fechadas; o resultado final aparece depois da publicação. O aviso sai uma vez, quando a última disciplina da turma fecha a etapa. |
| Histórico | Usa o nome civil, reúne os anos na escola e os cursados fora, e guarda cada versão emitida. |
| Rematrícula | Aluno reprovado repete a série na proposta. |
| Inadimplência | Não bloqueia boletim nem histórico. |

## 7. Telas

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
| Resultados e turma | `/app/academico/resultados`, `/app/academico/resultados/{turma}` |
| Conselho de classe (T-141) | `/app/academico/resultados/{turma}/conselho` |
| Recuperação final | `/app/professor/turmas/{id}/recuperacao-final`, `/app/academico/diarios/{id}/recuperacao-final` |
| Histórico escolar (T-142) | `/app/academico/historico/{aluno}` |
| Alertas de faltas | `/app/academico/alertas` |
| Notas, boletim e frequência no portal (T-403, T-404) | `/portal/academico` |

O gráfico de desempenho usa a média de cada aluno nas etapas fechadas, em porcentagem da nota máxima, para somar escalas diferentes. As faixas são 90% ou mais, de 70% a 89%, de 50% a 69% e abaixo de 50%. Elas servem para leitura rápida e não mudam a nota de aprovação da escola. A frequência conta horas-aula, e a falta justificada também conta como falta.

Quem tem só o perfil Professor entra direto em "Hoje". O painel de início da Direção mostra os alunos perto do limite de faltas (alertas dos últimos 7 dias), as aulas sem chamada e os diários com fechamento atrasado.

## 8. LGPD

- O motivo da falta pode citar saúde: é classificado como sensível, não entra na auditoria e só aparece a quem escreve no diário.
- O professor vê a orientação de adaptação em sala, nunca o diagnóstico.
- O push de alerta não traz o nome do aluno, porque aparece com a tela bloqueada. O e-mail traz.
- Responsável com restrição judicial de acesso não recebe alerta nem vê a frequência.

- O parecer descritivo é sensível: o texto só aparece a quem escreve no diário; a auditoria registra que mudou, sem o conteúdo.
- O aviso de correção não traz a nota; o push também não traz o nome do aluno.
- O aviso de resultado final não diz se o aluno foi aprovado: a família vê no portal.
- A ata do conselho e o registro da reunião são sensíveis. A emissão de boletim com parecer pela escola fica na auditoria.

## 9. Limitações

- O [quadro de horários](horarios.md) aparece em "Hoje", mas não cria a aula no diário.
- Sem uso offline: a chamada exige internet.
- As notas não acompanham o aluno que troca de turma no meio da etapa: o novo professor lança ou dispensa.
- Conselho de classe só no fim do ano, não por etapa.
- Histórico emitido um aluno por vez; boletins saem por turma.
- Dependência, progressão parcial, coeficiente de rendimento (RN-ACA-010) e regras do ensino superior não estão implementados.
- O aluno que falta à recuperação final precisa receber uma nota do professor.

## 10. Calendário de provas

A gestão marca as provas em `/app/calendario`; as publicadas aparecem no portal (RF-ACA-019, HU-ACA-007).

| Regra | Comportamento |
|---|---|
| Cadastro | Um nome e uma data por disciplina da turma. Ou entram todas, ou nenhuma. |
| Data | Precisa ser letiva e estar em período não encerrado (`not_school_day`, `period_closed`). |
| Repetição | Mesma disciplina, data e nome: `409 exam_duplicate`. |
| Rascunho | Só quem tem `academic.exam.manage` vê. |
| Portal | Só provas das turmas em que o aluno está na data da prova, com matrícula ativa. |
| Auditoria | Cadastro, alteração, publicação e remoção. |
| Aviso | E-mail e push ao aluno e aos responsáveis com acesso ao portal quando a prova é publicada, muda (nome, data, horário ou matéria) ou sai do calendário. |
| Repetição do aviso | Uma mensagem por aluno e operação, com todas as provas dele. Salvar sem mudar nada não avisa. |
| Quem não recebe | Vínculo com acesso restrito, matrícula não ativa e quem desligou a categoria "Calendário de provas". Rascunho e prova passada não geram aviso. |

**Decisão:** a prova (`Exam`) é separada da avaliação do diário (`Assessment`). A avaliação tem peso e nota, é do professor e pode nem ter data; a prova é um aviso da escola à família. Marcar a prova não cria a avaliação no diário.

O push não traz nome nem disciplina, porque aparece com a tela bloqueada. O evento é `ExamCalendarChanged`.

**Limites atuais:** cada alteração salva gera uma mensagem; não há agrupamento de várias edições seguidas. Quem não tem acesso ao portal não é avisado. Se um feriado for cadastrado depois sobre o dia de uma prova, ela não muda sozinha.
