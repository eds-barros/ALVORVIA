"""Configurações comuns a todos os ambientes.

Valores sensíveis vêm sempre de variáveis de ambiente (ver ``.env.example``).
Decisões relevantes: ADR-0003 (schema por tenant), ADR-0013 (criptografia de campos),
ADR-0015 (Django 5.2 LTS) e multi-tenancy §9.1 (PgBouncer e ``search_path``).
"""

from __future__ import annotations

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

# ------------------------------------------------------------------ núcleo
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS: list[str] = env.list("DJANGO_ALLOWED_HOSTS", default=[])
ENVIRONMENT = env("ALVORVIA_ENVIRONMENT", default="local")

# ------------------------------------------------------------------ apps (ADR-0003)
SHARED_APPS = [
    "django_tenants",
    "apps.core",
    "apps.platform",
    "apps.identity",
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.admin",
    "django.contrib.postgres",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    # Trilha da plataforma no public (DT-01); cada tenant tem a sua tabela no próprio schema.
    "apps.audit",
]

TENANT_APPS = [
    "django.contrib.contenttypes",
    "apps.core",
    "apps.audit",
    "apps.access",
    "apps.institution",
    "apps.people",
    "apps.documents",
    "apps.curriculum",
    "apps.communication",
    "apps.portal",
    "apps.imports",
    "apps.enrollment",
    "apps.academic",
    "apps.finance",
    "apps.privacy",
    "apps.pedagogical",
    "apps.scheduling",
    "apps.supplies",
]

INSTALLED_APPS = SHARED_APPS + [app for app in TENANT_APPS if app not in SHARED_APPS]

TENANT_MODEL = "platform.Tenant"
TENANT_DOMAIN_MODEL = "platform.Domain"
PUBLIC_SCHEMA_NAME = "public"
PUBLIC_SCHEMA_URLCONF = "config.urls_public"
ROOT_URLCONF = "config.urls_tenant"
SHOW_PUBLIC_IF_NO_TENANT_FOUND = False
# R-A03: reaplica o search_path em todo cursor (nunca confiar em estado da conexão).
TENANT_LIMIT_SET_CALLS = False

AUTH_USER_MODEL = "identity.User"

MIDDLEWARE = [
    "apps.core.middleware.HealthCheckMiddleware",
    # Antes da resolução de tenant: erros do middleware também levam o request_id.
    "apps.core.middleware.RequestContextMiddleware",
    "apps.core.middleware.RequestHardeningMiddleware",
    # Resolve o tenant por domínio ou, no host interno do BFF, por X-Tenant (DT-09, ADR-0023).
    "apps.platform.middleware.TenantResolutionMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ------------------------------------------------------------------ banco de dados
DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["ENGINE"] = "django_tenants.postgresql_backend"
# Multi-tenancy §9.1: SET search_path e consultas na mesma transação (mesma conexão de servidor no PgBouncer).
DATABASES["default"]["ATOMIC_REQUESTS"] = True
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DATABASE_CONN_MAX_AGE", default=0)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
DATABASE_POOL_MODE = env("DATABASE_POOL_MODE", default="session")
if DATABASE_POOL_MODE == "transaction":
    # Cursores no servidor não sobrevivem à troca de conexão do PgBouncer em modo transação.
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
DATABASE_ROUTERS = ("django_tenants.routers.TenantSyncRouter",)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ------------------------------------------------------------------ senhas (Argon2id)
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ------------------------------------------------------------------ i18n (RNF-USA-03)
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# ------------------------------------------------------------------ cache e Celery
REDIS_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        # R-A01: chaves sempre prefixadas pelo schema do tenant.
        "KEY_FUNCTION": "django_tenants.cache.make_key",
        "REVERSE_KEY_FUNCTION": "django_tenants.cache.reverse_key",
    },
    # Chaves globais (sem prefixo de schema): bloqueio de login, tokens de uso único, resolução
    # de tenant. Usar somente para dados de identidade e plataforma, nunca dados de tenant.
    "global": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": "alv-global",
    },
}

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = None
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_DEFAULT_QUEUE = "default"
#: Filas somadas no relatório de saúde; as mesmas que o worker consome (``-Q``).
CELERY_QUEUES_WATCHED = ("default", "events")
CELERY_TASK_ROUTES = {
    "apps.core.tasks.*": {"queue": "events"},
    "apps.platform.tasks.*": {"queue": "default"},
    "apps.identity.tasks.*": {"queue": "default"},
}
# Consulta de CEP (porta AddressLookup em apps.people.address_lookup): "viacep" ou "fake".
ADDRESS_LOOKUP_PROVIDER = env.str("ADDRESS_LOOKUP_PROVIDER", default="viacep")
ADDRESS_LOOKUP_TIMEOUT_SECONDS = env.float("ADDRESS_LOOKUP_TIMEOUT_SECONDS", default=3.0)

# Documentos (ADR-0012): "s3" em produção; "local" em desenvolvimento e testes.
DOCUMENTS_STORAGE = env.str("DOCUMENTS_STORAGE", default="local")
DOCUMENTS_BUCKET = env.str("DOCUMENTS_BUCKET", default="")
DOCUMENTS_REGION = env.str("DOCUMENTS_REGION", default="sa-east-1")
DOCUMENTS_KMS_KEY_ID = env.str("DOCUMENTS_KMS_KEY_ID", default="")
DOCUMENTS_LOCAL_ROOT = env.str("DOCUMENTS_LOCAL_ROOT", default=str(BASE_DIR / ".media"))
# Abaixo do limite de 10 MB do BFF (frontend/src/lib/bff/upstream.ts), com folga para o multipart.
DOCUMENTS_MAX_BYTES = env.int("DOCUMENTS_MAX_BYTES", default=8 * 1024 * 1024)
DOCUMENTS_SCAN_INLINE = env.bool("DOCUMENTS_SCAN_INLINE", default=False)

# Assinatura eletrônica (ADR-0018): o adaptador falso só vale em desenvolvimento e testes.
SIGNATURE_ALLOW_FAKE = False
# Só ligar depois da homologação do adaptador no ambiente de testes, registrada no ADR-0018.
SIGNATURE_ALLOW_PRODUCTION = env.bool("SIGNATURE_ALLOW_PRODUCTION", default=False)
SIGNATURE_TIMEOUT_SECONDS = env.float("SIGNATURE_TIMEOUT_SECONDS", default=20.0)
SIGNATURE_USER_AGENT = env.str("SIGNATURE_USER_AGENT", default="erp-escolar/1.0")

# Gateway de pagamento (ADR-0017, ADR-0041). O adaptador falso só vale em desenvolvimento e testes.
PAYMENT_ALLOW_FAKE = False
# Só ligar depois da homologação do adaptador em sandbox, registrada no ADR-0017.
PAYMENT_ALLOW_PRODUCTION = env.bool("PAYMENT_ALLOW_PRODUCTION", default=False)
PAYMENT_TIMEOUT_SECONDS = env.float("PAYMENT_TIMEOUT_SECONDS", default=10.0)
PAYMENT_USER_AGENT = env.str("PAYMENT_USER_AGENT", default="erp-escolar/1.0")

# Importação (ADR-0031): limites do arquivo e prazo de guarda do conteúdo das linhas (A VALIDAR).
IMPORTS_MAX_BYTES = env.int("IMPORTS_MAX_BYTES", default=5 * 1024 * 1024)
IMPORTS_MAX_ROWS = env.int("IMPORTS_MAX_ROWS", default=5000)
IMPORTS_RETENTION_DAYS = env.int("IMPORTS_RETENTION_DAYS", default=90)

CELERY_BEAT_SCHEDULE = {
    "people-majority-review": {
        "task": "apps.people.tasks.majority_review_all_tenants",
        "schedule": 24 * 60 * 60.0,
    },
    "dispatch-outbox-all-tenants": {
        "task": "apps.core.tasks.dispatch_outbox_all_tenants",
        "schedule": env.float("OUTBOX_SWEEP_SECONDS", default=30.0),
    },
    "communication-send-pending-emails": {
        "task": "apps.communication.tasks.send_pending_emails_all_tenants",
        "schedule": env.float("EMAIL_SWEEP_SECONDS", default=60.0),
    },
    "enrollment-process-contracts": {
        "task": "apps.enrollment.tasks.process_contracts_all_tenants",
        "schedule": env.float("CONTRACT_SWEEP_SECONDS", default=60.0),
    },
    "finance-process-charges": {
        "task": "apps.finance.tasks.process_charges_all_tenants",
        "schedule": env.float("CHARGE_SWEEP_SECONDS", default=60.0),
    },
    "finance-issue-charges": {
        "task": "apps.finance.tasks.issue_charges_all_tenants",
        "schedule": 60 * 60.0,
    },
    "finance-send-reminders": {
        "task": "apps.finance.tasks.send_reminders_all_tenants",
        "schedule": 60 * 60.0,
    },
    "enrollment-apply-movements": {
        "task": "apps.enrollment.tasks.apply_movements_all_tenants",
        "schedule": 60 * 60.0,
    },
    "academic-attendance-alerts": {
        "task": "apps.academic.tasks.attendance_alerts_all_tenants",
        "schedule": 24 * 60 * 60.0,
    },
    "enrollment-purge-pre-enrollments": {
        "task": "apps.enrollment.tasks.purge_pre_enrollments_all_tenants",
        "schedule": 24 * 60 * 60.0,
    },
    "privacy-close-expired": {
        "task": "apps.privacy.tasks.close_expired_all_tenants",
        "schedule": 24 * 60 * 60.0,
    },
    "imports-purge-expired": {
        "task": "apps.imports.tasks.purge_expired_all_tenants",
        "schedule": 24 * 60 * 60.0,
    },
    "report-health": {
        "task": "apps.core.tasks.report_health",
        "schedule": 5 * 60.0,
        # Uma rodada atrasada não acumula: a seguinte traz números mais novos.
        "options": {"expires": 5 * 60},
    },
    "ensure-audit-partitions": {
        "task": "apps.audit.tasks.ensure_audit_partitions_all_tenants",
        "schedule": 6 * 60 * 60.0,
    },
}

# ------------------------------------------------------------------ Proxies confiáveis
# Quantidade de proxies confiáveis que acrescentam o IP ao X-Forwarded-For (ALB = 1). Define o IP
# do cliente na auditoria e no rate limiting; 0 usa REMOTE_ADDR (desenvolvimento sem proxy).
TRUSTED_PROXY_COUNT: int = env.int("TRUSTED_PROXY_COUNT", default=0)

# ------------------------------------------------------------------ DRF e OpenAPI
REST_FRAMEWORK = {
    # Mesmo critério de ``apps.core.middleware.client_ip`` (o DRF trata None como "XFF inteiro").
    "NUM_PROXIES": TRUSTED_PROXY_COUNT,
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.identity.authentication.TenantJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_RATES": {
        # Por IP, além do bloqueio por conta (RN-IAM-002).
        "auth": env("THROTTLE_AUTH", default="20/min"),
        "auth_sensitive": env("THROTTLE_AUTH_SENSITIVE", default="5/min"),
        # Formulário público de pré-matrícula (sem login).
        "public_form": env("THROTTLE_PUBLIC_FORM", default="30/min"),
        # Consulta de CEP pelo portal: chama um serviço externo.
        "address_lookup": env("THROTTLE_ADDRESS_LOOKUP", default="30/min"),
    },
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.api.pagination.StandardPagination",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.api.exceptions.problem_exception_handler",
    "UNAUTHENTICATED_USER": None,
}
SPECTACULAR_SETTINGS = {
    "TITLE": "ALVORVIA API",
    "DESCRIPTION": "API da plataforma ALVORVIA Gestão Educacional.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # O schema da API não é público em staging/produção; o ambiente local libera (local.py).
    "SERVE_PERMISSIONS": ["rest_framework.permissions.IsAuthenticated"],
    "SCHEMA_PATH_PREFIX": r"/api/v[0-9]+",
    # Nomes estáveis para enums homônimos (evita sufixos de hash no cliente TypeScript).
    "ENUM_NAME_OVERRIDES": {
        "AnnouncementStatusEnum": "apps.communication.models.Announcement.Status",
        "EmailDeliveryStatusEnum": "apps.communication.models.EmailDelivery.Status",
        "DataSubjectRequestChannelEnum": "apps.privacy.models.DataSubjectRequest.Channel",
        "DataSubjectRequestKindEnum": "apps.privacy.models.DataSubjectRequest.Kind",
        "DataSubjectRequestStatusEnum": "apps.privacy.models.DataSubjectRequest.Status",
        "TimetableStatusEnum": "apps.scheduling.models.Timetable.Status",
        "StockMeasureEnum": "apps.supplies.models.StockItem.Measure",
        "StockMovementKindEnum": "apps.supplies.models.StockMovement.Kind",
        "StockMovementInputKindEnum": "apps.supplies.api.serializers.WRITABLE_KINDS",
        "SupplyRequestStatusEnum": "apps.supplies.models.SupplyRequest.Status",
        "OccurrenceStatusEnum": "apps.pedagogical.models.Occurrence.Status",
        "OccurrenceMeasureEnum": "apps.pedagogical.models.Occurrence.Measure",
        "OccurrenceSeverityEnum": "apps.pedagogical.models.OccurrenceType.Severity",
        "OccurrenceAckChannelEnum": "apps.pedagogical.models.OccurrenceAcknowledgement.Channel",
        "PersonChangeStatusEnum": "apps.people.models.PersonChangeRequest.Status",
        "PersonChangeFieldEnum": "apps.people.models.CRITICAL_FIELDS",
        "ImportJobStatusEnum": "apps.imports.models.ImportJob.Status",
        "ImportRowStatusEnum": "apps.imports.models.ImportRow.Status",
        "ImportJobKindEnum": "apps.imports.models.ImportJob.Kind",
        "DunningOutcomeEnum": "apps.finance.models.DunningNotice.Outcome",
        "DiaryClosureStatusEnum": "apps.academic.models.DiaryClosure.Status",
        "ClassResultStatusEnum": "apps.academic.models.ClassResult.Status",
        "StudentOutcomeEnum": "apps.academic.models.Outcome",
        "GradingKindEnum": "apps.academic.models.GradingScheme.Kind",
        "GradingFormulaEnum": "apps.academic.models.GradingScheme.Formula",
        "GradingRoundingEnum": "apps.academic.models.GradingScheme.Rounding",
        "RecoveryPolicyEnum": "apps.academic.models.GradingScheme.Recovery",
        "AssessmentKindEnum": "apps.academic.models.Assessment.Kind",
        "AttendanceStatusEnum": "apps.academic.models.Attendance.Status",
        "InstallmentStatusEnum": "apps.finance.models.Installment.Status",
        "DiscountGrantStatusEnum": "apps.finance.models.DiscountGrant.Status",
        "PayableStatusEnum": "apps.finance.models.Payable.Status",
        "DiscountKindEnum": "apps.finance.models.DiscountType.Kind",
        "PaymentMethodEnum": "apps.finance.models.Payment.Method",
        "DiscountStackingEnum": "apps.finance.models.Stacking",
        "ChangePolicyEnum": "apps.finance.models.ChangePolicy",
        "LateEntryEnum": "apps.finance.models.PaymentPlan.LateEntry",
        "EnrollmentStatusEnum": "apps.enrollment.models.Enrollment.Status",
        "MovementKindEnum": "apps.enrollment.models.EnrollmentMovement.Kind",
        "MovementStatusEnum": "apps.enrollment.models.EnrollmentMovement.Status",
        "PreEnrollmentStatusEnum": "apps.enrollment.models.PreEnrollment.Status",
        "PreEnrollmentRelationshipEnum": "apps.enrollment.models.PreEnrollment.Relationship",
        "GuardianshipRelationshipEnum": "apps.people.models.GuardianshipLink.Relationship",
        "ContractStatusEnum": "apps.enrollment.models.Contract.Status",
        "DocumentHolderEnum": "apps.enrollment.models.Holder",
        "EnrollmentKindEnum": "apps.enrollment.models.Enrollment.Kind",
        "NotificationChannelEnum": "apps.communication.models.Channel",
        "NotificationCategoryEnum": "apps.communication.models.Category",
        "ClassGroupStatusEnum": "apps.curriculum.models.ClassGroup.Status",
        "SectionStatusEnum": "apps.curriculum.models.Section.Status",
        "ShiftEnum": "apps.curriculum.models.Shift",
        "TeachingRoleEnum": "apps.curriculum.models.TeachingAssignment.Role",
        "UnitKindEnum": "apps.institution.models.Unit.Kind",
        "AcademicPeriodKindEnum": "apps.institution.models.AcademicPeriod.Kind",
        "AcademicPeriodStatusEnum": "apps.institution.models.AcademicPeriod.Status",
        "CalendarEventKindEnum": "apps.institution.models.CalendarEvent.Kind",
        "GradingPeriodStatusEnum": "apps.institution.models.GradingPeriod.Status",
        "CategoryEnum": "apps.people.models.SpecialNeed.Category",
        "ContactKindEnum": "apps.people.models.PersonContact.Kind",
        "AddressKindEnum": "apps.people.models.Address.Kind",
        "StudentStatusEnum": "apps.people.models.Student.Status",
        "TeacherDegreeEnum": "apps.people.models.Teacher.Degree",
        "PersonDocumentKindEnum": "apps.people.models.PersonDocument.Kind",
        "CurriculumStatusEnum": "apps.curriculum.models.Curriculum.Status",
        "ComponentKindEnum": "apps.curriculum.models.CurriculumComponent.Kind",
        "RequisiteKindEnum": "apps.curriculum.models.ComponentRequisite.Kind",
        "RoomKindEnum": "apps.curriculum.models.Room.Kind",
        "ProgramModalityEnum": "apps.curriculum.models.Program.Modality",
    },
}

# ------------------------------------------------------------------ criptografia (ADR-0013)
# Lista de chaves Fernet; a primeira cifra, todas decifram (rotação).
FIELD_ENCRYPTION_KEYS: list[str] = env.list("FIELD_ENCRYPTION_KEYS")
# Chave do HMAC para colunas de busca (ex.: cpf_hmac).
PII_HMAC_KEY: str = env("PII_HMAC_KEY")

# ------------------------------------------------------------------ autenticação (ADR-0023)
from datetime import timedelta  # noqa: E402

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_MINUTES", default=15)),  # RN-IAM-004
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_DAYS", default=7)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "ALGORITHM": "HS256",
    # Chave própria, separada da SECRET_KEY, para permitir rotação independente.
    "SIGNING_KEY": env("JWT_SIGNING_KEY"),
    "AUDIENCE": "alvorvia-api",
    "ISSUER": "alvorvia",
    "LEEWAY": 5,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "sub",
    "TOKEN_OBTAIN_SERIALIZER": None,
}

IAM_LOCKOUT_THRESHOLD = env.int("IAM_LOCKOUT_THRESHOLD", default=5)  # RN-IAM-002
IAM_LOCKOUT_WINDOW_SECONDS = env.int("IAM_LOCKOUT_WINDOW_SECONDS", default=15 * 60)
IAM_LOCKOUT_DURATION_SECONDS = env.int("IAM_LOCKOUT_DURATION_SECONDS", default=15 * 60)
IAM_PREAUTH_TTL_SECONDS = env.int("IAM_PREAUTH_TTL_SECONDS", default=5 * 60)
IAM_HANDOFF_TTL_SECONDS = env.int("IAM_HANDOFF_TTL_SECONDS", default=60)
IAM_INVITATION_TTL_SECONDS = env.int("IAM_INVITATION_TTL_SECONDS", default=7 * 24 * 60 * 60)  # A VALIDAR
IAM_MEMBERSHIP_CACHE_SECONDS = env.int("IAM_MEMBERSHIP_CACHE_SECONDS", default=60)
IAM_RECOVERY_CODES = 10
PASSWORD_RESET_TIMEOUT = env.int("PASSWORD_RESET_TIMEOUT", default=60 * 60)  # RF-IAM-003

# Hosts internos (chamadas do BFF) em que o cabeçalho X-Tenant é aceito (DT-09).
TENANT_HEADER_HOSTS: list[str] = env.list("TENANT_HEADER_HOSTS", default=["api"])
TENANT_RESOLUTION_CACHE_SECONDS = env.int("TENANT_RESOLUTION_CACHE_SECONDS", default=60)
# Duração máxima de uma autorização de acesso do suporte (RF-PLT-008) — A VALIDAR (AV-C1B-02).
SUPPORT_GRANT_MAX_HOURS = env.int("SUPPORT_GRANT_MAX_HOURS", default=72)

# URLs públicas usadas nos e-mails (convite, redefinição de senha).
ALVORVIA_BASE_DOMAIN = env("ALVORVIA_BASE_DOMAIN", default="alvorvia.com.br")
ALVORVIA_CONSOLE_HOST = env("ALVORVIA_CONSOLE_HOST", default=f"console.{ALVORVIA_BASE_DOMAIN}")
ALVORVIA_PUBLIC_SCHEME = env("ALVORVIA_PUBLIC_SCHEME", default="https")
#: Porta pública dos links (vazia em staging/produção; ``3010`` no desenvolvimento local).
ALVORVIA_PUBLIC_PORT = env("ALVORVIA_PUBLIC_PORT", default="")

#: MFA obrigatório para a equipe da plataforma, o suporte e os perfis marcados (RN-IAM-003).
#: ``false`` somente para testes manuais locais; ``production.py`` força ``True``.
MFA_ENFORCED = env.bool("ALVORVIA_MFA_ENFORCED", default=True)

# ------------------------------------------------------------------ e-mail
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=25)
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
# Só com EMAIL_BACKEND=apps.communication.ses.SesEmailBackend (staging e produção).
SES_REGION = env("SES_REGION", default="sa-east-1")
SES_CONFIGURATION_SET = env("SES_CONFIGURATION_SET", default="")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="ALVORVIA <nao-responda@alvorvia.com.br>")

# Web Push (RF-COM-002, ADR-0019): chave privada VAPID P-256 em base64url; vazia = push desligado.
# Gerar com ``manage.py generate_vapid_keys``. Segredo: em produção, vem do Secrets Manager.
VAPID_PRIVATE_KEY = env.str("VAPID_PRIVATE_KEY", default="")
VAPID_SUBJECT = env.str("VAPID_SUBJECT", default="mailto:nao-responda@alvorvia.com.br")

# ------------------------------------------------------------------ auditoria
AUDIT_PARTITION_MONTHS_AHEAD = env.int("AUDIT_PARTITION_MONTHS_AHEAD", default=3)

# ------------------------------------------------------------------ segurança
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# ------------------------------------------------------------------ logs estruturados
LOG_LEVEL = env("LOG_LEVEL", default="INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "structlog.stdlib.ProcessorFormatter",
            "processors": "ext://apps.core.logging.FORMATTER_PROCESSORS",
            "foreign_pre_chain": "ext://apps.core.logging.FOREIGN_PRE_CHAIN",
        },
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.db.backends": {"level": "WARNING", "propagate": True},
    },
}
