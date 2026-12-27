# Alarmes operacionais (RNF-OBS-03, ADR-0026). Lê as linhas de log "http_request" e "system_health" da API e
# dos workers e as métricas do ALB, RDS e Redis. O que fazer em cada alarme: docs/operacao/monitoramento.md.
# Os limites são iniciais: os SLOs ainda estão A VALIDAR.

variable "name" {
  type = string
}

variable "kms_key_arn" {
  description = "Chave do tópico; a política dela autoriza o CloudWatch e o AWS Backup."
  type        = string
}

variable "alert_emails" {
  description = "Quem recebe os alarmes. Cada endereço precisa confirmar a inscrição pelo e-mail da AWS."
  type        = set(string)
  default     = []
}

variable "log_group_names" {
  description = "Grupos de log do backend por serviço: api, worker e beat."
  type        = map(string)
}

variable "alb_arn_suffix" {
  type = string
}

variable "target_group_arn_suffixes" {
  description = "Grupos de destino do ALB por serviço: api e web."
  type        = map(string)
}

variable "db_identifier" {
  type = string
}

variable "db_max_connections" {
  type = number
}

variable "redis_cluster_id" {
  description = "Nó primário na criação (<grupo>-001)."
  type        = string
}

variable "slow_request_ms" {
  description = "Acima disto, a requisição conta como lenta (p99 de leitura do RNF-DES-01)."
  type        = number
  default     = 800
}

locals {
  namespace = "ALVORVIA/${var.name}"

  # Campo da linha "system_health" → valor a partir do qual há problema.
  health_checks = {
    outbox_failed      = { threshold = 0, description = "Eventos que falharam em definitivo." }
    outbox_stuck       = { threshold = 0, description = "Eventos pendentes ha mais de 15 minutos." }
    emails_stuck       = { threshold = 0, description = "E-mails pendentes ha mais de 30 minutos." }
    audit_default_rows = { threshold = 0, description = "Auditoria fora da particao do mes." }
    probe_errors       = { threshold = 0, description = "Uma verificacao de saude falhou." }
    queue_depth        = { threshold = 1000, description = "Muitas tarefas a espera de um worker." }
  }

  database_alarms = {
    cpu         = { metric = "CPUUtilization", operator = "GreaterThanThreshold", threshold = 80 }
    storage     = { metric = "FreeStorageSpace", operator = "LessThanThreshold", threshold = 10 * 1024 * 1024 * 1024 }
    connections = { metric = "DatabaseConnections", operator = "GreaterThanThreshold", threshold = floor(var.db_max_connections * 0.8) }
  }
}

# ---------------------------------------------------------------- destino dos avisos
resource "aws_sns_topic" "alerts" {
  name              = "${var.name}-alertas"
  kms_master_key_id = var.kms_key_arn
}

data "aws_caller_identity" "current" {}

data "aws_iam_policy_document" "alerts" {
  statement {
    sid       = "Publicar"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.alerts.arn]
    principals {
      type        = "Service"
      identifiers = ["cloudwatch.amazonaws.com", "backup.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }
}

resource "aws_sns_topic_policy" "alerts" {
  arn    = aws_sns_topic.alerts.arn
  policy = data.aws_iam_policy_document.alerts.json
}

resource "aws_sns_topic_subscription" "email" {
  for_each  = var.alert_emails
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = each.value
}

# ---------------------------------------------------------------- métricas tiradas dos logs
resource "aws_cloudwatch_log_metric_filter" "requests" {
  for_each = {
    ApiRequests     = "{ $.event = \"http_request\" }"
    ApiServerErrors = "{ $.event = \"http_request\" && $.status >= 500 }"
    ApiSlowRequests = "{ $.event = \"http_request\" && $.duration_ms > ${var.slow_request_ms} }"
  }
  name           = "${var.name}-${each.key}"
  log_group_name = var.log_group_names["api"]
  pattern        = each.value
  metric_transformation {
    name      = each.key
    namespace = local.namespace
    value     = "1"
  }
}

resource "aws_cloudwatch_log_metric_filter" "errors" {
  for_each       = var.log_group_names
  name           = "${var.name}-erros-${each.key}"
  log_group_name = each.value
  pattern        = "{ $.level = \"error\" || $.level = \"critical\" }"
  metric_transformation {
    name      = "LoggedErrors"
    namespace = local.namespace
    value     = "1"
  }
}

resource "aws_cloudwatch_log_metric_filter" "health" {
  for_each       = local.health_checks
  name           = "${var.name}-saude-${each.key}"
  log_group_name = var.log_group_names["worker"]
  pattern        = "{ $.event = \"system_health\" && $.${each.key} >= 0 }"
  metric_transformation {
    name      = "Health_${each.key}"
    namespace = local.namespace
    value     = "$.${each.key}"
  }
}

resource "aws_cloudwatch_log_metric_filter" "heartbeat" {
  name           = "${var.name}-saude-batimento"
  log_group_name = var.log_group_names["worker"]
  pattern        = "{ $.event = \"system_health\" }"
  metric_transformation {
    name      = "HealthReports"
    namespace = local.namespace
    value     = "1"
  }
}

# ---------------------------------------------------------------- alarmes da API
resource "aws_cloudwatch_metric_alarm" "api_ratio" {
  for_each = {
    erros-5xx = { metric = "ApiServerErrors", percent = 1, description = "Mais de 1% das requisicoes da API com erro 5xx." }
    lentidao  = { metric = "ApiSlowRequests", percent = 5, description = "Mais de 5% das requisicoes da API acima do tempo limite." }
  }
  alarm_name          = "${var.name}-api-${each.key}"
  alarm_description   = each.value.description
  comparison_operator = "GreaterThanThreshold"
  threshold           = each.value.percent
  evaluation_periods  = 3
  datapoints_to_alarm = 2
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]

  metric_query {
    id          = "percentual"
    label       = "Percentual"
    return_data = true
    # Com poucas requisições, um único erro passaria do limite.
    expression = "IF(total >= 50, 100 * FILL(parte, 0) / total, 0)"
  }
  metric_query {
    id = "parte"
    metric {
      namespace   = local.namespace
      metric_name = each.value.metric
      period      = 300
      stat        = "Sum"
    }
  }
  metric_query {
    id = "total"
    metric {
      namespace   = local.namespace
      metric_name = "ApiRequests"
      period      = 300
      stat        = "Sum"
    }
  }
}

resource "aws_cloudwatch_metric_alarm" "no_healthy_target" {
  for_each            = var.target_group_arn_suffixes
  alarm_name          = "${var.name}-${each.key}-fora"
  alarm_description   = "Nenhuma tarefa do servico ${each.key} responde ao ALB."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HealthyHostCount"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 3
  comparison_operator = "LessThanThreshold"
  threshold           = 1
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
  dimensions = {
    LoadBalancer = var.alb_arn_suffix
    TargetGroup  = each.value
  }
}

resource "aws_cloudwatch_metric_alarm" "logged_errors" {
  alarm_name          = "${var.name}-erros-no-log"
  alarm_description   = "Mais de 10 erros registrados em 5 minutos na API ou nos workers."
  namespace           = local.namespace
  metric_name         = "LoggedErrors"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 10
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

# ---------------------------------------------------------------- alarmes de tarefas e agendador
# O relatório sai a cada 5 minutos. Sem ele, o agendador, os workers ou o Redis pararam.
resource "aws_cloudwatch_metric_alarm" "heartbeat" {
  alarm_name          = "${var.name}-tarefas-paradas"
  alarm_description   = "Nenhum relatorio de saude em 15 minutos: beat, workers ou Redis parados."
  namespace           = local.namespace
  metric_name         = "HealthReports"
  statistic           = "Sum"
  period              = 900
  evaluation_periods  = 1
  comparison_operator = "LessThanThreshold"
  threshold           = 1
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "health" {
  for_each            = local.health_checks
  alarm_name          = "${var.name}-saude-${each.key}"
  alarm_description   = each.value.description
  namespace           = local.namespace
  metric_name         = "Health_${each.key}"
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 2
  comparison_operator = "GreaterThanThreshold"
  threshold           = each.value.threshold
  treat_missing_data  = "ignore" # a falta do relatório já tem alarme próprio
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}

# ---------------------------------------------------------------- alarmes de dados
resource "aws_cloudwatch_metric_alarm" "database" {
  for_each            = local.database_alarms
  alarm_name          = "${var.name}-banco-${each.key}"
  alarm_description   = "PostgreSQL: ${each.value.metric} fora do limite."
  namespace           = "AWS/RDS"
  metric_name         = each.value.metric
  statistic           = "Average"
  period              = 300
  evaluation_periods  = 3
  comparison_operator = each.value.operator
  threshold           = each.value.threshold
  treat_missing_data  = "missing"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
  dimensions = {
    DBInstanceIdentifier = var.db_identifier
  }
}

# O Redis guarda as filas: se encher, tarefas se perdem.
resource "aws_cloudwatch_metric_alarm" "redis_memory" {
  alarm_name          = "${var.name}-redis-memoria"
  alarm_description   = "Redis com mais de 75% da memoria em uso."
  namespace           = "AWS/ElastiCache"
  metric_name         = "DatabaseMemoryUsagePercentage"
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 2
  comparison_operator = "GreaterThanThreshold"
  threshold           = 75
  treat_missing_data  = "missing"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
  dimensions = {
    CacheClusterId = var.redis_cluster_id
  }
}

output "alerts_topic_arn" {
  value = aws_sns_topic.alerts.arn
}

output "health_checks" {
  description = "Campos da linha system_health vigiados."
  value       = keys(local.health_checks)
}
