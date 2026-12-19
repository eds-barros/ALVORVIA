"""Produção e staging (AWS ECS Fargate, ADR-0008)."""

from .base import *

DEBUG = False
MFA_ENFORCED = True  # RN-IAM-003: nunca desligável fora do ambiente local

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_REFERRER_POLICY = "same-origin"

if len(FIELD_ENCRYPTION_KEYS) == 0:
    raise RuntimeError("FIELD_ENCRYPTION_KEYS é obrigatório em produção (ADR-0013).")

# Documentos sempre no S3 em produção (ADR-0012); o bucket vem do ambiente.
DOCUMENTS_STORAGE = "s3"
DOCUMENTS_BUCKET = env.str("DOCUMENTS_BUCKET")
