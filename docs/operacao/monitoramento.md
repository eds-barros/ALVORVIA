# Monitoramento e alarmes

| Campo | Valor |
|---|---|
| Requisitos | RNF-OBS-01, RNF-OBS-02, RNF-OBS-03 |
| Decisão | [ADR-0026](../adr/0026-observabilidade-metricas-tracing-erros.md) |
| Código | `apps/core/telemetry.py`, `apps/core/health_report.py`, `infra/terraform/modules/monitoring` |

## 1. De onde vêm os sinais

```mermaid
flowchart LR
    API[API] -->|http_request| L[CloudWatch Logs]
    W[Workers] -->|system_health a cada 5 min| L
    L --> M[Métricas] --> A[Alarmes]
    ALB[ALB] --> A
    RDS[RDS e Redis] --> A
    A --> S[SNS] --> E[E-mail do plantão]
    API -.->|OTLP, quando ligado| O[Coletor OpenTelemetry]
    W -.-> O
```

- **Logs:** JSON, com `request_id`, `actor_id`, `tenant_schema` e `trace_id`. Não têm CPF, e-mail, senha, URL com busca nem IP.
- **Relatório de saúde:** a tarefa `report_health` soma, em todas as escolas, o que está parado. A **falta** do relatório também é um alarme.
- **Rastreamento e métricas:** ficam desligados até existir `OTEL_EXPORTER_OTLP_ENDPOINT` (seção 5).

## 2. Alarmes

O nome completo começa com `alvorvia-<amb>-`. Os limites são iniciais; os SLOs seguem **A VALIDAR**.

| Alarme | Dispara quando | Gravidade | O que fazer |
|---|---|---|---|
| `api-fora`, `web-fora` | Nenhuma tarefa responde ao ALB por 3 min | S1 | [Sistema fora](incidentes.md#1-sistema-fora-do-ar) |
| `api-erros-5xx` | Mais de 1% das requisições com 5xx, com 50 ou mais em 5 min | S2 | [Sistema fora](incidentes.md#1-sistema-fora-do-ar) |
| `api-lentidao` | Mais de 5% das requisições acima de 800 ms | S2 | [Lentidão](incidentes.md#2-lentidao) |
| `tarefas-paradas` | Sem relatório de saúde por 15 min | S2 | [Tarefas paradas](incidentes.md#3-tarefas-paradas) |
| `saude-queue_depth` | Mais de 1.000 tarefas à espera | S2 | [Tarefas paradas](incidentes.md#3-tarefas-paradas) |
| `saude-outbox_stuck` | Evento pendente há mais de 15 min | S2 | [Tarefas paradas](incidentes.md#3-tarefas-paradas) |
| `saude-outbox_failed` | Evento que esgotou as tentativas | S2 | [Evento com falha](incidentes.md#4-evento-com-falha) |
| `saude-emails_stuck` | E-mail pendente há mais de 30 min | S3 | [Tarefas paradas](incidentes.md#3-tarefas-paradas) |
| `saude-audit_default_rows` | Auditoria fora da partição do mês | S3 | [Partição da auditoria](incidentes.md#5-particao-da-auditoria) |
| `saude-probe_errors` | Uma verificação falhou em alguma escola | S3 | Procurar `system_health.probe_failed` nos logs |
| `erros-no-log` | Mais de 10 erros em 5 min | S3 | Seção 3 |
| `banco-cpu`, `banco-connections` | CPU acima de 80%, ou 80% das conexões, por 15 min | S2 | [Lentidão](incidentes.md#2-lentidao) |
| `banco-storage` | Menos de 10 GB livres | S1 | [Banco sem espaço](incidentes.md#6-banco-sem-espaco) |
| `redis-memoria` | Mais de 75% da memória | S2 | [Tarefas paradas](incidentes.md#3-tarefas-paradas) |
| `email-devolucoes`, `email-spam` | Devoluções em 5% ou queixas de spam em 0,1% | S2 | Pause comunicados em massa e corrija os endereços que devolvem: acima disso, a AWS pode suspender o envio |
| Aviso do AWS Backup | Uma cópia falhou | S2 | [Backup](backup-e-restauracao.md#6-se-a-copia-diaria-falhar) |

Para receber os avisos, informe `TF_VAR_alert_emails` ao aplicar o Terraform e confirme a inscrição no e-mail da AWS. Os endereços não vão para o repositório.

## 3. Consultas úteis

No CloudWatch Logs Insights, no grupo `/alvorvia/alvorvia-<amb>/api`:

```text
# Rotas mais lentas da última hora
filter event = "http_request"
| stats count() as total, pct(duration_ms, 95) as p95, max(duration_ms) as pior by route
| sort p95 desc | limit 20

# Erros por rota e escola
filter event = "http_request" and status >= 500
| stats count() as erros by route, tenant_schema | sort erros desc

# Tudo sobre uma requisição (cabeçalho X-Request-ID da resposta, ou tela de Auditoria)
filter request_id = "<código>" | sort @timestamp
```

## 4. Ver a situação agora

Em uma tarefa avulsa com a imagem da API:

```bash
python manage.py health_report
```

```json
{
  "outbox_failed": 0,
  "outbox_stuck": 0,
  "audit_default_rows": 0,
  "emails_stuck": 0,
  "probe_errors": 0,
  "queue_depth": 3,
  "schemas": 12,
  "affected": []
}
```

`affected` traz até dez schemas com algum problema.

## 5. Ligar o rastreamento

Depende de um ambiente AWS com o coletor ADOT ao lado de cada tarefa. O código já está pronto:

| Variável | Valor inicial |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://localhost:4318` (coletor na mesma tarefa) |
| `OTEL_SERVICE_NAME` | `api` ou `worker` |
| `OTEL_TRACES_SAMPLER` | `parentbased_traceidratio` |
| `OTEL_TRACES_SAMPLER_ARG` | `0.1` (10% das requisições) |

O span leva método, padrão da rota, situação e schema da escola. Consultas SQL vão com `%s` no lugar dos valores.

## 6. O que ainda falta

- Contêiner do ADOT, X-Ray e painéis: com o primeiro ambiente AWS. A disponibilidade dos serviços gerenciados em sa-east-1 é **A VALIDAR**.
- Rastreamento no Next.js: junto com o coletor.
- Sentry: só depois do parecer do DPO. Até lá, erros ficam nos logs.
- Os logs de acesso do ALB guardam a URL das telas. **A VALIDAR** com o DPO: retenção (90 dias) e acesso.
