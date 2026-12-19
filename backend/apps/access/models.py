"""Perfis, permissões e atribuições (RBAC) do tenant (ADR-0007, docs/dados/modulos/access.md).

``RoleAssignment.unit_id`` é UUID sem FK física até o ciclo C1C, quando ``institution.Unit``
passa a existir; a FK será adicionada por migração (exceção prevista no ADR-0006).
"""

from __future__ import annotations

from typing import ClassVar

from django.conf import settings
from django.db import models

from apps.core.data_classification import DataClass
from apps.core.models import BaseModel, new_uuid


class Permission(models.Model):
    """Permissão atômica no formato ``<modulo>.<recurso>.<acao>`` (catálogo sincronizado)."""

    code = models.CharField(primary_key=True, max_length=120)
    module = models.CharField(max_length=40, db_index=True)
    description = models.CharField(max_length=200)
    is_sensitive = models.BooleanField(
        default=False, db_comment="Concede acesso a dados SENSITIVE/RESTRICTED completos"
    )
    is_active = models.BooleanField(default=True, db_comment="Falso quando removida do catálogo do código")

    class Meta:
        db_table = "access_permission"
        db_table_comment = "Catálogo de permissões atômicas (sincronizado do código)"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(code__regex=r"^[a-z_]+\.[a-z_]+\.[a-z_]+$"), name="permission_code_format"
            ),
        ]

    def __str__(self) -> str:
        return self.code


class Role(BaseModel):
    """Perfil: conjunto nomeado de permissões."""

    code = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    is_system = models.BooleanField(default=False, db_comment="Perfil padrão, não excluível (HU-IAM-006)")
    is_hidden = models.BooleanField(default=False, db_comment="Não exibido nem atribuível (ex.: suporte)")
    requires_mfa = models.BooleanField(default=False, db_comment="RN-IAM-003")
    permissions: models.ManyToManyField[Permission, RolePermission] = models.ManyToManyField(
        Permission, through="RolePermission", related_name="roles"
    )

    class Meta:
        db_table = "access_role"
        db_table_comment = "Perfis (padrão e personalizados)"
        verbose_name = "perfil"

    def __str__(self) -> str:
        return self.name


class RolePermission(models.Model):
    """Associação perfil ↔ permissão."""

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False)
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)

    class Meta:
        db_table = "access_role_permission"
        db_table_comment = "Permissões de cada perfil"
        constraints = [models.UniqueConstraint(fields=["role", "permission"], name="role_permission_uniq")]

    def __str__(self) -> str:
        return f"{self.role_id}:{self.permission_id}"


class RoleAssignment(BaseModel):
    """Atribuição de perfil a usuário, opcionalmente restrita a uma unidade."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="assignments")
    unit_id = models.UUIDField(null=True, blank=True, db_comment="institution.Unit; nulo = todas as unidades")
    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    granted_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que atribuiu")

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user": DataClass.PERSONAL,
        "role": DataClass.PERSONAL,
        "unit_id": DataClass.PERSONAL,
        "valid_from": DataClass.PERSONAL,
        "valid_until": DataClass.PERSONAL,
        "granted_by": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "access_role_assignment"
        db_table_comment = "Perfis atribuídos aos usuários, com escopo de unidade"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "role", "unit_id"], nulls_distinct=False, name="role_assignment_uniq"
            ),
            models.CheckConstraint(
                condition=models.Q(valid_until__isnull=True)
                | models.Q(valid_from__isnull=True)
                | models.Q(valid_until__gte=models.F("valid_from")),
                name="role_assignment_interval",
            ),
        ]
        indexes = [models.Index(fields=["user"], name="role_assignment_user_idx")]

    def __str__(self) -> str:
        return f"{self.user_id}:{self.role_id}"


class UserAccessState(models.Model):
    """Versão das permissões do usuário no tenant, usada para invalidar o cache de permissões."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="+")
    roles_version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "access_user_access_state"
        db_table_comment = "Versão das permissões por usuário (invalidação de cache)"

    def __str__(self) -> str:
        return f"{self.user_id}:v{self.roles_version}"
