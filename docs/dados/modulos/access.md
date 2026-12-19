# Módulo `access` — Perfis e permissões

Schema: **tenant**. Requisitos: RF-IAM-005 a 007, RN-IAM-005 a 007. Decisão: [ADR-0007](../../adr/0007-autorizacao-rbac-abac.md).

## ER

```mermaid
erDiagram
    PERMISSION ||--o{ ROLE_PERMISSION : ""
    ROLE ||--o{ ROLE_PERMISSION : concede
    ROLE ||--o{ ROLE_ASSIGNMENT : "atribuído em"
    USER ||--o{ ROLE_ASSIGNMENT : recebe
    UNIT ||--o{ ROLE_ASSIGNMENT : "escopo"
    USER ||--o| USER_ACCESS_STATE : ""
    PERMISSION { string code PK
        string module
        bool is_sensitive
        bool is_active }
    ROLE { uuid id PK
        string code UK
        string name
        bool is_system
        bool is_hidden
        bool requires_mfa }
    ROLE_ASSIGNMENT { uuid id PK
        uuid user_id FK
        uuid role_id FK
        uuid unit_id "sem FK física; nulo = todas"
        date valid_from
        date valid_until }
    USER_ACCESS_STATE { uuid user_id PK
        int roles_version }
```

## Justificativas

- `Permission.code` como PK (`people.health.view`): catálogo estável, sincronizado por `apps.access.catalog.sync_catalog` a partir de `permissions.py` dos apps. Permissões removidas do código ficam com `is_active=False`, preservando o histórico das atribuições.
- Perfis padrão (`is_system=True`) são criados no provisionamento e **não podem ser excluídos** (HU-IAM-006); suas permissões podem ser atualizadas pelo catálogo a cada release.
- `Role.is_hidden` oculta perfis técnicos (perfil `support`) das telas e da atribuição manual.
- `RoleAssignment.unit_id` nulo significa “todas as unidades” (ADR-0006). O escopo por turma (professor) e por vínculo (responsável) é **derivado** de outros módulos pelas políticas ABAC, e não armazenado aqui.
- `UserAccessState.roles_version` é incrementado a cada mudança de perfis do usuário, invalidando o cache de permissões e acompanhando a claim do JWT.

## Ajustes na implementação (C1B.1)

O código abaixo é o projeto da Etapa 4. A implementação em `backend/apps/access/models.py` difere nos pontos a seguir. O [dicionário gerado](../dicionario/access.md) reflete o estado atual.

| Ponto | Projeto | Implementado | Motivo |
|---|---|---|---|
| Escopo por unidade | `unit = ForeignKey("institution.Unit")` | `unit_id = UUIDField(null=True)` | O app `institution` ainda não existe (ciclo C2). A FK física será avaliada quando ele entrar, mantendo a exceção do ADR-0006. |
| Catálogo | sem `is_active` | `Permission.is_active` | Desativar permissões removidas sem apagar histórico. |
| Perfis ocultos | sem `is_hidden` | `Role.is_hidden` | Perfil `support`, atribuído somente pela autorização temporária (HU-IAM-005). |
| Sincronização | `sync_catalogs` | `sync_catalog` no provisionamento e em `post_migrate` | Perfis padrão definidos pelo código e não editáveis no tenant. |

## Código (projeto)

```python
# apps/access/models.py
"""Perfis, permissões e atribuições (RBAC) do tenant."""
from __future__ import annotations

from typing import ClassVar

from django.conf import settings
from django.db import models

from apps.core.data_classification import DataClass
from apps.core.models.base import BaseModel, new_uuid


class Permission(models.Model):
    """Permissão atômica no formato ``<modulo>.<recurso>.<acao>``."""

    code = models.CharField(primary_key=True, max_length=120)
    module = models.CharField(max_length=40, db_index=True)
    description = models.CharField(max_length=200)
    is_sensitive = models.BooleanField(default=False, db_comment="Concede acesso a dados SENSITIVE/RESTRICTED completos")

    class Meta:
        db_table = "access_permission"
        constraints = [
            models.CheckConstraint(condition=models.Q(code__regex=r"^[a-z_]+\.[a-z_]+\.[a-z_]+$"), name="permission_code_format"),
        ]


class Role(BaseModel):
    """Perfil: conjunto nomeado de permissões."""

    code = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    is_system = models.BooleanField(default=False, db_comment="Perfil padrão, não excluível")
    requires_mfa = models.BooleanField(default=False, db_comment="RN-IAM-003")
    permissions = models.ManyToManyField(Permission, through="RolePermission", related_name="roles")

    class Meta:
        db_table = "access_role"
        verbose_name = "perfil"


class RolePermission(models.Model):
    """Associação perfil ↔ permissão."""

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False)
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)

    class Meta:
        db_table = "access_role_permission"
        constraints = [models.UniqueConstraint(fields=["role", "permission"], name="role_permission_uniq")]


class RoleAssignment(BaseModel):
    """Atribuição de perfil a usuário, opcionalmente restrita a uma unidade."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="assignments")
    unit = models.ForeignKey("institution.Unit", on_delete=models.PROTECT, null=True, blank=True,
                             db_comment="Nulo = todas as unidades")
    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    granted_by = models.UUIDField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "user": DataClass.PERSONAL, "role": DataClass.PERSONAL, "unit": DataClass.PERSONAL,
        "valid_from": DataClass.PERSONAL, "valid_until": DataClass.PERSONAL, "granted_by": DataClass.PERSONAL,
    }

    class Meta:
        db_table = "access_role_assignment"
        constraints = [
            models.UniqueConstraint(fields=["user", "role", "unit"], nulls_distinct=False, name="role_assignment_uniq"),
            models.CheckConstraint(
                condition=models.Q(valid_until__isnull=True) | models.Q(valid_from__isnull=True)
                | models.Q(valid_until__gte=models.F("valid_from")),
                name="role_assignment_interval",
            ),
        ]
        indexes = [models.Index(fields=["user"], name="role_assignment_user_idx")]


class UserAccessState(models.Model):
    """Versão das permissões do usuário no tenant, usada para invalidar cache e tokens."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="+")
    roles_version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "access_user_access_state"
```

A dependência `access → institution.Unit` é a exceção aceita pelo [ADR-0006](../../adr/0006-tenant-mantenedora-unidades.md).
