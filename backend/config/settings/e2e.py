"""Testes de ponta a ponta (C9.3, docs/operacao/testes-ponta-a-ponta.md): banco próprio e descartável.

Tudo fixo aqui: o ``backend/.env`` do desenvolvedor não pode mudar o resultado. As chaves são públicas e só servem
a este banco, que é apagado e recriado a cada execução.
"""

import os

os.environ.update(
    {
        "DJANGO_SECRET_KEY": "e2e-only-secret-key-not-for-production-use-0000000",
        "FIELD_ENCRYPTION_KEYS": "YWx2b3J2aWEtdGVzdC1vbmx5LWZlcm5ldC1rZXktMzI=",
        "PII_HMAC_KEY": "e2e-only-hmac-key",
        "JWT_SIGNING_KEY": "e2e-only-jwt-signing-key-not-for-production-0000",
        "ALVORVIA_ENVIRONMENT": "local",
        "ALVORVIA_LOCAL_INMEMORY": "true",
        "ALVORVIA_BASE_DOMAIN": "alvorvia.localhost",
        "ALVORVIA_CONSOLE_HOST": "console.alvorvia.localhost",
        "ALVORVIA_PUBLIC_SCHEME": "http",
        "ALVORVIA_PUBLIC_PORT": "3020",
        # Como em produção (RN-IAM-003): Secretaria, Financeiro e Administrador passam pela segunda etapa.
        "ALVORVIA_MFA_ENFORCED": "true",
        "DATABASE_POOL_MODE": "session",
        "PERF_DATABASE_NAME": "alvorvia_e2e_perf",
        "TENANT_HEADER_HOSTS": "localhost,127.0.0.1",
        "TRUSTED_PROXY_COUNT": "1",
        "ADDRESS_LOOKUP_PROVIDER": "fake",
        "VAPID_PRIVATE_KEY": "",
        "LOG_LEVEL": "WARNING",
    }
)
os.environ.setdefault("DATABASE_URL", "postgres://alvorvia:alvorvia@localhost:5432/alvorvia")

from .perf import *

DOCUMENTS_LOCAL_ROOT = str(BASE_DIR / ".test-media")

# O runserver atende cada conexão em uma linha nova: conexões persistentes ficariam presas até o banco recusar outras.
CONN_MAX_AGE = 0
DATABASES["default"]["CONN_MAX_AGE"] = CONN_MAX_AGE
