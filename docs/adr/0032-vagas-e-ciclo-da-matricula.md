# ADR-0032: Reservar vaga na matrícula pendente e efetivar com evento de domínio

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-24) |
| Data | 2026-12-21 |
| Decisores | Arquitetura, Product Owner, Secretaria |
| Requisitos relacionados | RF-MAT-005, RF-MAT-012, RN-MAT-001, RN-MAT-006, RN-MAT-008, ADR-0005 |

## Contexto

A matrícula (C4.1) precisa controlar vagas sem corrida entre duas secretárias matriculando ao mesmo tempo e precisa avisar o Financeiro e o Acadêmico quando o aluno passa a estudar. As exigências de documentos e de contrato (RN-MAT-006) chegam na C4.2.

## Decisão

1. **Ciclo:** `pending` → `active`, com saída por `cancelled` (antes de efetivar). Trancamento, transferência e cancelamento de matrícula ativa entram como movimentações na C4.4.
2. **Vaga reservada já na matrícula pendente.** Ocupam vaga as matrículas `pending`, `active` e `locked`. A contagem é feita com a linha da turma travada (`SELECT ... FOR UPDATE`, via `curriculum.interfaces.lock_class_group`).
3. **Vaga excedente (RN-MAT-001):** só com a permissão `enrollment.capacity.override` na unidade e com justificativa. O registro fica marcado (`over_capacity`) e auditado.
4. **Unicidade (RN-MAT-008):** índice único parcial em `(aluno, curso, série, período, unidade)` para as situações que ocupam vaga, além da checagem no service.
5. **Efetivação:** o aluno passa a `active`, entra em todas as turmas-disciplina não canceladas da turma (`SectionEnrollment`) e o evento `EnrollmentConfirmed` é publicado no outbox (ADR-0005). O payload leva só identificadores.
6. **Sem dados do responsável no evento:** o Financeiro busca o responsável financeiro pelo id.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Reservar a vaga na pendente (escolhida)** | A secretaria vê a ocupação real; sem surpresa na efetivação | Pendentes esquecidas seguram vagas (mitigado pelo painel de início, que lista as pendentes) |
| Contar só as ativas | Mais vagas aparentes | A efetivação pode falhar por falta de vaga depois de todo o atendimento |
| Contador de vagas na turma | Leitura barata | Duplica estado e diverge com cancelamentos |

## Consequências

- O Financeiro (C6) consome `EnrollmentConfirmed` para gerar parcelas; até lá o evento fica no outbox, sem handler.
- RN-MAT-006 bloqueia a efetivação desde a C4.2 ([ADR-0033](0033-contrato-por-modelo-e-assinatura-assincrona.md)). A efetivação continua manual, pela Secretaria, também depois da assinatura.
- A efetivação confere de novo o cadastro do aluno e o responsável financeiro, que podem ter mudado desde o registro.
- Prazo para expirar pendentes: **A VALIDAR**.
