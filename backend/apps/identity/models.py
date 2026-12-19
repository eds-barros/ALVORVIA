"""Identidade global de usuários (schema public).

``User`` entrou no ciclo C1A (o ``AUTH_USER_MODEL`` precisa existir na primeira migração);
TenantMembership, TotpDevice e RecoveryCode, no ciclo C1B (docs/dados/modulos/identity.md).
"""

from __future__ import annotations

from typing import Any, ClassVar

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower

from apps.core.data_classification import DataClass
from apps.core.fields import EncryptedTextField
from apps.core.models import BaseModel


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

    def create_superuser(self, email: str, password: str | None = None, **extra: Any) -> User:
        """Cria superusuário da plataforma (Django admin do public)."""
        extra.update(is_staff=True, is_superuser=True, is_platform_staff=True)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin, BaseModel):
    """Identidade global: credenciais e MFA. Sem dados pessoais do domínio educacional."""

    email = models.CharField(max_length=254, unique=True, db_comment="E-mail de login, sempre minúsculo")
    cpf_hmac = models.CharField(
        max_length=64, null=True, blank=True, unique=True, db_comment="HMAC-SHA256 do CPF para login por CPF"
    )
    display_name = models.CharField(max_length=120)
    locale = models.CharField(max_length=10, default="pt-BR")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False, db_comment="Acesso ao Django admin do public")
    is_platform_staff = models.BooleanField(default=False, db_comment="Equipe ALVORVIA")
    email_verified_at = models.DateTimeField(null=True, blank=True)
    password_changed_at = models.DateTimeField(null=True, blank=True)
    tokens_valid_after = models.DateTimeField(
        null=True, blank=True, db_comment="Tokens emitidos antes deste instante são rejeitados (logout global)"
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = ["display_name"]

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "email": DataClass.PERSONAL,
        "cpf_hmac": DataClass.RESTRICTED,
        "display_name": DataClass.PERSONAL,
        "password": DataClass.RESTRICTED,
        "last_login": DataClass.PERSONAL,
        "locale": DataClass.NON_PERSONAL,
        "is_active": DataClass.NON_PERSONAL,
        "is_staff": DataClass.NON_PERSONAL,
        "is_superuser": DataClass.NON_PERSONAL,
        "is_platform_staff": DataClass.NON_PERSONAL,
        "email_verified_at": DataClass.PERSONAL,
        "password_changed_at": DataClass.PERSONAL,
        "tokens_valid_after": DataClass.NON_PERSONAL,
        "groups": DataClass.NON_PERSONAL,
        "user_permissions": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "identity_user"
        db_table_comment = "Identidade global dos usuários (credenciais)"
        verbose_name = "usuário"
        constraints = [models.UniqueConstraint(Lower("email"), name="user_email_ci_uniq")]

    def __str__(self) -> str:
        return self.display_name

    @property
    def has_mfa(self) -> bool:
        """Indica se o usuário possui TOTP confirmado."""
        device = TotpDevice.objects.filter(user=self, confirmed_at__isnull=False).only("id").first()
        return device is not None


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
        "user": DataClass.PERSONAL,
        "tenant": DataClass.PERSONAL,
        "status": DataClass.PERSONAL,
        "invited_at": DataClass.PERSONAL,
        "activated_at": DataClass.PERSONAL,
        "last_access_at": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "identity_tenant_membership"
        db_table_comment = "Vínculos usuário ↔ tenant (seleção de instituição)"
        constraints = [
            models.UniqueConstraint(fields=["user", "tenant"], name="membership_user_tenant_uniq"),
            models.CheckConstraint(
                condition=models.Q(status__in=["invited", "active", "suspended", "revoked"]),
                name="membership_status_valid",
            ),
        ]
        indexes = [models.Index(fields=["user", "status"], name="membership_user_status_idx")]

    def __str__(self) -> str:
        return f"{self.user_id}@{self.tenant_id}"


class TotpDevice(BaseModel):
    """Segundo fator TOTP (RFC 6238) com segredo criptografado (ADR-0013)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="totp_device")
    encrypted_secret = EncryptedTextField(db_comment="Segredo TOTP (base32) criptografado (ADR-0013)")
    confirmed_at = models.DateTimeField(null=True, blank=True, db_comment="Nulo enquanto a ativação não for confirmada")
    last_used_step = models.BigIntegerField(null=True, blank=True, db_comment="Último passo TOTP aceito (antirreplay)")

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user": DataClass.PERSONAL,
        "encrypted_secret": DataClass.RESTRICTED,
        "confirmed_at": DataClass.PERSONAL,
        "last_used_step": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "identity_totp_device"
        db_table_comment = "Dispositivos TOTP (segundo fator)"

    def __str__(self) -> str:
        return f"totp:{self.user_id}"


class RecoveryCode(BaseModel):
    """Código de recuperação de MFA, de uso único, armazenado como HMAC."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recovery_codes")
    code_hash = models.CharField(max_length=128, db_comment="HMAC-SHA256 do código normalizado")
    used_at = models.DateTimeField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user": DataClass.PERSONAL,
        "code_hash": DataClass.RESTRICTED,
        "used_at": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "identity_recovery_code"
        db_table_comment = "Códigos de recuperação de MFA (uso único)"
        indexes = [models.Index(fields=["user"], condition=models.Q(used_at__isnull=True), name="recovery_unused_idx")]

    def __str__(self) -> str:
        return f"recovery:{self.user_id}"
