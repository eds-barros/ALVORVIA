# ElastiCache Redis 7 (cache, broker do Celery e resultados). TLS em trânsito e cifra em repouso.

variable "name" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "allowed_security_group_ids" {
  description = "SGs autorizados, por nome estável (chaves conhecidas no plan)."
  type        = map(string)
}

variable "node_type" {
  type = string
}

variable "replicas" {
  description = "Réplicas além do primário (0 em dev; 1+ habilita failover automático)."
  type        = number
  default     = 0
}

variable "kms_key_arn" {
  type = string
}

resource "aws_elasticache_subnet_group" "this" {
  name       = var.name
  subnet_ids = var.subnet_ids
}

resource "aws_security_group" "this" {
  name        = "${var.name}-redis"
  description = "Redis: entrada apenas dos SGs autorizados"
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "redis" {
  for_each                     = var.allowed_security_group_ids
  security_group_id            = aws_security_group.this.id
  referenced_security_group_id = each.value
  ip_protocol                  = "tcp"
  from_port                    = 6379
  to_port                      = 6379
  description                  = "Redis"
}

resource "aws_elasticache_replication_group" "this" {
  replication_group_id       = var.name
  description                = "ALVORVIA ${var.name}"
  engine                     = "redis"
  engine_version             = "7.1"
  node_type                  = var.node_type
  num_cache_clusters         = 1 + var.replicas
  automatic_failover_enabled = var.replicas > 0
  multi_az_enabled           = var.replicas > 0
  port                       = 6379
  subnet_group_name          = aws_elasticache_subnet_group.this.name
  security_group_ids         = [aws_security_group.this.id]
  at_rest_encryption_enabled = true
  kms_key_id                 = var.kms_key_arn
  transit_encryption_enabled = true
  snapshot_retention_limit   = var.replicas > 0 ? 3 : 0
  apply_immediately          = false
}

output "primary_cluster_id" {
  description = "Primeiro nó do grupo, usado nos alarmes."
  value       = "${var.name}-001"
}

output "primary_endpoint" {
  value = aws_elasticache_replication_group.this.primary_endpoint_address
}

output "security_group_id" {
  value = aws_security_group.this.id
}
