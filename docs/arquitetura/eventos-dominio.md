# Eventos de Domínio

Decisão: [ADR-0005](../adr/0005-eventos-de-dominio-outbox.md).

## 1. Objetivo

Desacoplar módulos para efeitos colaterais (ex.: matrícula confirmada → gerar parcelas), com garantia de que **nenhum evento se perde** e **nenhum evento é publicado se a transação de origem falhar**.

## 2. Mecanismo: outbox transacional + Celery

```mermaid
sequenceDiagram
    autonumber
    participant S as enrollment.services.confirm_enrollment
    participant DB as Schema do tenant
    participant D as core.outbox.dispatcher (Celery)
    participant H as finance.events.handlers

    S->>DB: BEGIN
    S->>DB: UPDATE enrollment SET status='active'
    S->>DB: INSERT core_outbox_event (EnrollmentConfirmed, payload)
    S->>DB: COMMIT
    S-->>D: on_commit → enfileira dispatch(event_id, schema)
    D->>DB: SELECT ... FOR UPDATE SKIP LOCKED
    D->>H: enfileira handler por assinante (fila do módulo)
    H->>DB: INSERT core_inbox (event_id, handler) — idempotência
    H->>DB: gera parcelas
    D->>DB: marca evento como despachado
```

Componentes (em `apps/core/events/`):

| Componente | Responsabilidade |
|---|---|
| `DomainEvent` | Dataclass base imutável: `event_id` (UUIDv7), `event_type`, `version`, `occurred_at`, `tenant_id`, `actor_id`, `correlation_id`, `payload` |
| `publish(event)` | Grava no `OutboxEvent` **dentro da transação corrente** (falha se não houver transação) e agenda despacho via `transaction.on_commit` |
| `OutboxEvent` | Tabela por tenant: evento serializado, status (`pending`, `dispatched`, `failed`), tentativas |
| Dispatcher | Tarefa Celery que lê eventos pendentes, resolve assinantes no registro e enfileira um handler por assinante |
| Varredura | Tarefa periódica (1 min) que reprocessa eventos `pending` antigos (cobre falha entre commit e enfileiramento) |
| `InboxRecord` | Registro (`event_id`, `handler`) com unique constraint; garante processamento **exatamente uma vez por handler** |
| `@subscribe("EnrollmentConfirmed")` | Decorador de registro de handler no módulo consumidor |

Garantias e regras:

- Entrega **pelo menos uma vez** + inbox = efeito **exatamente uma vez** por handler.
- Ordem garantida apenas por agregado quando necessário (campo `aggregate_id` + `sequence`); handlers não devem depender de ordem global.
- Handler com falha: retentativas com backoff exponencial (máx. 8); depois, `failed` + alerta + reprocessamento manual por comando.
- Eventos são **contratos versionados**: mudança incompatível cria `version=2`; o publicador mantém a versão antiga enquanto houver assinante.
- Payload contém identificadores e dados mínimos; **sem dados pessoais sensíveis** (o consumidor busca pelo `interfaces.py` do dono, se autorizado).
- Retenção do outbox/inbox: 30 dias após despacho, depois expurgo.

## 3. Catálogo inicial (R1)

| Evento | Publicador | Assinantes | Efeito |
|---|---|---|---|
| `TenantProvisioned` | platform | identity, communication | Convite ao Administrador |
| `UserRolesChanged` | access | identity | Invalida cache de permissões e sessões, se necessário |
| `PersonCreated` / `PersonUpdated` | people | portal, imports | Atualização de projeções |
| `StudentReachedMajority` | people | communication, enrollment | Tarefa de revisão de vínculos (RN-CAD-003) |
| `GuardianshipChanged` | people | access, portal | Recalcula escopo ABAC do responsável |
| `PreEnrollmentSubmitted` | enrollment | communication | Notifica Secretaria |
| `EnrollmentConfirmed` | enrollment | finance, academic, platform | Gera parcelas (RN-FIN-002), inclui aluno nos diários, atualiza contagem de alunos ativos (RN-PLT-001) |
| `EnrollmentTransferred` | enrollment | academic, finance | `scope=internal` move o aluno de turma; `external` encerra; recálculo financeiro. Leva `effective_date` |
| `EnrollmentCancelled` / `EnrollmentLocked` | enrollment | finance, academic, platform | Política de parcelas (RN-MAT-005), encerra diários |
| `EnrollmentResumed` | enrollment | finance, academic, platform | Reingresso após trancamento: retoma parcelas e diários |
| `ContractSigned` | enrollment | — (sem assinante até o momento) | O PDF assinado já é arquivado pela própria matrícula, antes do evento |
| `ReportCardAvailable` | academic | communication | Boletim da etapa disponível, quando a última disciplina da turma fecha. Um por aluno, uma única vez |
| `FinalResultPublished` | academic | communication | Resultado final publicado ou corrigido. Um por aluno cuja situação mudou; não leva a situação. A rematrícula consulta o resultado pela porta `AcademicOutcomePort`, sem evento |
| `StageGradesChanged` | academic | communication | Resultado alterado depois de reabrir uma etapa fechada: avisa o aluno e a família (RN-ACA-007). Um por aluno; leva disciplina e etapa, sem a nota |
| `ExamCalendarChanged` | academic | communication | Provas publicadas, alteradas ou retiradas do calendário: avisa o aluno e a família. Um por aluno e operação; leva disciplina, nome, data e horário das provas, sem o nome do aluno |
| `AttendanceThresholdReached` | academic | communication | Alerta de faltas à Direção e à família por e-mail e push (RN-ACA-009). Um por matrícula e percentual; leva IDs e o percentual, sem nomes |
| `InstallmentsGenerated` | finance | communication | Envio de carnê. Não implementado: as cobranças saem uma a uma, antes do vencimento (ADR-0041) |
| `PaymentReceived` | finance | communication | Avisa quem paga que a parcela foi quitada (C6.3) |
| `InstallmentOverdue` | — | — | **Não criado** (ADR-0042). A régua é uma rotina horária que usa a interface da Comunicação, e o bloqueio da rematrícula consulta as parcelas pela porta `FinancialStandingPort` |
| `DataSubjectRequestOpened` | privacy | communication | Avisa o Encarregado; sem ninguém no perfil, o Administrador. Leva protocolo e prazo, sem nomes |
| `DataSubjectRequestClosed` | privacy | communication | Avisa quem pediu que há resposta. Leva só o protocolo |
| `DataSubjectErasureApproved` | — | — | **Não criado** (ADR-0044). A eliminação é síncrona e atômica, pelo registro `core.personal_data` |
| `ImportCompleted` | imports | communication | Relatório ao Administrador |

## 4. Quando usar evento e quando usar interface síncrona

| Situação | Mecanismo |
|---|---|
| Preciso de um dado de outro módulo para decidir agora (ex.: matrícula verifica vagas da turma) | `interfaces.py` síncrono |
| Preciso validar algo que bloqueia a operação (ex.: rematrícula verifica débitos) | `interfaces.py` síncrono |
| Outro módulo precisa reagir a um fato consumado (ex.: gerar parcelas) | Evento |
| Notificações, projeções, integrações externas | Evento |
