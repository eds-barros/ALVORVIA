# Cluster ECS Fargate com Container Insights e namespace do Service Connect
# (descoberta interna: web → api, api/worker → pgbouncer).

variable "name" {
  type = string
}

variable "namespace" {
  description = "Namespace do Service Connect, ex.: alvorvia-dev.internal."
  type        = string
}

variable "logs_kms_key_arn" {
  type = string
}

variable "exec_logs_retention_days" {
  type    = number
  default = 90
}

resource "aws_service_discovery_http_namespace" "this" {
  name = var.namespace
}

resource "aws_cloudwatch_log_group" "exec" {
  name              = "/alvorvia/${var.name}/ecs-exec"
  retention_in_days = var.exec_logs_retention_days
  kms_key_id        = var.logs_kms_key_arn
}

resource "aws_ecs_cluster" "this" {
  name = var.name

  setting {
    name  = "containerInsights"
    value = "enhanced"
  }

  # ECS Exec (acesso de emergência) sempre auditado em log cifrado.
  configuration {
    execute_command_configuration {
      kms_key_id = var.logs_kms_key_arn
      logging    = "OVERRIDE"
      log_configuration {
        cloud_watch_encryption_enabled = true
        cloud_watch_log_group_name     = aws_cloudwatch_log_group.exec.name
      }
    }
  }

  service_connect_defaults {
    namespace = aws_service_discovery_http_namespace.this.arn
  }
}

resource "aws_ecs_cluster_capacity_providers" "this" {
  cluster_name       = aws_ecs_cluster.this.name
  capacity_providers = ["FARGATE", "FARGATE_SPOT"]
  default_capacity_provider_strategy {
    capacity_provider = "FARGATE"
    weight            = 1
  }
}

output "cluster_arn" {
  value = aws_ecs_cluster.this.arn
}

output "cluster_name" {
  value = aws_ecs_cluster.this.name
}

output "namespace_arn" {
  value = aws_service_discovery_http_namespace.this.arn
}
