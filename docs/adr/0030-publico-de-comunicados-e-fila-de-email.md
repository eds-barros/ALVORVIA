# ADR-0030: Resolver o público na publicação e entregar e-mails por fila própria

| Campo | Valor |
|---|---|
| Status | Aceito |
| Data | 2026-12-20 |
| Decisores | Arquitetura; Product Owner (público e permissões **A VALIDAR**) |
| Requisitos relacionados | RF-COM-001, RF-COM-002, RF-COM-003, RF-PLT-004, ADR-0005, ADR-0009 |

## Contexto

O comunicado segmentado (RF-COM-001) precisa de dois registros fiéis: quem o recebeu e quem confirmou a leitura. O público muda com o tempo: perfis são atribuídos e revogados, e professores são alocados e desalocados. O e-mail (RF-COM-002) depende de um provedor externo (Amazon SES), sujeito a falhas transitórias e a limites de envio, e o endereço é dado pessoal.

## Decisão

1. **Público resolvido na publicação.** O comunicado guarda só os filtros: unidades, perfis e turmas. Na publicação, o público vira linhas de `AnnouncementRecipient`. O cálculo usa membros ativos do tenant com atribuição vigente dos perfis nas unidades; com turmas, restringe aos professores alocados. Depois de publicado, o comunicado não muda; para corrigir, arquiva-se e publica-se outro.
2. **Fila de e-mail no banco do tenant.** A publicação grava uma `EmailDelivery` por destinatário que não desligou o canal, na mesma transação. Após o commit, uma tarefa Celery envia o lote. Uma varredura periódica (`EMAIL_SWEEP_SECONDS`, 60 s) reprocessa pendentes; a linha passa a `failed` após 5 tentativas. O endereço não é gravado: é lido no envio, e quem deixou de ser membro ativo é descartado (`skipped`).
3. **Provedor por configuração.** A porta `EmailProvider` usa o `EMAIL_BACKEND` do Django: SMTP do SES em produção, Mailpit ou console no ambiente local e `locmem` nos testes.

```mermaid
sequenceDiagram
    participant D as Direção
    participant API as API (communication)
    participant DB as Schema do tenant
    participant W as Worker Celery
    participant SES as Amazon SES (SMTP)
    D->>API: POST /announcements/{id}/publish/
    API->>DB: AnnouncementRecipient + EmailDelivery (mesma transação)
    API-->>D: 200 (recipients_total)
    API->>W: send_pending_emails (on_commit)
    W->>DB: lote pendente (SKIP LOCKED)
    W->>SES: envio por destinatário ativo
    W->>DB: sent / skipped / failed
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Fila própria `EmailDelivery` (escolhida)** | Histórico por destinatário; reprocessamento sem perder envios; sem PII no broker | Uma tabela a mais por tenant |
| Evento de domínio no outbox (ADR-0005) com handler de e-mail | Reaproveita a infraestrutura | Um evento por destinatário infla o outbox; payload do evento não pode ter dados pessoais |
| Enviar direto da tarefa, sem tabela | Simples | Sem rastro do que foi enviado; falha no meio do lote perde ou duplica envios |
| Biblioteca `django-ses` (API do SES) | Métricas nativas | Dependência extra; o SMTP do SES atende ao volume do MVP |

## Consequências

**Positivas**

- Relatório de leitura e de confirmação fiel ao momento da publicação.
- Troca de provedor sem mudança de código.

**Negativas / custos**

- Quem entra no público depois da publicação não recebe o comunicado (comportamento **A VALIDAR**).
- O limite de 20.000 destinatários por comunicado protege a transação de publicação; públicos maiores exigem processamento em lotes.

**Ações decorrentes**

- Domínio verificado no SES (DKIM e SPF) e saída do sandbox antes do piloto.
- Push (Web Push com VAPID) no C3.2, com a mesma preferência por canal: entregue com `PushDelivery` na mesma tarefa ([portal.md](../modulos/portal.md#5-notificacoes-push-rf-com-002)).
- Alunos e responsáveis no público quando houver matrícula (C4) e portal (C3.2).

## Referências

- [docs/modulos/comunicacao.md](../modulos/comunicacao.md)
- [ADR-0009](0009-integracoes-portas-adaptadores.md)
