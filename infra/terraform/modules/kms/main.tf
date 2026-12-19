# Chaves KMS gerenciadas pelo cliente, uma por finalidade (RNF-SEG-02, ADR-0013).
# Rotação anual automática habilitada.

variable "name" {
  type = string
}

variable "purposes" {
  description = "Finalidades, ex.: [\"data\", \"secrets\", \"logs\"]."
  type        = set(string)
}

variable "deletion_window_in_days" {
  type    = number
  default = 30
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

resource "aws_kms_key" "this" {
  for_each                = var.purposes
  description             = "${var.name} - ${each.key}"
  enable_key_rotation     = true
  deletion_window_in_days = var.deletion_window_in_days
  policy                  = data.aws_iam_policy_document.key.json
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
