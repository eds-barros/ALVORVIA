output "alb_dns_name" {
  value = module.alb.dns_name
}

output "ecr_repository_urls" {
  value = module.ecr.repository_urls
}

output "database_endpoint" {
  value = module.database.endpoint
}

output "database_master_secret_arn" {
  description = "Senha mestra gerenciada pelo RDS (uso restrito ao runbook de criação do usuário da aplicação)."
  value       = module.database.master_user_secret_arn
}

output "app_secret_arns" {
  value = module.secrets.secret_arns
}

output "cluster_name" {
  value = module.cluster.cluster_name
}

output "deploy_role_arn" {
  value = module.github_oidc.role_arn
}

output "email_from_address" {
  value = module.email.from_address
}

output "files_bucket" {
  value = module.storage.bucket_name
}

output "alerts_topic_arn" {
  value = module.monitoring.alerts_topic_arn
}
