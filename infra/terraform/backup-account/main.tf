# Conta secundária: cofre que recebe a segunda cópia de segurança (RNF-DIS-03, ADR-0048). Aplicar com as
# credenciais dessa conta, antes do ambiente de produção.
#
# Pré-requisitos da AWS: as duas contas na mesma organização e a cópia entre contas do AWS Backup habilitada na
# conta de gerenciamento. Ver docs/operacao/implantacao-em-producao.md.

provider "aws" {
  region = "sa-east-1" # outra região seria transferência internacional (ADR-0048)
  default_tags {
    tags = {
      Project     = "alvorvia"
      Environment = "backup"
      ManagedBy   = "terraform"
    }
  }
}

variable "source_account_id" {
  description = "Conta de produção, a única que pode gravar cópias aqui."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.source_account_id))
    error_message = "Informe os 12 dígitos da conta de produção."
  }
}

data "aws_caller_identity" "current" {}

resource "aws_kms_key" "vault" {
  description             = "alvorvia - cofre da segunda copia"
  enable_key_rotation     = true
  deletion_window_in_days = 30
}

resource "aws_kms_alias" "vault" {
  name          = "alias/alvorvia-backup-copy"
  target_key_id = aws_kms_key.vault.key_id
}

resource "aws_backup_vault" "copy" {
  name        = "alvorvia-prod-copy"
  kms_key_arn = aws_kms_key.vault.arn

  lifecycle {
    prevent_destroy = true
    precondition {
      condition     = var.source_account_id != data.aws_caller_identity.current.account_id
      error_message = "O cofre da segunda cópia deve ficar em outra conta, não na de produção."
    }
  }
}

# Modo de governança. O modo de conformidade não pode ser desfeito nem pela AWS: decisão A VALIDAR com o DPO,
# porque impede apagar uma cópia a pedido do titular antes do prazo.
resource "aws_backup_vault_lock_configuration" "copy" {
  backup_vault_name  = aws_backup_vault.copy.name
  min_retention_days = 35
}

data "aws_iam_policy_document" "copy" {
  statement {
    sid       = "ReceiveCopies"
    actions   = ["backup:CopyIntoBackupVault"]
    resources = ["*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${var.source_account_id}:root"]
    }
  }
}

resource "aws_backup_vault_policy" "copy" {
  backup_vault_name = aws_backup_vault.copy.name
  policy            = data.aws_iam_policy_document.copy.json
}

output "copy_vault_arn" {
  description = "Valor de backup.copy_vault_arn em envs/prod."
  value       = aws_backup_vault.copy.arn
}
