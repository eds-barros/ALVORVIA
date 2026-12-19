# Contêineres de segredos da aplicação no Secrets Manager.
#
# Os VALORES não são definidos pelo Terraform (ficariam no estado). Eles são gravados pelo
# runbook de provisionamento (docs/infraestrutura/terraform.md §5) com `aws secretsmanager
# put-secret-value`. As tarefas ECS leem os segredos na inicialização.

variable "name" {
  type = string
}

variable "secret_names" {
  description = "Nomes lógicos, ex.: django-secret-key, field-encryption-keys."
  type        = set(string)
}

variable "kms_key_arn" {
  type = string
}

variable "recovery_window_in_days" {
  type    = number
  default = 30
}

resource "aws_secretsmanager_secret" "this" {
  for_each                = var.secret_names
  name                    = "${var.name}/${each.key}"
  kms_key_id              = var.kms_key_arn
  recovery_window_in_days = var.recovery_window_in_days
}

output "secret_arns" {
  value = { for k, v in aws_secretsmanager_secret.this : k => v.arn }
}
