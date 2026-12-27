# Ambiente de desenvolvimento integrado: custo mínimo, sem alta disponibilidade.
# Valores marcados A VALIDAR dependem do orçamento de infraestrutura (pendência da Etapa 5).
environment       = "dev"
domain            = "dev.alvorvia.com.br"  # A VALIDAR: domínio registrado e zona no Route 53
hosted_zone_id    = "Z0000000000000000000" # A VALIDAR: ID real da zona
image_tag         = "bootstrap"            # substituído pelo pipeline (SHA do commit)
github_repository = "ORGANIZACAO/alvorvia" # A VALIDAR: owner/repo definitivo

settings = {
  vpc_cidr                    = "10.10.0.0/16"
  az_count                    = 2
  single_nat_gateway          = true
  pgbouncer_image             = "<ID_DA_CONTA>.dkr.ecr.sa-east-1.amazonaws.com/alvorvia-dev/pgbouncer:v1.26.2-p0"
  log_retention_days          = 30
  create_github_oidc_provider = true

  # Endereços de quem recebe os alarmes: preencher no ambiente, sem gravar no repositório.
  alert_emails = []

  backup = {
    enabled = false
  }

  db = {
    instance_class        = "db.t4g.small"
    multi_az              = false
    backup_retention_days = 7
    deletion_protection   = false
  }

  redis = {
    node_type = "cache.t4g.micro"
    replicas  = 0
  }

  services = {
    web       = { cpu = 256, memory = 512, desired_count = 1 }
    api       = { cpu = 512, memory = 1024, desired_count = 1 }
    worker    = { cpu = 512, memory = 1024, desired_count = 1 }
    beat      = { cpu = 256, memory = 512, desired_count = 1 }
    pgbouncer = { cpu = 256, memory = 512, desired_count = 1 }
  }
}
