"""Trilha de auditoria append-only e particionada (docs/dados/modulos/audit.md).

A tabela é criada por SQL na migração 0001 (``PARTITION BY RANGE (occurred_at)``), com partição
padrão e gatilho que bloqueia UPDATE e DELETE. O estado do model é mantido em sincronia com
``SeparateDatabaseAndState``.
"""

from __future__ import annotations

from typing import ClassVar

from django.contrib.postgres.fields import ArrayField
from django.db import models

from apps.core.data_classification import DataClass
from apps.core.models import new_uuid


class AuditEntry(models.Model):
    """Registro imutável de uma ação relevante (RN-AUD-001, RN-AUD-003)."""

    class Action(models.TextChoices):
        CREATE = "create", "Criação"
        UPDATE = "update", "Alteração"
        DELETE = "delete", "Exclusão"
        VIEW_SENSITIVE = "view_sensitive", "Consulta a dado sensível"
        EXPORT = "export", "Exportação"
        LOGIN = "login", "Login"
        LOGIN_FAILED = "login_failed", "Falha de login"
        LOGOUT = "logout", "Logout"
        MFA = "mfa", "Evento de MFA"
        PASSWORD_CHANGE = "password_change", "Troca de senha"
        PERMISSION_DENIED = "permission_denied", "Acesso negado"
        PERMISSION_CHANGE = "permission_change", "Alteração de permissões"

    class ActorType(models.TextChoices):
        USER = "user", "Usuário"
        SYSTEM = "system", "Sistema"
        SUPPORT = "support", "Suporte da plataforma"
        ANONYMOUS = "anonymous", "Anônimo"

    class Outcome(models.TextChoices):
        SUCCESS = "success", "Sucesso"
        DENIED = "denied", "Negado"
        FAILURE = "failure", "Falha"

    pk = models.CompositePrimaryKey("id", "occurred_at")
    id = models.UUIDField(default=new_uuid, editable=False)
    occurred_at = models.DateTimeField(db_comment="Instante do evento (UTC); chave de partição")
    actor_id = models.UUIDField(null=True, blank=True, db_comment="identity.User; nulo para sistema")
    actor_type = models.CharField(max_length=10, choices=ActorType.choices)
    active_role = models.CharField(max_length=60, blank=True)
    action = models.CharField(max_length=30, choices=Action.choices)
    outcome = models.CharField(max_length=10, choices=Outcome.choices, default=Outcome.SUCCESS)
    entity_type = models.CharField(max_length=120, blank=True, db_comment="app_label.Model")
    entity_id = models.UUIDField(null=True, blank=True)
    unit_id = models.UUIDField(null=True, blank=True, db_comment="Unidade relacionada, para escopo de consulta")
    changes = models.JSONField(null=True, blank=True, db_comment="Diferença de campos, mascarada por classe de dado")
    fields_viewed = ArrayField(models.CharField(max_length=80), null=True, blank=True)
    reason = models.TextField(blank=True, db_comment="Justificativa informada pelo usuário")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    request_id = models.CharField(max_length=64, blank=True)
    correlation_id = models.CharField(max_length=64, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "occurred_at": DataClass.NON_PERSONAL,
        "actor_id": DataClass.PERSONAL,
        "actor_type": DataClass.NON_PERSONAL,
        "active_role": DataClass.PERSONAL,
        "action": DataClass.NON_PERSONAL,
        "outcome": DataClass.NON_PERSONAL,
        "entity_type": DataClass.NON_PERSONAL,
        "entity_id": DataClass.PERSONAL,
        "unit_id": DataClass.NON_PERSONAL,
        "changes": DataClass.PERSONAL,
        "fields_viewed": DataClass.NON_PERSONAL,
        "reason": DataClass.PERSONAL,
        "ip_address": DataClass.PERSONAL,
        "user_agent": DataClass.PERSONAL,
        "request_id": DataClass.NON_PERSONAL,
        "correlation_id": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "audit_entry"
        db_table_comment = "Trilha de auditoria append-only, particionada por mês (ADR-0010)"
        indexes = [
            models.Index(fields=["entity_type", "entity_id", "occurred_at"], name="audit_entity_idx"),
            models.Index(fields=["actor_id", "occurred_at"], name="audit_actor_idx"),
            models.Index(fields=["action", "occurred_at"], name="audit_action_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.action} {self.entity_type}:{self.entity_id}"
