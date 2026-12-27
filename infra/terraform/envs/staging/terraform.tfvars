# Staging: mesma topologia de produção (Multi-AZ, NAT por AZ, réplicas), em escala menor.
# É onde rodam o teste de carga, o dry run de migração e a homologação com o piloto.
environment       = "staging"
domain            = "staging.alvorvia.com.br" # A VALIDAR
hosted_zone_id    = "Z0000000000000000000"    # A VALIDAR
image_tag         = "bootstrap"
github_repository = "ORGANIZACAO/alvorvia" # A VALIDAR

settings = {
  vpc_cidr                    = "10.20.0.0/16"
  az_count                    = 2
  single_nat_gateway          = false
  pgbouncer_image             = "<ID_DA_CONTA>.dkr.ecr.sa-east-1.amazonaws.com/alvorvia-staging/pgbouncer:v1.26.2-p0"
  log_retention_days          = 90
  create_github_oidc_provider = true # false se dev e staging estiverem na mesma conta

  # Endereços de quem recebe os alarmes: preencher no ambiente, sem gravar no repositório.
  alert_emails = []

  backup = {
    enabled        = true
    copy_vault_arn = null # A VALIDAR: cofre na conta secundária (ADR-0048)
  }

  db = {
    instance_class        = "db.t4g.medium"
    multi_az              = true
    backup_retention_days = 14
    deletion_protection   = true
  }

  redis = {
    node_type = "cache.t4g.small"
    replicas  = 1
  }

  services = {
    web       = { cpu = 512, memory = 1024, desired_count = 2, min_capacity = 2, max_capacity = 4 }
    api       = { cpu = 1024, memory = 2048, desired_count = 2, min_capacity = 2, max_capacity = 6 }
    worker    = { cpu = 512, memory = 1024, desired_count = 2 }
    beat      = { cpu = 256, memory = 512, desired_count = 1 }
    pgbouncer = { cpu = 512, memory = 1024, desired_count = 2 }
  }
}
