# ADR-0009: Integrar serviços externos por portas e adaptadores configurados por tenant

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RF-FIN-004; RF-MAT-006; RN-FIN-010; decisões Q-07, Q-08, Q-09 |

## Contexto

Gateways, assinatura, NFS-e e mensageria variam por tenant e mudam com o tempo. O domínio não pode depender de SDKs de fornecedores.

## Decisão

Cada integração tem uma **porta** (`typing.Protocol` + DTOs) no módulo de negócio, adaptadores por fornecedor e um adaptador fake. A escolha do adaptador e as credenciais (criptografadas) são configuradas por tenant. Chamadas de saída sempre assíncronas; webhooks verificados e processados de forma idempotente.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| SDK do fornecedor direto nos services | Rápido | Acoplamento; testes difíceis; troca cara |
| **Portas e adaptadores** | Troca de fornecedor isolada; testes com fake | Camada extra |

## Consequências

**Positivas**

- Testes determinísticos com fake
- Vários fornecedores convivendo por tenant

**Negativas / custos**

- Menor uso de recursos específicos de cada fornecedor

**Ações decorrentes**

- Selecionar o gateway do MVP na Etapa 5

## Referências

- [Integrações](../arquitetura/integracoes.md)
