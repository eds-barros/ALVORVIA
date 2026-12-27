# Cópia diária do banco e dos arquivos em cofre próprio (RNF-DIS-03, ADR-0048). Complementa a recuperação
# pontual do RDS, que atende o RPO de 15 minutos mas some junto com a instância e a conta.

variable "name" {
  type = string
}

variable "kms_key_arn" {
  type = string
}

variable "resource_arns" {
  description = "Banco e bucket de arquivos."
  type        = list(string)
}

variable "retention_days" {
  type    = number
  default = 35
  validation {
    condition     = var.retention_days >= 35
    error_message = "O RNF-DIS-03 exige 35 dias de retenção."
  }
}

variable "copy_vault_arn" {
  description = "Cofre em outra conta, em sa-east-1 (ADR-0048). null: sem segunda cópia."
  type        = string
  default     = null
  validation {
    condition     = var.copy_vault_arn == null || can(regex("^arn:aws:backup:sa-east-1:[0-9]{12}:backup-vault:", var.copy_vault_arn))
    error_message = "A cópia deve ficar em sa-east-1: outra região seria transferência internacional (ADR-0048)."
  }
}

variable "alerts_topic_arn" {
  type = string
}

resource "aws_backup_vault" "this" {
  name        = var.name
  kms_key_arn = var.kms_key_arn
}

# Recusa apagar cópias com menos de 7 dias. Modo de governança: só quem pode remover a trava contorna a regra.
resource "aws_backup_vault_lock_configuration" "this" {
  backup_vault_name  = aws_backup_vault.this.name
  min_retention_days = 7
}

resource "aws_backup_vault_notifications" "this" {
  backup_vault_name   = aws_backup_vault.this.name
  sns_topic_arn       = var.alerts_topic_arn
  backup_vault_events = ["BACKUP_JOB_FAILED", "COPY_JOB_FAILED"]
}

resource "aws_backup_plan" "this" {
  name = var.name
  rule {
    rule_name         = "diario"
    target_vault_name = aws_backup_vault.this.name
    schedule          = "cron(0 7 * * ? *)" # 4h em Brasília, depois da janela do RDS
    start_window      = 60
    completion_window = 360
    lifecycle {
      delete_after = var.retention_days
    }
    dynamic "copy_action" {
      for_each = var.copy_vault_arn == null ? [] : [var.copy_vault_arn]
      content {
        destination_vault_arn = copy_action.value
        lifecycle {
          delete_after = var.retention_days
        }
      }
    }
  }
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["backup.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "this" {
  name               = "${var.name}-backup"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

resource "aws_iam_role_policy_attachment" "this" {
  for_each = toset([
    "service-role/AWSBackupServiceRolePolicyForBackup",
    "service-role/AWSBackupServiceRolePolicyForRestores",
    "AWSBackupServiceRolePolicyForS3Backup",
    "AWSBackupServiceRolePolicyForS3Restore",
  ])
  role       = aws_iam_role.this.name
  policy_arn = "arn:aws:iam::aws:policy/${each.value}"
}

resource "aws_backup_selection" "this" {
  name         = var.name
  plan_id      = aws_backup_plan.this.id
  iam_role_arn = aws_iam_role.this.arn
  resources    = var.resource_arns
}

output "retention_days" {
  value = var.retention_days
}
