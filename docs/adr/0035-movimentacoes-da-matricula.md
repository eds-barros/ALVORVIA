# ADR-0035: Registrar movimentações imutáveis com data de efetivação e manter a mesma matrícula na transferência interna

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-24 |
| Decisores | Arquitetura, Product Owner, Secretaria, Financeiro |
| Requisitos relacionados | RF-MAT-009, RF-MAT-010, RF-FIN-014, RN-MAT-001, RN-MAT-004, RN-MAT-005, HU-MAT-005, ADR-0005, ADR-0032 |

## Contexto

Depois de efetivada, a matrícula muda: troca de turma, turno ou unidade, trancamento, reingresso, cancelamento e saída para outra escola. A HU-MAT-005 pede data de efetivação, que pode ser futura, e a RN-MAT-005 pede um evento com essa data para o Financeiro. O módulo financeiro (C6) e o diário (C5) ainda não existem.

## Decisão

1. **Um registro por movimentação** (`EnrollmentMovement`), sem edição. Erro se corrige com outra movimentação.
2. **A transferência interna mantém a mesma matrícula.** Ela muda de turma e, se for o caso, de unidade e período. O contrato, o responsável financeiro e o histórico continuam ligados a ela. Só vale para a **mesma série e curso**, em período simultâneo.
3. **Data até hoje aplica na hora; data futura fica agendada.** Uma tarefa de hora em hora aplica o que venceu. Só saídas (trancamento, cancelamento e transferência externa) podem ser agendadas, porque entrar em turma depende das vagas do dia.
4. **Uma movimentação agendada por vez**, garantida por índice único. Ela pode ser desfeita até ser aplicada.
5. **O evento sai na aplicação**, e não no registro: `EnrollmentTransferred` (`internal` ou `external`), `EnrollmentLocked`, `EnrollmentResumed` e `EnrollmentCancelled`. O evento leva a data e IDs, sem motivo nem nomes.
6. **A política de parcelas** (cancelar, manter ou proporcionalizar) fica no Financeiro (C6), que assina os eventos. Nenhum parâmetro sem efeito foi criado agora.
7. **Trancada continua ocupando a vaga**, como no ADR-0032.
8. **O contrato assinado é preservado** como histórico. Só o que ainda está em andamento é cancelado.

```mermaid
stateDiagram-v2
    active --> active: transferência interna
    active --> locked: trancamento
    locked --> active: reingresso
    active --> transferred: transferência externa
    locked --> transferred: transferência externa
    active --> cancelled: cancelamento
    locked --> cancelled: cancelamento
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Mesma matrícula na transferência interna (escolhida)** | Contrato e parcelas não mudam de dono; uma matrícula por aluno e período | A turma atual muda; a anterior fica só no histórico |
| Encerrar e criar outra matrícula | Cada matrícula tem uma só turma | Exige novo contrato e efetivação; duplica o vínculo financeiro |
| Publicar o evento ao agendar | O Financeiro se antecipa | Desfazer exigiria evento de estorno |
| Só data atual | Mais simples | Não atende ao cenário da HU-MAT-005 |

## Consequências

- Até o C6, cancelar ou trancar **não altera cobrança**: não há parcelas no sistema.
- Data passada é aceita a partir da última movimentação ou da efetivação. No C5, será preciso tratar aulas e notas já lançadas nesse intervalo.
- Na transferência entre unidades, a unidade principal do aluno acompanha a mudança, e a unidade de origem deixa de ver a matrícula; a movimentação continua na lista dela.
- **A VALIDAR:** trancamento na educação básica, em especial na idade de escolaridade obrigatória (Jurídico); texto e assinatura da declaração de transferência (Secretaria/Regulatório); necessidade de aditivo ou distrato do contrato (Jurídico); prazo máximo de trancamento; se a vaga trancada deve continuar reservada.
