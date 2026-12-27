# Produção: mesma topologia de staging, com três zonas, retenção maior e segunda cópia em outra conta.
# O módulo environment recusa o plano se faltar qualquer uma dessas proteções.
environment       = "prod"
domain            = "alvorvia.com.br"      # A VALIDAR: domínio registrado e zona no Route 53
hosted_zone_id    = "Z0000000000000000000" # A VALIDAR: ID real da zona
image_tag         = "bootstrap"            # só vale na criação; depois, quem troca a imagem é o deploy
github_repository = "ORGANIZACAO/alvorvia" # A VALIDAR: owner/repo definitivo

# alert_emails não fica aqui, para não gravar endereços no repositório:
#   export TF_VAR_alert_emails='["pessoa@exemplo.com.br"]'

settings = {
  vpc_cidr                    = "10.30.0.0/16"
  az_count                    = 3
  single_nat_gateway          = false
  pgbouncer_image             = "<ID_DA_CONTA>.dkr.ecr.sa-east-1.amazonaws.com/alvorvia-prod/pgbouncer:v1.26.2-p0"
  log_retention_days          = 365
  create_github_oidc_provider = true

  backup = {
    enabled        = true
    copy_vault_arn = "arn:aws:backup:sa-east-1:000000000000:backup-vault:alvorvia-prod-copy" # A VALIDAR: saída de backup-account
  }

  # Tamanhos iniciais. A VALIDAR com o teste de carga em staging e o volume do piloto (PR-03).
  db = {
    instance_class        = "db.t4g.large"
    multi_az              = true
    backup_retention_days = 35
    deletion_protection   = true
  }

  redis = {
    node_type = "cache.t4g.small"
    replicas  = 1
  }

  services = {
    web       = { cpu = 512, memory = 1024, desired_count = 2, min_capacity = 2, max_capacity = 6 }
    api       = { cpu = 1024, memory = 2048, desired_count = 2, min_capacity = 2, max_capacity = 8 }
    worker    = { cpu = 1024, memory = 2048, desired_count = 2 }
    beat      = { cpu = 256, memory = 512, desired_count = 1 }
    pgbouncer = { cpu = 512, memory = 1024, desired_count = 2 }
  }
}
