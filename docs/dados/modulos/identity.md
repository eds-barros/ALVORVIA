# Módulo `identity` — Identidade global

Schema: **public**. Requisitos: RF-IAM-001 a 004, RF-IAM-008 a 010, RN-IAM-001 a 007. Decisão: [ADR-0004](../../adr/0004-identidade-global-schema-publico.md).

## ER

```mermaid
erDiagram
    USER ||--o{ TENANT_MEMBERSHIP : "vincula-se a"
    TENANT ||--o{ TENANT_MEMBERSHIP : ""
    USER ||--o| TOTP_DEVICE : possui
    USER ||--o{ RECOVERY_CODE : possui
    USER {
        uuid id PK
        string email UK
        string cpf_hmac UK
        string display_name
        string password
        bool is_active
        bool is_platform_staff
        timestamptz password_changed_at
    }
    TENANT_MEMBERSHIP {
        uuid id PK
        uuid user_id FK
        uuid tenant_id FK
        string status
        timestamptz last_access_at
    }
    TOTP_DEVICE {
        uuid id PK
        uuid user_id FK
        text encrypted_secret
        timestamptz confirmed_at
        bigint last_used_step
    }
    RECOVERY_CODE {
        uuid id PK
        uuid user_id FK
        string code_hash
        timestamptz used_at
    }
```

Tokens de refresh: app `rest_framework_simplejwt.token_blacklist` (tabelas `OutstandingToken`/`BlacklistedToken`) no `public`.

## Justificativas

- **Dados mínimos no `public`**: apenas o necessário para autenticar (ADR-0004). Nome civil, CPF e demais dados ficam em `people.Person` no tenant.
- `cpf_hmac` permite login por CPF sem armazenar o CPF em claro; único globalmente (o mesmo CPF corresponde a uma única identidade).
- E-mail único com `Lower("email")`; normalizado em minúsculas no service.
- **TOTP próprio** em vez de `django_otp.plugins.otp_totp.TOTPDevice`, porque este armazena a chave em hexadecimal sem criptografia, contrariando o [ADR-0013](../../adr/0013-criptografia-campos-sensiveis.md). A verificação usa `pyotp.TOTP` com janela de ±1 passo (decisão do C1B.1, [ADR-0023](../../adr/0023-fluxo-de-autenticacao-e-tokens.md)); `last_used_step` impede reutilização do mesmo código.
- MFA obrigatório depende dos perfis no tenant (RN-IAM-003); por isso o `public` guarda apenas se o usuário tem MFA configurado, e a exigência é avaliada no `select-tenant`.
- Contadores de bloqueio (RN-IAM-002) ficam no Redis, não no banco.

## Código

```python
# apps/identity/models.py
"""Identidade global de usuários (schema public)."""
from __future__ import annotations

from typing import Any, ClassVar

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower

from apps.core.data_classification import DataClass
from apps.core.fields import EncryptedTextField
from apps.core.models.base import BaseModel


class UserManager(BaseUserManager["User"]):
    """Manager de usuários com e-mail como identificador."""

    use_in_migrations = True

    def create_user(self, email: str, password: str | None = None, **extra: Any) -> User:
        """Cria usuário com e-mail normalizado. Uso restrito aos services de identity."""
        if not email:
            raise ValueError("E-mail é obrigatório.")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)  # None gera senha inutilizável (fluxo de convite)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str, **extra: Any) -> User:
        """Cria superusuário da plataforma (Django admin do public)."""
        extra.update(is_staff=True, is_superuser=True, is_platform_staff=True)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin, BaseModel):
    """Identidade global: credenciais e MFA. Sem dados pessoais do domínio educacional."""

    email = models.CharField(max_length=254, unique=True, db_comment="E-mail de login, sempre minúsculo")
    cpf_hmac = models.CharField(max_length=64, null=True, blank=True, unique=True,
                                db_comment="HMAC-SHA256 do CPF para login por CPF")
    display_name = models.CharField(max_length=120)
    locale = models.CharField(max_length=10, default="pt-BR")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False, db_comment="Acesso ao Django admin do public")
    is_platform_staff = models.BooleanField(default=False, db_comment="Equipe ALVORVIA")
    email_verified_at = models.DateTimeField(null=True, blank=True)
    password_changed_at = models.DateTimeField(null=True, blank=True)
    tokens_valid_after = models.DateTimeField(null=True, blank=True,
                                              db_comment="Tokens emitidos antes deste instante são rejeitados (logout global)")

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["display_name"]

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "email": DataClass.PERSONAL, "cpf_hmac": DataClass.RESTRICTED, "display_name": DataClass.PERSONAL,
        "password": DataClass.RESTRICTED, "last_login": DataClass.PERSONAL, "locale": DataClass.NON_PERSONAL,
        "is_active": DataClass.NON_PERSONAL, "is_staff": DataClass.NON_PERSONAL, "is_superuser": DataClass.NON_PERSONAL,
        "is_platform_staff": DataClass.NON_PERSONAL, "email_verified_at": DataClass.PERSONAL,
        "password_changed_at": DataClass.PERSONAL, "tokens_valid_after": DataClass.NON_PERSONAL,
        "groups": DataClass.NON_PERSONAL, "user_permissions": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "identity_user"
        verbose_name = "usuário"
        constraints = [models.UniqueConstraint(Lower("email"), name="user_email_ci_uniq")]

    @property
    def has_mfa(self) -> bool:
        """Indica se o usuário possui TOTP confirmado."""
        device = getattr(self, "totp_device", None)
        return bool(device and device.confirmed_at)


class TenantMembership(BaseModel):
    """Vínculo de um usuário com um tenant; base da seleção de instituição (RF-IAM-004)."""

    class Status(models.TextChoices):
        INVITED = "invited", "Convidado"
        ACTIVE = "active", "Ativo"
        SUSPENDED = "suspended", "Suspenso"
        REVOKED = "revoked", "Revogado"

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="memberships")
    tenant = models.ForeignKey(settings.TENANT_MODEL, on_delete=models.PROTECT, related_name="memberships")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.INVITED)
    invited_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    last_access_at = models.DateTimeField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user": DataClass.PERSONAL, "tenant": DataClass.PERSONAL, "status": DataClass.PERSONAL,
        "invited_at": DataClass.PERSONAL, "activated_at": DataClass.PERSONAL, "last_access_at": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "identity_tenant_membership"
        constraints = [models.UniqueConstraint(fields=["user", "tenant"], name="membership_user_tenant_uniq")]
        indexes = [models.Index(fields=["user", "status"], name="membership_user_status_idx")]


class TotpDevice(BaseModel):
    """Segundo fator TOTP (RFC 6238) com segredo criptografado."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="totp_device")
    encrypted_secret = EncryptedTextField(db_comment="Segredo TOTP criptografado (ADR-0013)")
    confirmed_at = models.DateTimeField(null=True, blank=True, db_comment="Nulo enquanto a ativação não for confirmada")
    last_used_step = models.BigIntegerField(null=True, blank=True, db_comment="Último passo TOTP aceito (antirreplay)")

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user": DataClass.PERSONAL, "encrypted_secret": DataClass.RESTRICTED,
        "confirmed_at": DataClass.PERSONAL, "last_used_step": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "identity_totp_device"


class RecoveryCode(BaseModel):
    """Código de recuperação de MFA, de uso único, armazenado como hash."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recovery_codes")
    code_hash = models.CharField(max_length=128)
    used_at = models.DateTimeField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user": DataClass.PERSONAL, "code_hash": DataClass.RESTRICTED, "used_at": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "identity_recovery_code"
        indexes = [models.Index(fields=["user"], condition=models.Q(used_at__isnull=True), name="recovery_unused_idx")]
```

`PermissionsMixin` é mantido apenas para o Django admin da plataforma (superusuários); a autorização dos tenants é feita pelo app `access` ([ADR-0007](../../adr/0007-autorizacao-rbac-abac.md)).
