variable "environment" {
  description = "dev ou staging (prod: Etapa 8)."
  type        = string
  validation {
    condition     = contains(["dev", "staging"], var.environment)
    error_message = "Ambientes suportados neste ciclo: dev e staging."
  }
}

variable "domain" {
  description = "Domínio base do ambiente (ex.: dev.alvorvia.com.br)."
  type        = string
}

variable "hosted_zone_id" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "az_count" {
  type = number
}

variable "single_nat_gateway" {
  type = bool
}

variable "image_tag" {
  description = "Tag imutável das imagens (SHA do commit). Publicada pelo pipeline de deploy."
  type        = string
}

variable "pgbouncer_image" {
  description = "Imagem do PgBouncer espelhada no ECR (versão fixa)."
  type        = string
}

variable "db" {
  type = object({
    instance_class        = string
    multi_az              = bool
    backup_retention_days = number
    deletion_protection   = bool
  })
  validation {
    condition     = var.db.backup_retention_days >= 7
    error_message = "PITR exige ao menos 7 dias de retenção de backup (RNF-DIS)."
  }
  validation {
    condition     = var.environment == "dev" || (var.db.multi_az && var.db.deletion_protection)
    error_message = "Fora de dev, o banco deve ser Multi-AZ e ter proteção contra exclusão."
  }
}

variable "redis" {
  type = object({
    node_type = string
    replicas  = number
  })
}

variable "services" {
  description = "Dimensionamento por serviço."
  type = map(object({
    cpu           = number
    memory        = number
    desired_count = number
    min_capacity  = optional(number)
    max_capacity  = optional(number)
  }))
}

variable "pgbouncer_default_pool_size" {
  type    = number
  default = 20
}

variable "log_retention_days" {
  type    = number
  default = 30
}

variable "github_repository" {
  description = "owner/repo autorizado a fazer deploy por OIDC."
  type        = string
}

variable "create_github_oidc_provider" {
  type    = bool
  default = true
}

variable "alert_emails" {
  description = "Quem recebe os alarmes do ambiente."
  type        = set(string)
  default     = []
}

variable "backup" {
  description = "Cópia diária em cofre próprio, com 35 dias de retenção, e cofre em outra conta (ADR-0048)."
  type = object({
    enabled        = bool
    copy_vault_arn = optional(string)
  })
  default = { enabled = true }
  validation {
    condition     = var.environment == "dev" || var.backup.enabled
    error_message = "Fora de dev, a cópia diária é obrigatória (RNF-DIS-03)."
  }
}
