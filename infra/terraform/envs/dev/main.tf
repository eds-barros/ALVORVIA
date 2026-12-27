provider "aws" {
  region = "sa-east-1" # residência de dados no Brasil (ADR-0008)
  default_tags {
    tags = {
      Project     = "alvorvia"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}

variable "environment" {
  type = string
}

variable "domain" {
  type = string
}

variable "hosted_zone_id" {
  type = string
}

variable "image_tag" {
  type = string
}

variable "github_repository" {
  type = string
}

variable "alert_emails" {
  description = "Quem recebe os alarmes. Informe por TF_VAR_alert_emails, sem gravar endereços no repositório."
  type        = set(string)
  default     = []
}

variable "settings" {
  description = "Dimensionamento do ambiente (ver terraform.tfvars)."
  type        = any
}

module "environment" {
  source                      = "../../modules/environment"
  environment                 = var.environment
  domain                      = var.domain
  hosted_zone_id              = var.hosted_zone_id
  image_tag                   = var.image_tag
  github_repository           = var.github_repository
  vpc_cidr                    = var.settings.vpc_cidr
  az_count                    = var.settings.az_count
  single_nat_gateway          = var.settings.single_nat_gateway
  pgbouncer_image             = var.settings.pgbouncer_image
  db                          = var.settings.db
  redis                       = var.settings.redis
  services                    = var.settings.services
  log_retention_days          = var.settings.log_retention_days
  create_github_oidc_provider = var.settings.create_github_oidc_provider
  alert_emails                = var.alert_emails
  backup                      = var.settings.backup
}

output "environment" {
  value = module.environment
}
