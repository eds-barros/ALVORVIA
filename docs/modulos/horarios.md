# Quadro de horários (ciclo C10.4)

App `apps.scheduling`, no schema do tenant. Faz parte do módulo contratado `academic`.

- Requisitos: RF-ACA-012, RN-ACA-011.
- Decisão: [ADR-0056](../adr/0056-quadro-de-horarios-por-versao-com-professor-da-alocacao.md) (Proposto).
- Modelo de dados: [dados/modulos/scheduling.md](../dados/modulos/scheduling.md). Dicionário: [dados/dicionario/scheduling.md](../dados/dicionario/scheduling.md).

## 1. O que foi entregue

| Entrega | API (`/api/v1/scheduling/`) | Tela |
|---|---|---|
| Horários de aula por unidade | `bell-schedules/`, `bell-schedules/{id}/` | `/app/academico/horarios/configuracao` |
| Turmas com a situação do quadro | `classes/` | `/app/academico/horarios` |
| Montagem, vigência e versões | `classes/{id}/`, `timetables/`, `timetables/{id}/`, `/cells/`, `/publish/` | `/app/academico/horarios/{id}` |
| Semana de um professor ou sala | `week/` | `/app/academico/horarios/consulta` |
| Horário do professor | `my-week/` | `/app/professor` (hoje) e `/app/professor/horario` |
| Horário do aluno | `portal/students/{id}/` | `/portal/academico` |

No ensino superior, o quadro é da oferta (turma-disciplina sem turma-base).

## 2. Situações

```mermaid
stateDiagram-v2
    [*] --> Rascunho
    Rascunho --> [*]: descartar
    Rascunho --> Publicado: publicar sem conflito
    Publicado --> Publicado: nova versão encerra na véspera
    Publicado --> Substituído: nova versão começa antes ou no mesmo dia
```

## 3. Regras

- **Um rascunho por turma.** Com os mesmos horários de aula do quadro publicado, o rascunho já vem com as aulas atuais.
- **Vigência** dentro do período letivo. Sem data de fim, vale até o fim do período. Período encerrado não aceita mudança.
- **Conflito** (RN-ACA-011): mesmo professor ou mesma sala em horas que se cruzam, no mesmo dia da semana e em datas em que os dois quadros e a alocação valem. O nome da outra turma só aparece a quem tem acesso à unidade dela.
- **Sala:** sem escolha, vale a da turma. Sala excluída do cadastro volta à da turma.
- **Turma dividida:** até quatro disciplinas no mesmo horário.
- **Sem professor alocado:** a aula pode ser publicada e aparece como "Sem professor" para a gestão.
- **Hoje, do professor:** só aparece em dia letivo do calendário.
- **Auditoria:** cadastro de horários, abertura, data, publicação, substituição e descarte. A edição de cada aula do rascunho não é auditada, porque ainda não vale para ninguém.

## 4. Códigos de erro

| Código | Quando |
|---|---|
| `timetable_conflict` | Publicar com conflito |
| `timetable_empty` | Publicar sem aulas |
| `timetable_draft_exists` | Segundo rascunho da turma |
| `timetable_already_published` | Alterar ou descartar quadro publicado |
| `bell_schedule_in_use` | Mudar ou excluir horários em uso |
| `slot_in_use` | Retirar horário que tem aula |
| `section_not_in_class`, `room_unavailable`, `outside_period`, `period_closed` | Dados inválidos da aula ou da vigência |

## 5. Limitações

- Sem geração automática do quadro nem cadastro de disponibilidade do professor.
- Sem turmas juntas na mesma aula: contam como conflito de professor.
- A disciplina dada por dois professores aparece com os dois, sem dizer qual dá cada aula.
- Ninguém é avisado quando o quadro é publicado ou muda, nem quando uma alocação cria conflito (DT-21).
- Não compara as aulas da semana com a carga da matriz: a tela só mostra o total.
- Sem impressão nem exportação.
- O diário não é preenchido a partir do quadro.

## 6. Testes

`apps/scheduling/tests/test_timetable_api.py`, `frontend/src/components/__tests__/timetable.test.tsx` e `e2e/aparencia.spec.ts`.
