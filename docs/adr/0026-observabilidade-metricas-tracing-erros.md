# ADR-0026: Instrumentar com OpenTelemetry, coletar pelo ADOT na AWS e capturar erros no Sentry, condicionado à validação de LGPD

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-18 |
| Decisores | Arquitetura, Segurança, Encarregado de dados (DPO) |
| Requisitos relacionados | RNF-OBS-01, RNF-OBS-02, RNF-OBS-03, RNF-SEG-05, RNF-LGPD-*; ADR-0008, ADR-0021, ADR-0025 |

## Contexto

A visão geral e o C4 já citam structlog, OpenTelemetry, Prometheus, Grafana e Sentry, mas nenhum ADR fixou a implementação (DT-03). O estado atual:

- **Logs (RNF-OBS-01).** Logs JSON com `request_id`, `correlation_id`, `actor_id` e `tenant_schema`, mascarando CPF, e-mail e segredos. O BFF propaga o `X-Request-ID` em todas as chamadas à API.
- **Log por requisição (C1B.2).** Cada requisição gera uma linha `http_request` com método, **padrão** da rota, status e duração. Assim já é possível medir latência e taxa de erro no CloudWatch Logs Insights.
- **Não existem:** métricas dedicadas, tracing distribuído, captura de erros com contexto nem alertas de SLO (RNF-OBS-02/03).

Restrições:

- Os dados incluem menores de idade. Qualquer envio a terceiros fora da AWS sa-east-1 é transferência internacional (LGPD, art. 33) e precisa de base legal e contrato.
- A infraestrutura é ECS Fargate sem nós próprios (ADR-0008). Um Prometheus autogerido exigiria serviço, disco e alta disponibilidade.
- Equipe pequena: a solução precisa de pouca operação.

## Decisão (proposta)

1. **Instrumentação neutra.** SDK do OpenTelemetry em todo o código, sem API de fornecedor:
    - Django e Celery: `opentelemetry-instrumentation-django`, `-psycopg`, `-redis` e `-celery`;
    - Next.js: `instrumentation.ts` com `@vercel/otel` ou o SDK Node;
    - propagação W3C `traceparent` do BFF para a API;
    - `trace_id` gravado nos logs (fecha a parte pendente do RNF-OBS-01).
2. **Coleta na AWS.** Um contêiner *sidecar* do AWS Distro for OpenTelemetry (ADOT) em cada tarefa ECS envia:
    - traces ao **AWS X-Ray**;
    - métricas ao **Amazon Managed Service for Prometheus**, com painéis no **Amazon Managed Grafana**.

    Tudo em sa-east-1, onde disponível: **A VALIDAR** a disponibilidade regional do Managed Prometheus e do Managed Grafana.
3. **Métricas mínimas:**
    - latência e status por rota (histograma);
    - tarefas Celery por fila e estado, mais a idade da mais antiga;
    - outbox pendente;
    - falhas de login e bloqueios;
    - recusas de refresh (ADR-0025).

    O atributo `tenant` só entra em métricas de baixa cardinalidade agregadas. Rotas usam o padrão, nunca o caminho concreto.
4. **Erros: Sentry**, condicionado à aprovação do DPO:
    - `send_default_pii=False`;
    - `before_send` reaproveitando o mascaramento de `apps/core/logging.py`;
    - tag `tenant`, sem `user.email`;
    - *session replay* desligado;
    - região de dados e contrato **A VALIDAR**.

    Se o envio não for aprovado, a alternativa é: erros só nos logs, mais alarmes do CloudWatch sobre `level=error` (linha 2 da tabela abaixo).
5. **Alertas de SLO.** Alarmes do CloudWatch/Grafana para:
    - taxa de 5xx;
    - p95 de latência;
    - fila Celery parada.

    Os limiares dependem dos SLOs, que são **A VALIDAR**.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **OTel + ADOT + X-Ray/Managed Prometheus/Grafana + Sentry condicionado (recomendada)** | Instrumentação neutra (troca de destino sem mudar código); dados de telemetria na AWS; pouca operação; Sentry dá agrupamento e contexto de erros que os logs não dão | Custo variável por volume (A VALIDAR); Sentry depende de validação de LGPD |
| Somente AWS nativo (CloudWatch EMF, X-Ray, alarmes), sem Sentry | Nenhum dado sai da AWS; contrato único | Agrupamento de erros fraco; painéis menos flexíveis |
| Prometheus, Grafana, Tempo e Loki autogeridos no ECS | Sem custo de licença; controle total | Operação de armazenamento, HA e atualizações para uma equipe pequena; contraria o ADR-0008 |
| SaaS completo (Datadog, New Relic) | Tudo integrado | Custo alto por host/volume; todos os sinais saem da AWS (LGPD) |

## Consequências

**Positivas**

- RNF-OBS-01 a 03 atendidos com instrumentação que não prende o projeto a um fornecedor.
- Correlação ponta a ponta: navegador → BFF → API → Celery, por `trace_id` e `request_id`.

**Negativas / custos**

- Novas dependências e um *sidecar* por tarefa: mais memória por tarefa e mais custo.
- Custo variável de X-Ray, Managed Prometheus e Sentry. A amostragem de traces começa em 10% e cobre 100% dos erros.

**Ações decorrentes**

- DPO: validar o envio de erros ao Sentry (região, contrato, dados enviados).
- Definir SLOs (disponibilidade, p95) e o orçamento de observabilidade.
- Implementar em ciclo próprio, antes do primeiro ambiente com usuários reais (Etapa 8). O log `http_request` (C1B.2) é a medida provisória.

## Referências

- `backend/apps/core/middleware.py::RequestContextMiddleware`, `apps/core/logging.py`
- `docs/arquitetura/visao-geral.md` (RNF-OBS-*), `docs/arquitetura/c4.md`
- OpenTelemetry Semantic Conventions (HTTP); AWS Distro for OpenTelemetry; LGPD, arts. 33 a 36
