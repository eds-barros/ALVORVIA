# Terraform, ALVORVIA

Infraestrutura AWS (sa-east-1) dos ambientes **dev** e **staging**. Produção: Etapa 8.

```bash
terraform -chdir=bootstrap apply -var environment=dev                 # uma vez por conta
terraform -chdir=envs/dev init -backend-config=backend.hcl
terraform -chdir=envs/dev plan -var image_tag=<sha>
terraform -chdir=modules/environment test                             # testes de plano, sem AWS
checkov -d . --config-file .checkov.yaml                              # SAST de IaC
```

Documentação completa, com runbook de segredos e custos: [docs/infraestrutura/terraform.md](../../docs/infraestrutura/terraform.md). Decisão: [ADR-0021](../../docs/adr/0021-infraestrutura-como-codigo-terraform.md).
