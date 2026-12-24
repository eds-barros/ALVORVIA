# Adaptador Asaas

Implementa a porta `PaymentGateway` (`apps/finance/adapters/asaas.py`). Decisões: [ADR-0017](../../adr/0017-gateway-de-pagamento-mvp.md) e [ADR-0041](../../adr/0041-cobranca-no-gateway-acompanha-a-parcela.md).

!!! warning "Não homologado"
    Escrito a partir da documentação pública, lida em 2026-12-24, e testado só com respostas simuladas. Falta validar em sandbox. Até lá, a produção fica bloqueada (`PAYMENT_ALLOW_PRODUCTION=False`).

## 1. Fluxo

```mermaid
sequenceDiagram
    participant F as finance (Celery)
    participant A as Asaas
    participant R as Responsável
    F->>A: cliente (nome e CPF) e cobrança
    F->>A: QR Code PIX e linha digitável
    R->>A: paga
    A->>F: webhook (só o identificador é usado)
    F->>A: consulta a cobrança
    F->>F: baixa ou envia para conferência
```

## 2. O que usamos

| Item | Valor |
|---|---|
| Sandbox / produção | `https://api-sandbox.asaas.com/v3` / `https://api.asaas.com/v3` |
| Autenticação | Cabeçalho `access_token`, com a chave da conta da escola |
| Repetição segura | A API não documenta chave de idempotência. Antes de repetir, buscamos por `externalReference` |
| Webhook | `POST /api/v1/webhooks/payments/asaas/<token>/`, com o segredo no cabeçalho `asaas-access-token` |
| Resposta ao webhook | Só HTTP 200 conta; a fila do Asaas para depois de 15 falhas seguidas |
| Limite | 25.000 requisições em 12 horas por conta |

**Configurar:** o Administrador salva a chave em Financeiro › Gateway. A tela mostra o endereço e o segredo do webhook uma única vez, para cadastrar no Asaas. Para o PIX, a conta precisa ter uma chave PIX.

## 3. A confirmar na homologação

- Se `value`, depois do pagamento, traz o total com juros, multa e desconto.
- Qual campo traz a data em que a família pagou.
- A forma informada quando o boleto é pago por PIX.
- Por quanto tempo o boleto vencido segue pagável.
- Valor mínimo da cobrança e em quais situações ela pode ser cancelada.
