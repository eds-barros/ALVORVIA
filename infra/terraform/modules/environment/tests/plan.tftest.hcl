# Testes do plano com provedor simulado (sem credenciais AWS):
#   terraform -chdir=infra/terraform/modules/environment init -backend=false
#   terraform -chdir=infra/terraform/modules/environment test
# Verificam regras de segurança e topologia que não podem regredir.

mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = {
      names = ["sa-east-1a", "sa-east-1b", "sa-east-1c"]
    }
  }
  mock_data "aws_region" {
    defaults = {
      region = "sa-east-1"
    }
  }
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "123456789012"
    }
  }
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}"
    }
  }
  mock_data "aws_vpc" {
    defaults = {
      cidr_block = "10.10.0.0/16"
    }
  }
  # Na AWS real, o provedor já conhece as opções de validação no plan (domínios estáticos).
  mock_resource "aws_acm_certificate" {
    override_during = plan
    defaults = {
      arn = "arn:aws:acm:sa-east-1:123456789012:certificate/test"
      domain_validation_options = [
        {
          domain_name           = "dev.alvorvia.test"
          resource_record_name  = "_x.dev.alvorvia.test."
          resource_record_type  = "CNAME"
          resource_record_value = "_y.acm-validations.aws."
        },
        {
          domain_name           = "*.dev.alvorvia.test"
          resource_record_name  = "_x.dev.alvorvia.test."
          resource_record_type  = "CNAME"
          resource_record_value = "_y.acm-validations.aws."
        },
      ]
    }
  }
  mock_resource "aws_kms_key" {
    defaults = {
      arn = "arn:aws:kms:sa-east-1:123456789012:key/00000000-0000-0000-0000-000000000000"
    }
  }
  mock_resource "aws_ecs_cluster" {
    defaults = {
      arn = "arn:aws:ecs:sa-east-1:123456789012:cluster/alvorvia-test"
    }
  }
  mock_resource "aws_sns_topic" {
    defaults = {
      arn = "arn:aws:sns:sa-east-1:123456789012:alvorvia-test-alertas"
    }
  }
  mock_resource "aws_secretsmanager_secret" {
    defaults = {
      arn = "arn:aws:secretsmanager:sa-east-1:123456789012:secret:alvorvia-test/x-AbCdEf"
    }
  }
}

variables {
  environment       = "dev"
  domain            = "dev.alvorvia.test"
  hosted_zone_id    = "Z123"
  vpc_cidr          = "10.10.0.0/16"
  az_count          = 2
  image_tag         = "abc123"
  pgbouncer_image   = "example/pgbouncer:1"
  github_repository = "org/repo"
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

run "dev_single_nat" {
  command = plan

  variables {
    single_nat_gateway = true
  }

  assert {
    condition     = length(module.network.app_subnet_ids) == 2
    error_message = "Devem existir duas sub-redes de aplicação."
  }

  # Sem esta regra, o aviso do provedor cai no Next.js. Só os webhooks podem ficar expostos.
  assert {
    condition     = tolist(module.alb.webhook_path_patterns) == tolist(["/api/v1/webhooks/*"])
    error_message = "O ALB deve encaminhar à API somente /api/v1/webhooks/* nos hosts das escolas."
  }
}

run "staging_nat_por_az_e_multi_az" {
  command = plan

  variables {
    environment        = "staging"
    single_nat_gateway = false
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
  }
}

# Os campos vêm de apps/core/health_report.py e dos módulos que registram verificações.
run "alarmes_leem_o_relatorio_de_saude" {
  command = plan

  variables {
    single_nat_gateway = true
  }

  assert {
    condition     = toset(module.monitoring.health_checks) == toset(["audit_default_rows", "emails_stuck", "outbox_failed", "outbox_stuck", "probe_errors", "queue_depth"])
    error_message = "Os alarmes devem vigiar todos os campos do relatório de saúde."
  }

  assert {
    condition     = module.backup[0].retention_days == 35
    error_message = "A cópia diária deve ficar 35 dias (RNF-DIS-03)."
  }
}

run "copia_diaria_obrigatoria_fora_de_dev" {
  command = plan

  variables {
    environment        = "staging"
    single_nat_gateway = false
    backup             = { enabled = false }
    db = {
      instance_class        = "db.t4g.medium"
      multi_az              = true
      backup_retention_days = 14
      deletion_protection   = true
    }
  }

  expect_failures = [var.backup]
}

run "retencao_minima_de_backup" {
  command = plan

  variables {
    single_nat_gateway = true
    db = {
      instance_class        = "db.t4g.small"
      multi_az              = false
      backup_retention_days = 3
      deletion_protection   = false
    }
  }

  expect_failures = [var.db]
}

run "staging_exige_banco_resiliente" {
  command = plan

  variables {
    environment        = "staging"
    single_nat_gateway = false
  }

  expect_failures = [var.db]
}

run "producao_completa" {
  command = plan

  variables {
    environment        = "prod"
    single_nat_gateway = false
    log_retention_days = 365
    alert_emails       = ["alertas@alvorvia.test"]
    backup             = { enabled = true, copy_vault_arn = "arn:aws:backup:sa-east-1:210987654321:backup-vault:copia" }
    db = {
      instance_class        = "db.t4g.large"
      multi_az              = true
      backup_retention_days = 35
      deletion_protection   = true
    }
    services = {
      web       = { cpu = 512, memory = 1024, desired_count = 2 }
      api       = { cpu = 1024, memory = 2048, desired_count = 2 }
      worker    = { cpu = 512, memory = 1024, desired_count = 2 }
      beat      = { cpu = 256, memory = 512, desired_count = 1 }
      pgbouncer = { cpu = 512, memory = 1024, desired_count = 2 }
    }
  }

  assert {
    condition     = module.email.from_address == "nao-responda@dev.alvorvia.test"
    error_message = "O remetente deve ser do domínio do ambiente."
  }

  # Dois agendadores ao mesmo tempo disparariam as tarefas em dobro.
  assert {
    condition     = module.beat.deployment_maximum_percent == 100 && module.api.deployment_maximum_percent == 200
    error_message = "Só o beat troca de versão parando a tarefa antiga antes."
  }

  # Interpretado como HTTP pelo Service Connect, o protocolo do PostgreSQL não passa.
  assert {
    condition     = module.pgbouncer.app_protocol == null && module.api.app_protocol == "http"
    error_message = "O PgBouncer deve usar TCP puro no Service Connect."
  }
}

# Seis proteções fora do lugar, seis recusas: retirar uma validação derruba este teste.
run "producao_recusa_configuracao_fraca" {
  command = plan

  variables {
    environment        = "prod"
    single_nat_gateway = true
    log_retention_days = 90
    alert_emails       = []
    backup             = { enabled = true }
    db = {
      instance_class        = "db.t4g.large"
      multi_az              = true
      backup_retention_days = 14
      deletion_protection   = true
    }
  }

  expect_failures = [
    var.single_nat_gateway, var.log_retention_days, var.alert_emails, var.backup, var.db, var.services,
  ]
}

run "ambiente_invalido" {
  command = plan

  variables {
    environment        = "homolog"
    single_nat_gateway = true
  }

  expect_failures = [var.environment]
}
