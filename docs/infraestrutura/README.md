# Infraestrutura

| Documento | Conteúdo |
|---|---|
| [terraform.md](terraform.md) | Ambientes dev e staging na AWS: topologia, módulos, estado, segredos, runbook, custos e verificações |

Decisões: [ADR-0008](../adr/0008-infraestrutura-aws-ecs.md) (AWS sa-east-1, ECS Fargate) e [ADR-0021](../adr/0021-infraestrutura-como-codigo-terraform.md) (organização do Terraform, estado, segredos e PgBouncer).

O ambiente local equivalente é o Docker Compose ([fundação §6](../modulos/fundacao.md#6-execucao)). Produção, CloudFront, DR entre regiões e pipeline de deploy entram na Etapa 8.
