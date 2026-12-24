"""Configurações de teste.

Fornece valores padrão seguros apenas para teste, de modo que verificações sem banco
(lint, mypy, ``manage.py check``, ``makemigrations --check`` e testes unitários) rodem sem ``.env``.
Testes marcados com ``postgres`` exigem ``DATABASE_URL`` apontando para um PostgreSQL 16.
"""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key-not-for-production-use-000000")
os.environ.setdefault("DATABASE_URL", "postgres://alvorvia:alvorvia@localhost:5432/alvorvia")
# Chave Fernet fixa de teste (32 bytes base64). Nunca usar fora de testes.
os.environ.setdefault("FIELD_ENCRYPTION_KEYS", "YWx2b3J2aWEtdGVzdC1vbmx5LWZlcm5ldC1rZXktMzI=")
os.environ.setdefault("PII_HMAC_KEY", "test-only-hmac-key")
os.environ.setdefault("JWT_SIGNING_KEY", "test-only-jwt-signing-key-not-for-production-0000")

from .base import *

ALLOWED_HOSTS = ["*"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # velocidade nos testes
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "KEY_FUNCTION": "django_tenants.cache.make_key",
        "REVERSE_KEY_FUNCTION": "django_tenants.cache.reverse_key",
    },
    "global": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "global"},
}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
TENANT_HEADER_HOSTS = ["api", "testserver"]
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
LOGGING["root"]["level"] = "WARNING"  # type: ignore[index]

# Valores fixos: o backend/.env do desenvolvedor (lido pelo base.py) não pode mudar os testes.
ALVORVIA_BASE_DOMAIN = "alvorvia.com.br"
ALVORVIA_CONSOLE_HOST = f"console.{ALVORVIA_BASE_DOMAIN}"
ALVORVIA_PUBLIC_SCHEME = "https"
ALVORVIA_PUBLIC_PORT = ""
TRUSTED_PROXY_COUNT = 0
REST_FRAMEWORK["NUM_PROXIES"] = TRUSTED_PROXY_COUNT
MFA_ENFORCED = True
ADDRESS_LOOKUP_PROVIDER = "fake"
DOCUMENTS_STORAGE = "local"
DOCUMENTS_SCAN_INLINE = True
DOCUMENTS_LOCAL_ROOT = str(BASE_DIR / ".test-media")
SIGNATURE_ALLOW_FAKE = True
PAYMENT_ALLOW_FAKE = True
