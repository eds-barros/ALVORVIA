# Envio de e-mails pelo Amazon SES em sa-east-1 (RF-COM-002, DT-18). O backend envia pela API, com a função da
# tarefa ECS: não há usuário IAM nem senha SMTP para guardar e trocar.

variable "name" {
  type = string
}

variable "domain" {
  description = "Domínio do remetente (o do ambiente)."
  type        = string
}

variable "hosted_zone_id" {
  type = string
}

variable "alerts_topic_arn" {
  type = string
}

variable "dmarc_policy" {
  description = "O que o destinatário faz com mensagem que não passa no DMARC. Comece em none e endureça depois de ler os relatórios."
  type        = string
  default     = "none"
  validation {
    condition     = contains(["none", "quarantine", "reject"], var.dmarc_policy)
    error_message = "Use none, quarantine ou reject."
  }
}

data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

locals {
  from_address = "nao-responda@${var.domain}"
  mail_from    = "mail.${var.domain}"
}

resource "aws_sesv2_configuration_set" "this" {
  configuration_set_name = var.name
  # Sem TLS no servidor do destinatário, a mensagem não sai: o texto pode citar alunos.
  delivery_options {
    tls_policy = "REQUIRE"
  }
  reputation_options {
    reputation_metrics_enabled = true
  }
  # Endereço que devolveu ou marcou como spam entra na lista de supressão da conta.
  suppression_options {
    suppressed_reasons = ["BOUNCE", "COMPLAINT"]
  }
}

resource "aws_sesv2_email_identity" "this" {
  email_identity         = var.domain
  configuration_set_name = aws_sesv2_configuration_set.this.configuration_set_name
  dkim_signing_attributes {
    next_signing_key_length = "RSA_2048_BIT"
  }
}

# O SES devolve sempre três chaves DKIM.
resource "aws_route53_record" "dkim" {
  count   = 3
  zone_id = var.hosted_zone_id
  name    = "${aws_sesv2_email_identity.this.dkim_signing_attributes[0].tokens[count.index]}._domainkey.${var.domain}"
  type    = "CNAME"
  ttl     = 600
  records = ["${aws_sesv2_email_identity.this.dkim_signing_attributes[0].tokens[count.index]}.dkim.amazonses.com"]
}

resource "aws_sesv2_email_identity_mail_from_attributes" "this" {
  email_identity         = aws_sesv2_email_identity.this.email_identity
  mail_from_domain       = local.mail_from
  behavior_on_mx_failure = "REJECT_MESSAGE"
  depends_on             = [aws_route53_record.mail_from_mx]
}

resource "aws_route53_record" "mail_from_mx" {
  zone_id = var.hosted_zone_id
  name    = local.mail_from
  type    = "MX"
  ttl     = 600
  records = ["10 feedback-smtp.${data.aws_region.current.region}.amazonses.com"]
}

resource "aws_route53_record" "mail_from_spf" {
  zone_id = var.hosted_zone_id
  name    = local.mail_from
  type    = "TXT"
  ttl     = 600
  records = ["v=spf1 include:amazonses.com ~all"]
}

resource "aws_route53_record" "dmarc" {
  zone_id = var.hosted_zone_id
  name    = "_dmarc.${var.domain}"
  type    = "TXT"
  ttl     = 600
  records = ["v=DMARC1; p=${var.dmarc_policy}"]
}

# Acima destes índices a AWS pode colocar a conta em revisão e suspender o envio. As métricas são da conta toda.
resource "aws_cloudwatch_metric_alarm" "reputation" {
  for_each = {
    devolucoes = { metric = "Reputation.BounceRate", threshold = 0.05 }
    spam       = { metric = "Reputation.ComplaintRate", threshold = 0.001 }
  }
  alarm_name          = "${var.name}-email-${each.key}"
  alarm_description   = "Indice de ${each.key} de e-mail perto do limite que suspende o envio."
  namespace           = "AWS/SES"
  metric_name         = each.value.metric
  statistic           = "Average"
  period              = 3600
  evaluation_periods  = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = each.value.threshold
  treat_missing_data  = "ignore"
  alarm_actions       = [var.alerts_topic_arn]
  ok_actions          = [var.alerts_topic_arn]
}

output "from_address" {
  value = local.from_address
}

output "configuration_set" {
  value = aws_sesv2_configuration_set.this.configuration_set_name
}

output "configuration_set_arn" {
  value = aws_sesv2_configuration_set.this.arn
}

output "identity_arns" {
  description = "Na sandbox do SES a permissão também é conferida no destinatário; quem limita o uso é o remetente."
  value       = "arn:aws:ses:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:identity/*"
}
