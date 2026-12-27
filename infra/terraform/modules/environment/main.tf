# Composição de um ambiente ALVORVIA (dev, staging e prod). Ver ADR-0008, ADR-0021 e
# docs/infraestrutura/terraform.md.

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  name       = "alvorvia-${var.environment}"
  account_id = data.aws_caller_identity.current.account_id
  ecr_prefix = "${local.account_id}.dkr.ecr.${data.aws_region.current.region}.amazonaws.com/${local.name}"
  # Conta do cofre da segunda cópia (ADR-0048), lida do próprio ARN.
  copy_account_id = var.backup.copy_vault_arn == null ? null : split(":", var.backup.copy_vault_arn)[4]
  console         = "console.${var.domain}"
  sc_api          = "http://api:8000"
  db_pool_url     = "pgbouncer:6432"

  # Segredos da aplicação: valores gravados fora do Terraform (runbook §5).
  app_secret_names = [
    "django-secret-key",     # DJANGO_SECRET_KEY
    "field-encryption-keys", # FIELD_ENCRYPTION_KEYS (ADR-0013)
    "pii-hmac-key",          # PII_HMAC_KEY
    "jwt-signing-key",       # JWT_SIGNING_KEY (ADR-0023)
    "vapid-private-key",     # VAPID_PRIVATE_KEY (Web Push, ADR-0019)
    "database-app",          # JSON {username, password, url} do usuário da aplicação
  ]

  backend_environment = {
    DJANGO_SETTINGS_MODULE     = "config.settings.production"
    ALVORVIA_ENVIRONMENT       = var.environment
    DJANGO_ALLOWED_HOSTS       = ".${var.domain},api"
    DJANGO_SECURE_SSL_REDIRECT = "false" # TLS termina no ALB, que já redireciona HTTP → HTTPS
    DATABASE_POOL_MODE         = "transaction"
    REDIS_URL                  = "rediss://${module.cache.primary_endpoint}:6379/0?ssl_cert_reqs=required"
    DOCUMENTS_BUCKET           = module.storage.bucket_name
    DOCUMENTS_REGION           = data.aws_region.current.region
    DOCUMENTS_KMS_KEY_ID       = module.kms.key_arns["data"]
    LOG_LEVEL                  = "INFO"
    EMAIL_BACKEND              = "apps.communication.ses.SesEmailBackend"
    SES_REGION                 = data.aws_region.current.region
    SES_CONFIGURATION_SET      = module.email.configuration_set
    DEFAULT_FROM_EMAIL         = "ALVORVIA <${module.email.from_address}>"
    # Resolução de tenant (DT-09): o BFF chama http://api:8000 com X-Tenant.
    TENANT_HEADER_HOSTS = "api"
    # Um proxy confiável à frente da API: o ALB (acesso público) ou o BFF (que repassa o IP
    # do cliente). Conferir em staging se o Service Connect acrescenta endereço ao XFF.
    TRUSTED_PROXY_COUNT   = "1"
    ALVORVIA_BASE_DOMAIN  = var.domain
    ALVORVIA_CONSOLE_HOST = local.console
  }

  backend_secrets = {
    DJANGO_SECRET_KEY     = module.secrets.secret_arns["django-secret-key"]
    FIELD_ENCRYPTION_KEYS = module.secrets.secret_arns["field-encryption-keys"]
    PII_HMAC_KEY          = module.secrets.secret_arns["pii-hmac-key"]
    JWT_SIGNING_KEY       = module.secrets.secret_arns["jwt-signing-key"]
    VAPID_PRIVATE_KEY     = module.secrets.secret_arns["vapid-private-key"]
    DATABASE_URL          = "${module.secrets.secret_arns["database-app"]}:url::"
  }

  backend_secret_arns = [for k in ["django-secret-key", "field-encryption-keys", "pii-hmac-key", "jwt-signing-key", "vapid-private-key", "database-app"] : module.secrets.secret_arns[k]]
}

module "kms" {
  source          = "../kms"
  name            = local.name
  purposes        = ["data", "secrets", "logs", "alerts"]
  copy_account_id = local.copy_account_id
}

module "network" {
  source             = "../network"
  name               = local.name
  cidr_block         = var.vpc_cidr
  az_count           = var.az_count
  single_nat_gateway = var.single_nat_gateway
  logs_kms_key_arn   = module.kms.key_arns["logs"]
}

module "ecr" {
  source       = "../ecr"
  name         = local.name
  repositories = ["api", "web", "pgbouncer"]
  kms_key_arn  = module.kms.key_arns["data"]
}

module "secrets" {
  source       = "../secrets"
  name         = local.name
  secret_names = toset(local.app_secret_names)
  kms_key_arn  = module.kms.key_arns["secrets"]
}

module "storage" {
  source               = "../storage"
  bucket_name          = "${local.name}-files-${local.account_id}"
  kms_key_arn          = module.kms.key_arns["data"]
  cors_allowed_origins = ["https://*.${var.domain}"]
}

module "alb" {
  source              = "../alb"
  name                = local.name
  vpc_id              = module.network.vpc_id
  public_subnet_ids   = module.network.public_subnet_ids
  domain              = var.domain
  hosted_zone_id      = var.hosted_zone_id
  deletion_protection = var.environment != "dev"
  logs_kms_key_arn    = module.kms.key_arns["logs"]
}

module "cluster" {
  source           = "../ecs-cluster"
  name             = local.name
  namespace        = "${local.name}.internal"
  logs_kms_key_arn = module.kms.key_arns["logs"]
}

# ---------------------------------------------------------------- dados
module "database" {
  source                     = "../database"
  name                       = local.name
  vpc_id                     = module.network.vpc_id
  subnet_ids                 = module.network.data_subnet_ids
  allowed_security_group_ids = { pgbouncer = module.pgbouncer.security_group_id, migrate = module.migrate.security_group_id }
  instance_class             = var.db.instance_class
  multi_az                   = var.db.multi_az
  backup_retention_days      = var.db.backup_retention_days
  deletion_protection        = var.db.deletion_protection
  kms_key_arn                = module.kms.key_arns["data"]
  secrets_kms_key_arn        = module.kms.key_arns["secrets"]
}

module "cache" {
  source                     = "../cache"
  name                       = local.name
  vpc_id                     = module.network.vpc_id
  subnet_ids                 = module.network.data_subnet_ids
  allowed_security_group_ids = { api = module.api.security_group_id, worker = module.worker.security_group_id, beat = module.beat.security_group_id }
  node_type                  = var.redis.node_type
  replicas                   = var.redis.replicas
  kms_key_arn                = module.kms.key_arns["data"]
}

# ---------------------------------------------------------------- serviços
module "pgbouncer" {
  source           = "../ecs-service"
  name             = "pgbouncer"
  environment_name = local.name
  cluster_arn      = module.cluster.cluster_arn
  vpc_id           = module.network.vpc_id
  subnet_ids       = module.network.app_subnet_ids
  image            = var.pgbouncer_image
  cpu              = var.services["pgbouncer"].cpu
  memory           = var.services["pgbouncer"].memory
  desired_count    = var.services["pgbouncer"].desired_count
  container_port   = 6432
  app_protocol     = null # protocolo do PostgreSQL: interpretado como HTTP, a conexão falha
  service_connect  = { namespace_arn = module.cluster.namespace_arn, dns_name = "pgbouncer" }
  # A imagem gera a configuração em /etc/pgbouncer na inicialização.
  readonly_root_filesystem = false
  ingress_security_group_ids = {
    api     = module.api.security_group_id
    worker  = module.worker.security_group_id
    beat    = module.beat.security_group_id
    migrate = module.migrate.security_group_id
  }
  environment = {
    DB_HOST            = module.database.endpoint
    DB_NAME            = "alvorvia"
    LISTEN_PORT        = "6432"
    POOL_MODE          = "transaction" # R-A03: mitigações no backend (ATOMIC_REQUESTS etc.)
    AUTH_TYPE          = "scram-sha-256"
    SERVER_TLS_SSLMODE = "require"
    MAX_CLIENT_CONN    = "1000"
    DEFAULT_POOL_SIZE  = tostring(var.pgbouncer_default_pool_size)
  }
  secrets = {
    DB_USER     = "${module.secrets.secret_arns["database-app"]}:username::"
    DB_PASSWORD = "${module.secrets.secret_arns["database-app"]}:password::"
  }
  secret_arns         = [module.secrets.secret_arns["database-app"]]
  secrets_kms_key_arn = module.kms.key_arns["secrets"]
  logs_kms_key_arn    = module.kms.key_arns["logs"]
  log_retention_days  = var.log_retention_days
}

data "aws_iam_policy_document" "backend_task" {
  statement {
    sid       = "FilesBucket"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:GetObjectTagging"]
    resources = ["${module.storage.bucket_arn}/*"]
  }
  statement {
    sid       = "FilesBucketList"
    actions   = ["s3:ListBucket"]
    resources = [module.storage.bucket_arn]
  }
  statement {
    sid       = "FilesKms"
    actions   = ["kms:Decrypt", "kms:GenerateDataKey"]
    resources = [module.kms.key_arns["data"]]
  }
  statement {
    sid       = "SendEmail"
    actions   = ["ses:SendEmail", "ses:SendRawEmail"]
    resources = [module.email.identity_arns, module.email.configuration_set_arn]
    condition {
      test     = "StringEquals"
      variable = "ses:FromAddress"
      values   = [module.email.from_address]
    }
  }
}

module "api" {
  source                     = "../ecs-service"
  name                       = "api"
  environment_name           = local.name
  cluster_arn                = module.cluster.cluster_arn
  vpc_id                     = module.network.vpc_id
  subnet_ids                 = module.network.app_subnet_ids
  image                      = "${local.ecr_prefix}/api:${var.image_tag}"
  cpu                        = var.services["api"].cpu
  memory                     = var.services["api"].memory
  desired_count              = var.services["api"].desired_count
  container_port             = 8000
  target_group_arn           = module.alb.api_target_group_arn
  service_connect            = { namespace_arn = module.cluster.namespace_arn, dns_name = "api" }
  ingress_security_group_ids = { alb = module.alb.security_group_id, web = module.web.security_group_id }
  environment                = local.backend_environment
  secrets                    = local.backend_secrets
  secret_arns                = local.backend_secret_arns
  secrets_kms_key_arn        = module.kms.key_arns["secrets"]
  logs_kms_key_arn           = module.kms.key_arns["logs"]
  log_retention_days         = var.log_retention_days
  task_role_policy_json      = data.aws_iam_policy_document.backend_task.json
  attach_task_role_policy    = true
  autoscaling = var.services["api"].max_capacity == null ? null : {
    min_capacity       = var.services["api"].min_capacity
    max_capacity       = var.services["api"].max_capacity
    target_cpu_percent = 60
  }
}

module "worker" {
  source                  = "../ecs-service"
  name                    = "worker"
  environment_name        = local.name
  cluster_arn             = module.cluster.cluster_arn
  vpc_id                  = module.network.vpc_id
  subnet_ids              = module.network.app_subnet_ids
  image                   = "${local.ecr_prefix}/api:${var.image_tag}"
  command                 = ["celery", "-A", "config", "worker", "-l", "info", "-Q", "default,events"]
  cpu                     = var.services["worker"].cpu
  memory                  = var.services["worker"].memory
  desired_count           = var.services["worker"].desired_count
  service_connect         = { namespace_arn = module.cluster.namespace_arn }
  environment             = local.backend_environment
  secrets                 = local.backend_secrets
  secret_arns             = local.backend_secret_arns
  secrets_kms_key_arn     = module.kms.key_arns["secrets"]
  logs_kms_key_arn        = module.kms.key_arns["logs"]
  log_retention_days      = var.log_retention_days
  task_role_policy_json   = data.aws_iam_policy_document.backend_task.json
  attach_task_role_policy = true
}

# Beat: exatamente uma instância (agendamentos não podem duplicar).
module "beat" {
  source              = "../ecs-service"
  name                = "beat"
  environment_name    = local.name
  cluster_arn         = module.cluster.cluster_arn
  vpc_id              = module.network.vpc_id
  subnet_ids          = module.network.app_subnet_ids
  image               = "${local.ecr_prefix}/api:${var.image_tag}"
  command             = ["celery", "-A", "config", "beat", "-l", "info", "-s", "/tmp/celerybeat-schedule"]
  cpu                 = var.services["beat"].cpu
  memory              = var.services["beat"].memory
  desired_count       = 1
  singleton           = true
  service_connect     = { namespace_arn = module.cluster.namespace_arn }
  environment         = local.backend_environment
  secrets             = local.backend_secrets
  secret_arns         = local.backend_secret_arns
  secrets_kms_key_arn = module.kms.key_arns["secrets"]
  logs_kms_key_arn    = module.kms.key_arns["logs"]
  log_retention_days  = var.log_retention_days
}

# Tarefa de migração (desired_count = 0): executada pelo pipeline com `aws ecs run-task`
# antes de cada deploy. Conecta direto no RDS (DDL fora do pool transacional).
module "migrate" {
  source              = "../ecs-service"
  name                = "migrate"
  environment_name    = local.name
  cluster_arn         = module.cluster.cluster_arn
  vpc_id              = module.network.vpc_id
  subnet_ids          = module.network.app_subnet_ids
  image               = "${local.ecr_prefix}/api:${var.image_tag}"
  command             = ["sh", "-c", "python manage.py migrate_schemas --shared && python manage.py migrate_schemas --tenant --executor=multiprocessing"]
  cpu                 = 1024
  memory              = 2048
  desired_count       = 0
  service_connect     = { namespace_arn = module.cluster.namespace_arn }
  environment         = merge(local.backend_environment, { DATABASE_POOL_MODE = "session" })
  secrets             = merge(local.backend_secrets, { DATABASE_URL = "${module.secrets.secret_arns["database-app"]}:direct_url::" })
  secret_arns         = local.backend_secret_arns
  secrets_kms_key_arn = module.kms.key_arns["secrets"]
  logs_kms_key_arn    = module.kms.key_arns["logs"]
  log_retention_days  = var.log_retention_days
}

module "web" {
  source                     = "../ecs-service"
  name                       = "web"
  environment_name           = local.name
  cluster_arn                = module.cluster.cluster_arn
  vpc_id                     = module.network.vpc_id
  subnet_ids                 = module.network.app_subnet_ids
  image                      = "${local.ecr_prefix}/web:${var.image_tag}"
  cpu                        = var.services["web"].cpu
  memory                     = var.services["web"].memory
  desired_count              = var.services["web"].desired_count
  container_port             = 3000
  target_group_arn           = module.alb.web_target_group_arn
  service_connect            = { namespace_arn = module.cluster.namespace_arn }
  ingress_security_group_ids = { alb = module.alb.security_group_id }
  writable_paths             = ["/tmp", "/app/.next/cache"]
  environment = {
    API_INTERNAL_URL       = local.sc_api
    ALVORVIA_BASE_DOMAIN   = var.domain
    ALVORVIA_CONSOLE_HOST  = local.console
    SESSION_COOKIE_SECURE  = "true"
    ALVORVIA_PUBLIC_SCHEME = "https"
    TRUSTED_PROXY_COUNT    = "1"
  }
  secrets_kms_key_arn = module.kms.key_arns["secrets"]
  logs_kms_key_arn    = module.kms.key_arns["logs"]
  log_retention_days  = var.log_retention_days
  autoscaling = var.services["web"].max_capacity == null ? null : {
    min_capacity       = var.services["web"].min_capacity
    max_capacity       = var.services["web"].max_capacity
    target_cpu_percent = 60
  }
}

# ---------------------------------------------------------------- alarmes e cópias de segurança
module "monitoring" {
  source       = "../monitoring"
  name         = local.name
  kms_key_arn  = module.kms.key_arns["alerts"]
  alert_emails = var.alert_emails
  log_group_names = {
    api    = module.api.log_group_name
    worker = module.worker.log_group_name
    beat   = module.beat.log_group_name
  }
  alb_arn_suffix            = module.alb.arn_suffix
  target_group_arn_suffixes = module.alb.target_group_arn_suffixes
  db_identifier             = module.database.identifier
  db_max_connections        = module.database.max_connections
  redis_cluster_id          = module.cache.primary_cluster_id
}

module "email" {
  source           = "../email"
  name             = local.name
  domain           = var.domain
  hosted_zone_id   = var.hosted_zone_id
  dmarc_policy     = var.dmarc_policy
  alerts_topic_arn = module.monitoring.alerts_topic_arn
}

module "backup" {
  source           = "../backup"
  count            = var.backup.enabled ? 1 : 0
  name             = local.name
  kms_key_arn      = module.kms.key_arns["data"]
  resource_arns    = [module.database.arn, module.storage.bucket_arn]
  copy_vault_arn   = var.backup.copy_vault_arn
  alerts_topic_arn = module.monitoring.alerts_topic_arn
}

# ---------------------------------------------------------------- deploy pelo GitHub Actions
data "aws_iam_policy_document" "deploy" {
  statement {
    sid       = "EcrAuth"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }
  statement {
    sid = "EcrPush"
    actions = [
      "ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:CompleteLayerUpload", "ecr:DescribeImages",
      "ecr:InitiateLayerUpload", "ecr:PutImage", "ecr:UploadLayerPart",
    ]
    resources = values(module.ecr.repository_arns)
  }
  statement {
    sid       = "EcsDeploy"
    actions   = ["ecs:UpdateService", "ecs:DescribeServices", "ecs:RunTask", "ecs:DescribeTasks"]
    resources = ["*"]
    condition {
      test     = "ArnEquals"
      variable = "ecs:cluster"
      values   = [module.cluster.cluster_arn]
    }
  }
  # Estas duas ações não aceitam limite por cluster nem por recurso. Quem limita o alcance é o PassRole abaixo.
  statement {
    sid       = "EcsTaskDefinitions"
    actions   = ["ecs:RegisterTaskDefinition", "ecs:DescribeTaskDefinition"]
    resources = ["*"]
  }
  statement {
    sid       = "PassTaskRoles"
    actions   = ["iam:PassRole"]
    resources = [for m in [module.api, module.worker, module.beat, module.migrate, module.web, module.pgbouncer] : m.task_role_arn]
    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["ecs-tasks.amazonaws.com"]
    }
  }
  statement {
    sid       = "PassExecutionRoles"
    actions   = ["iam:PassRole"]
    resources = [for m in [module.api, module.worker, module.beat, module.migrate, module.web, module.pgbouncer] : m.execution_role_arn]
    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["ecs-tasks.amazonaws.com"]
    }
  }
}

module "github_oidc" {
  source            = "../github-oidc"
  name              = local.name
  github_repository = var.github_repository
  allowed_subjects  = ["environment:${var.environment}"]
  create_provider   = var.create_github_oidc_provider
  policy_json       = data.aws_iam_policy_document.deploy.json
}
