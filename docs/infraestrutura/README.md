# Infraestrutura

| Documento | Conteúdo |
|---|---|
| [Operação](../operacao/README.md) | Alarmes, runbooks de incidente, backup e rotação de chaves |
| [terraform.md](terraform.md) | Ambientes dev e staging na AWS: topologia, módulos, estado, segredos, runbook, custos e verificações |
| [Publicação no Dokploy](../operacao/implantacao-dokploy.md) | Homologação e demonstração no servidor com Dokploy, só com dados fictícios (ADR-0058) |
| [Publicação na Hostinger](../operacao/implantacao-hostinger.md) | Homologação e demonstração em um único servidor, só com dados fictícios (ADR-0058) |

Decisões: [ADR-0008](../adr/0008-infraestrutura-aws-ecs.md) (AWS sa-east-1, ECS Fargate) e [ADR-0021](../adr/0021-infraestrutura-como-codigo-terraform.md) (organização do Terraform, estado, segredos e PgBouncer) e [ADR-0048](../adr/0048-copia-de-seguranca-em-outra-conta-no-brasil.md) (segunda cópia de segurança).

O ambiente local equivalente é o Docker Compose ([fundação §6](../modulos/fundacao.md#6-execucao)). Produção, CloudFront, DR entre regiões e pipeline de deploy entram na Etapa 8.
