# ADR-0005: Comunicar módulos por eventos de domínio com outbox transacional

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | Seção 9.2 do prompt-mestre; RN-FIN-002; RN-MAT-005 |

## Contexto

Módulos precisam reagir a fatos de outros (matrícula confirmada → parcelas). Sinais síncronos do Django acoplam e executam na mesma transação; publicar direto no broker após o commit pode perder eventos se o processo cair.

## Decisão

Eventos são dataclasses versionadas publicadas por `core.events.publish()`, que grava em `OutboxEvent` **na mesma transação** da alteração. Um despachante Celery entrega a handlers registrados por `@subscribe`; cada handler registra `InboxRecord` para idempotência. Detalhes em [eventos-dominio.md](../arquitetura/eventos-dominio.md).

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Django signals | Nativo, simples | Síncrono, acoplado, sem garantia após commit, difícil rastrear |
| Celery direto em `on_commit` | Simples | Evento perdido se o processo cair entre commit e enfileiramento |
| Broker dedicado (Kafka/SNS+SQS) | Escala, replay | Complexidade e custo desnecessários para monólito |
| **Outbox + Celery + inbox** | Sem perda, idempotente, sem nova infraestrutura | Latência de segundos; tabelas extras por tenant |

## Consequências

**Positivas**

- Consistência eventual confiável entre módulos
- Caminho natural para extrair módulos (outbox → broker externo)

**Negativas / custos**

- Efeitos de eventos não são imediatos (UI deve tolerar)
- Handlers obrigatoriamente idempotentes

**Ações decorrentes**

- Implementar `core.events` na Fundação
- Monitorar eventos `failed` e idade de pendentes

## Referências

- Chris Richardson, padrão *Transactional Outbox*
