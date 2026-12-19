# Bucket de arquivos (ADR-0012): prefixo por tenant, SSE-KMS, versionamento, sem acesso público,
# somente TLS. O acesso dos usuários é por URL pré-assinada emitida pela API.

variable "bucket_name" {
  type = string
}

variable "kms_key_arn" {
  type = string
}

variable "noncurrent_version_days" {
  description = "Por quantos dias versões anteriores são mantidas (recuperação de exclusão acidental)."
  type        = number
  default     = 90
}

variable "cors_allowed_origins" {
  description = "Origens do frontend autorizadas a enviar arquivos por URL pré-assinada."
  type        = list(string)
  default     = []
}

resource "aws_s3_bucket" "this" {
  bucket = var.bucket_name
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket                  = aws_s3_bucket.this.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "this" {
  bucket = aws_s3_bucket.this.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_versioning" "this" {
  bucket = aws_s3_bucket.this.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  bucket = aws_s3_bucket.this.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.kms_key_arn
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "this" {
  bucket = aws_s3_bucket.this.id
  rule {
    id     = "versoes-anteriores"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration {
      noncurrent_days = var.noncurrent_version_days
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

data "aws_iam_policy_document" "tls_only" {
  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.this.arn, "${aws_s3_bucket.this.arn}/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "this" {
  bucket     = aws_s3_bucket.this.id
  policy     = data.aws_iam_policy_document.tls_only.json
  depends_on = [aws_s3_bucket_public_access_block.this]
}

resource "aws_s3_bucket_cors_configuration" "this" {
  count  = length(var.cors_allowed_origins) > 0 ? 1 : 0
  bucket = aws_s3_bucket.this.id
  cors_rule {
    allowed_methods = ["PUT", "GET"]
    allowed_origins = var.cors_allowed_origins
    allowed_headers = ["content-type", "content-md5", "x-amz-*"]
    max_age_seconds = 3000
  }
}

output "bucket_name" {
  value = aws_s3_bucket.this.id
}

output "bucket_arn" {
  value = aws_s3_bucket.this.arn
}

# Antimalware (ADR-0029): o GuardDuty Malware Protection for S3 verifica cada objeto novo e
# grava a etiqueta GuardDutyMalwareScanStatus, que a API lê antes de liberar o download.
variable "malware_protection" {
  description = "Ativa o GuardDuty Malware Protection for S3 no bucket."
  type        = bool
  default     = true
}

data "aws_iam_policy_document" "guardduty_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["malware-protection-plan.guardduty.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "guardduty_scan" {
  statement {
    sid       = "ReadAndTag"
    actions   = ["s3:GetObject", "s3:GetObjectVersion", "s3:GetObjectTagging", "s3:GetObjectVersionTagging", "s3:PutObjectTagging", "s3:PutObjectVersionTagging"]
    resources = ["${aws_s3_bucket.this.arn}/*"]
  }
  statement {
    sid       = "Bucket"
    actions   = ["s3:ListBucket", "s3:GetBucketNotification", "s3:PutBucketNotification"]
    resources = [aws_s3_bucket.this.arn]
  }
  statement {
    sid       = "EventBridge"
    actions   = ["events:PutRule", "events:DeleteRule", "events:PutTargets", "events:RemoveTargets", "events:DescribeRule"]
    resources = ["arn:aws:events:*:*:rule/DO-NOT-DELETE-AmazonGuardDutyMalwareProtectionS3*"]
  }
  statement {
    sid       = "Kms"
    actions   = ["kms:Decrypt", "kms:GenerateDataKey"]
    resources = [var.kms_key_arn]
  }
}

resource "aws_iam_role" "guardduty" {
  count              = var.malware_protection ? 1 : 0
  name_prefix        = "gd-malware-"
  assume_role_policy = data.aws_iam_policy_document.guardduty_assume.json
}

resource "aws_iam_role_policy" "guardduty" {
  count  = var.malware_protection ? 1 : 0
  role   = aws_iam_role.guardduty[0].id
  policy = data.aws_iam_policy_document.guardduty_scan.json
}

resource "aws_guardduty_malware_protection_plan" "this" {
  count = var.malware_protection ? 1 : 0
  role  = aws_iam_role.guardduty[0].arn
  protected_resource {
    s3_bucket {
      bucket_name = aws_s3_bucket.this.id
    }
  }
  actions {
    tagging {
      status = "ENABLED"
    }
  }
  depends_on = [aws_iam_role_policy.guardduty]
}
