# Autenticação do GitHub Actions na AWS por OIDC: sem chaves de acesso estáticas no CI.
# A role só pode ser assumida por workflows do repositório e dos ambientes indicados.

variable "name" {
  type = string
}

variable "github_repository" {
  description = "owner/repo"
  type        = string
}

variable "allowed_subjects" {
  description = "Claims `sub` permitidas, ex.: [\"environment:dev\"]."
  type        = list(string)
}

variable "create_provider" {
  description = "O provedor OIDC é único por conta: crie em apenas um ambiente."
  type        = bool
  default     = false
}

variable "policy_json" {
  description = "Permissões de deploy (push no ECR, atualização de serviços ECS, plan/apply)."
  type        = string
}

resource "aws_iam_openid_connect_provider" "github" {
  count          = var.create_provider ? 1 : 0
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_openid_connect_provider" "github" {
  count = var.create_provider ? 0 : 1
  url   = "https://token.actions.githubusercontent.com"
}

locals {
  provider_arn = var.create_provider ? aws_iam_openid_connect_provider.github[0].arn : data.aws_iam_openid_connect_provider.github[0].arn
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [local.provider_arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringLike"
      variable = "token.actions.githubusercontent.com:sub"
      values   = [for s in var.allowed_subjects : "repo:${var.github_repository}:${s}"]
    }
  }
}

resource "aws_iam_role" "deploy" {
  name                 = "${var.name}-github-deploy"
  assume_role_policy   = data.aws_iam_policy_document.assume.json
  max_session_duration = 3600
}

resource "aws_iam_role_policy" "deploy" {
  name   = "deploy"
  role   = aws_iam_role.deploy.id
  policy = var.policy_json
}

output "role_arn" {
  value = aws_iam_role.deploy.arn
}
