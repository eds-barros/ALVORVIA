# Chaves KMS gerenciadas pelo cliente, uma por finalidade (RNF-SEG-02, ADR-0013).
# Rotação anual automática habilitada.

variable "name" {
  type = string
}

variable "purposes" {
  description = "Finalidades, ex.: [\"data\", \"secrets\", \"logs\", \"alerts\"]."
  type        = set(string)
}

variable "deletion_window_in_days" {
  type    = number
  default = 30
}

variable "copy_account_id" {
  description = "Conta que recebe a segunda cópia de segurança (ADR-0048): precisa ler a chave de dados para recifrar. null: nenhuma."
  type        = string
  default     = null
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

data "aws_iam_policy_document" "key" {
  # Administração pela conta (IAM decide quem pode usar cada chave).
  statement {
    sid       = "AccountAdministration"
    actions   = ["kms:*"]
    resources = ["*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.current.account_id}:root"]
    }
  }

  # O CloudWatch Logs precisa usar a chave para cifrar grupos de log desta conta.
  statement {
    sid       = "CloudWatchLogs"
    actions   = ["kms:Encrypt*", "kms:Decrypt*", "kms:ReEncrypt*", "kms:GenerateDataKey*", "kms:Describe*"]
    resources = ["*"]
    principals {
      type        = "Service"
      identifiers = ["logs.${data.aws_region.current.region}.amazonaws.com"]
    }
    condition {
      test     = "ArnLike"
      variable = "kms:EncryptionContext:aws:logs:arn"
      values   = ["arn:aws:logs:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:log-group:*"]
    }
  }
}

# Tópico de alarmes: quem publica precisa usar a chave. Só entra na chave "alerts".
data "aws_iam_policy_document" "alerts" {
  source_policy_documents = [data.aws_iam_policy_document.key.json]
  statement {
    sid       = "AlarmPublishers"
    actions   = ["kms:Decrypt", "kms:GenerateDataKey*"]
    resources = ["*"]
    principals {
      type        = "Service"
      identifiers = ["cloudwatch.amazonaws.com", "backup.amazonaws.com"]
    }
  }
}

# Cópia do RDS para outra conta: ela decifra com esta chave e cifra com a do cofre de lá. Só entra na chave "data".
data "aws_iam_policy_document" "data" {
  source_policy_documents = [data.aws_iam_policy_document.key.json]
  dynamic "statement" {
    for_each = var.copy_account_id == null ? [] : [var.copy_account_id]
    content {
      sid       = "BackupCopyAccount"
      actions   = ["kms:Decrypt", "kms:DescribeKey", "kms:GenerateDataKey*", "kms:ReEncrypt*"]
      resources = ["*"]
      principals {
        type        = "AWS"
        identifiers = ["arn:aws:iam::${statement.value}:root"]
      }
    }
  }
  dynamic "statement" {
    for_each = var.copy_account_id == null ? [] : [var.copy_account_id]
    content {
      sid       = "BackupCopyAccountGrants"
      actions   = ["kms:CreateGrant", "kms:ListGrants", "kms:RevokeGrant"]
      resources = ["*"]
      principals {
        type        = "AWS"
        identifiers = ["arn:aws:iam::${statement.value}:root"]
      }
      condition {
        test     = "Bool"
        variable = "kms:GrantIsForAWSResource"
        values   = ["true"]
      }
    }
  }
}

locals {
  policies = {
    alerts = data.aws_iam_policy_document.alerts.json
    data   = data.aws_iam_policy_document.data.json
  }
}

resource "aws_kms_key" "this" {
  for_each                = var.purposes
  description             = "${var.name} - ${each.key}"
  enable_key_rotation     = true
  deletion_window_in_days = var.deletion_window_in_days
  policy                  = lookup(local.policies, each.key, data.aws_iam_policy_document.key.json)
}

resource "aws_kms_alias" "this" {
  for_each      = var.purposes
  name          = "alias/${var.name}-${each.key}"
  target_key_id = aws_kms_key.this[each.key].key_id
}

output "key_arns" {
  description = "ARN da chave por finalidade."
  value       = { for k, v in aws_kms_key.this : k => v.arn }
}
