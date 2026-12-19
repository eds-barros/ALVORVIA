# ADR-0008: Hospedar na AWS sa-east-1 com ECS Fargate

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Product Owner, Arquitetura |
| Requisitos relacionados | RNF-DIS-01 a 04; RNF-SEG-02; decisão Q-10 |

## Contexto

Necessidade de residência de dados no Brasil, 99,9% de disponibilidade, criptografia em repouso e um time pequeno para operar.

## Decisão

AWS região **sa-east-1**: ECS Fargate (serviços web, API, workers, beat), RDS PostgreSQL 16 Multi-AZ com PITR e réplica de leitura, ElastiCache Redis, S3 com SSE-KMS, CloudFront + WAF, Secrets Manager, SES. Infraestrutura como código com Terraform. Backups copiados para conta/região secundária.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Kubernetes (EKS) | Portabilidade, ecossistema | Operação mais complexa para o time inicial |
| PaaS (Heroku/Render) | Simplicidade máxima | Residência de dados e controle limitados |
| **ECS Fargate** | Sem gerenciar nós, integração nativa AWS | Acoplamento à AWS; migração futura para EKS exige trabalho |

## Consequências

**Positivas**

- Serviços gerenciados para banco, cache e filas
- Escala horizontal simples

**Negativas / custos**

- Custo de sa-east-1 superior a regiões dos EUA
- Dependência de fornecedor (mitigada por contêineres e Terraform)

**Ações decorrentes**

- Detalhar ambientes e Terraform em `docs/infraestrutura/` (Etapa 8)
- Ambiente local equivalente via Docker Compose

## Referências

- [Visão geral §7](../arquitetura/visao-geral.md)
