# Estado remoto no bucket criado pelo bootstrap da conta (ADR-0021). Bloqueio nativo do S3.
# Bucket e chave KMS ficam em backend.hcl (não versionado), pois incluem o ID da conta:
#   terraform init -backend-config=backend.hcl
terraform {
  backend "s3" {
    key          = "alvorvia/backup-account/terraform.tfstate"
    region       = "sa-east-1"
    encrypt      = true
    use_lockfile = true
  }
}
