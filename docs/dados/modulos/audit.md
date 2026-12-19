# Módulo `audit` — Trilhas de auditoria

Schema: **public** (ações de plataforma) e **tenant**. Requisitos: RF-AUD-001 a 005, RN-AUD-001 a 004. Decisão: [ADR-0010](../../adr/0010-auditoria-append-only.md).

## ER

```mermaid
erDiagram
    AUDIT_ENTRY {
        uuid id PK
        timestamptz occurred_at PK "chave de partição"
        uuid actor_id
        string actor_type
        string active_role
        string action
        string entity_type
        uuid entity_id
        uuid unit_id
        jsonb changes
        text_array fields_viewed
        text reason
        inet ip_address
        string user_agent
        string request_id
        string outcome
    }
```

## Justificativas

- **Uma tabela genérica** (e não histórico por model) cobre escrita, leitura sensível, autenticação e negações com um só formato de consulta (RF-AUD-004).
- **Particionamento mensal** por `occurred_at` (`PARTITION BY RANGE`) com PK composta `(id, occurred_at)` ([ADR-0015](../../adr/0015-django-52-uuidv7.md)); partições criadas com 3 meses de antecedência por tarefa periódica; expurgo por `DETACH`/`DROP` de partições após a retenção (RN-AUD-002).
- **Imutabilidade**: gatilho `BEFORE UPDATE OR DELETE` que lança exceção, criado em SQL na migração 0001 (função `audit_entry_block_mutation`). A primeira versão deste documento previa `django-pgtrigger`; na implementação (ciclo C1A.1) o gatilho foi escrito em SQL porque a tabela particionada já é criada por SQL. O expurgo de partições é feito por comando operacional com papel de banco distinto.
- `changes` guarda `{campo: {"from": antes, "to": depois}}`; campos `RESTRICTED` e `SENSITIVE` do model de origem aparecem como `"***"` (registra-se apenas que mudaram).
- Sem FKs: a trilha deve sobreviver à anonimização/exclusão das entidades e ser consultável mesmo após mudanças de modelo.

## Código

```python
# apps/audit/models.py
"""Trilha de auditoria append-only e particionada."""
from __future__ import annotations

from typing import ClassVar

from django.contrib.postgres.fields import ArrayField
from django.db import models

from apps.core.data_classification import DataClass
from apps.core.models.base import new_uuid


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
        ANONYMOUS = "anonymous", "Anônimo"  # falhas de login e acessos negados antes da autenticação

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
        "id": DataClass.NON_PERSONAL, "occurred_at": DataClass.NON_PERSONAL, "actor_id": DataClass.PERSONAL,
        "actor_type": DataClass.NON_PERSONAL, "active_role": DataClass.PERSONAL, "action": DataClass.NON_PERSONAL,
        "outcome": DataClass.NON_PERSONAL, "entity_type": DataClass.NON_PERSONAL, "entity_id": DataClass.PERSONAL,
        "unit_id": DataClass.NON_PERSONAL, "changes": DataClass.PERSONAL, "fields_viewed": DataClass.NON_PERSONAL,
        "reason": DataClass.PERSONAL, "ip_address": DataClass.PERSONAL, "user_agent": DataClass.PERSONAL,
        "request_id": DataClass.NON_PERSONAL, "correlation_id": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "audit_entry"
        # Tabela criada por RunSQL com PARTITION BY RANGE (occurred_at); ver migração 0001.
        indexes = [
            models.Index(fields=["entity_type", "entity_id", "occurred_at"], name="audit_entity_idx"),
            models.Index(fields=["actor_id", "occurred_at"], name="audit_actor_idx"),
            models.Index(fields=["action", "occurred_at"], name="audit_action_idx"),
        ]
```

Migração inicial (resumo): `SeparateDatabaseAndState` com `state_operations=[CreateModel(...)]` e `database_operations=[RunSQL("CREATE TABLE audit_entry (...) PARTITION BY RANGE (occurred_at)", reverse_sql="DROP TABLE audit_entry")]`, seguida da criação da partição padrão, dos índices na tabela-mãe (propagados às partições), do gatilho append-only e das partições do mês corrente e dos 3 seguintes. Código: `backend/apps/audit/migrations/0001_initial.py`.
