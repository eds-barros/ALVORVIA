# Integrações Externas

Decisão: [ADR-0009](../adr/0009-integracoes-portas-adaptadores.md).

## 1. Padrão

```mermaid
flowchart LR
    SV[finance.services] --> PORT[[PaymentGateway<br/>Protocol]]
    PORT --> A1[Adapter Gateway A]
    PORT --> A2[Adapter Gateway B]
    PORT --> FK[FakeGateway<br/>testes e ambiente local]
    A1 --> EXT1[(API externa)]
    WH[Webhook endpoint] --> VER[Verificação de assinatura] --> Q[Fila Celery] --> SV
```

- **Porta** (`typing.Protocol`) definida no módulo de negócio dono (`apps/finance/adapters/gateway.py`), com DTOs próprios — o domínio nunca vê tipos do fornecedor.
- **Adaptador** por fornecedor, selecionado por tenant a partir de `IntegrationConfig` (provedor + credenciais criptografadas).
- **Adaptador fake** obrigatório para testes, ambiente local e demonstrações.
- **Chamadas de saída sempre em tarefas Celery** (fora da requisição), com timeout, retentativa com backoff, circuit breaker por fornecedor e registro da interação (sem dados sensíveis).
- **Webhooks de entrada**: endpoint por provedor e tenant (`/api/v1/webhooks/<provider>/<tenant_token>/`), verificação de assinatura/HMAC, resposta 2xx imediata e processamento assíncrono idempotente (RN-FIN-006). Chegam no host da escola; o ALB encaminha à API somente esse caminho.

## 2. Catálogo

| Integração | Porta | Módulo | Release | Observações |
|---|---|---|---|---|
| Boleto registrado e PIX | `PaymentGateway` | finance | R1 | Credenciais por tenant (decisão Q-07); um gateway no MVP — critérios e candidatos em [ADR-0017](../adr/0017-gateway-de-pagamento-mvp.md). Adaptador [Asaas](integracoes/asaas.md) escrito, homologação pendente |
| Cartão recorrente / débito automático | `RecurringPaymentGateway` | finance | R2 | Tokenização no gateway; ALVORVIA não armazena dados de cartão (fora do escopo PCI DSS de armazenamento) |
| Assinatura eletrônica | `SignatureProvider` | enrollment | R1 | Assinatura avançada (decisão Q-09); critérios e candidatos em [ADR-0018](../adr/0018-provedor-assinatura-eletronica.md). Fluxo e webhook prontos ([ADR-0033](../adr/0033-contrato-por-modelo-e-assinatura-assincrona.md)); adaptador real pendente |
| E-mail transacional | `EmailSender` | communication | R1 | Amazon SES (mesma nuvem); domínio de envio por tenant na R2 |
| Push (PWA) | `PushSender` | communication | R1 | Web Push (VAPID) |
| SMS / WhatsApp | `MessageSender` | communication | R2 | Bilhetagem por consumo (decisão Q-13) |
| NFS-e | `InvoiceIssuer` | finance | R2 | Provedor agregador (decisão Q-08) |
| Conciliação bancária | `BankStatementParser` | finance | R2 | OFX e CNAB 240/400 (leiautes por banco **A VALIDAR**) |
| AVA externo | LTI 1.3 + `LmsSync` | lms | R3 | Moodle e outros (decisão Q-12) |
| Censos INEP | `CensusExporter` | reports | R3 | Leiautes **A VALIDAR** (AV-07) |
| Catraca/portaria | `AccessControlDevice` | secretariat | R3 | QR Code dinâmico; biometria somente local no fornecedor (decisão Q-14) |
| Consulta de CEP | `AddressLookup` | people | R1 | Serviço público de CEP com cache; falha não bloqueia o cadastro |
| Folha de pagamento | `PayrollExporter` | hr | R3 | Exportação/importação de arquivo |

## 3. Requisitos comuns a todos os adaptadores

1. Configuração por tenant, credenciais criptografadas (ADR-0013), nunca em código ou log.
2. Teste de contrato com o adaptador fake e testes de integração contra sandbox do fornecedor (executados sob demanda, não em todo PR).
3. Métricas por integração: latência, taxa de erro, estado do circuit breaker.
4. Documentação do adaptador em `docs/arquitetura/integracoes/<provedor>.md` na entrega do módulo.
