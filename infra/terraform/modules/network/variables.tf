variable "name" {
  description = "Prefixo dos recursos (ex.: alvorvia-dev)."
  type        = string
}

variable "cidr_block" {
  description = "CIDR da VPC (/16 recomendado)."
  type        = string
}

variable "az_count" {
  description = "Quantidade de zonas de disponibilidade (2 ou 3)."
  type        = number
  default     = 2
  validation {
    condition     = var.az_count >= 2 && var.az_count <= 3
    error_message = "Use 2 ou 3 zonas de disponibilidade."
  }
}

variable "single_nat_gateway" {
  description = "true: um NAT para todas as AZs (dev, menor custo). false: um NAT por AZ (alta disponibilidade)."
  type        = bool
  default     = true
}

variable "flow_logs_retention_days" {
  description = "Retenção dos VPC Flow Logs no CloudWatch."
  type        = number
  default     = 30
}

variable "logs_kms_key_arn" {
  description = "Chave KMS dos grupos de log."
  type        = string
}
