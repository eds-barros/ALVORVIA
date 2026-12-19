# Módulo `core` — Base de models, eventos e integrações

Schema: instalado em **SHARED_APPS e TENANT_APPS** (as tabelas de outbox/inbox existem no `public` e em cada tenant). `IntegrationConfig` é usada apenas nos tenants.

## ER

```mermaid
erDiagram
    OUTBOX_EVENT {
        uuid id PK
        string event_type
        int version
        uuid aggregate_id
        jsonb payload
        string status
        int attempts
        timestamptz occurred_at
        timestamptz dispatched_at
    }
    INBOX_RECORD {
        uuid id PK
        uuid event_id
        string handler
        timestamptz processed_at
    }
    INTEGRATION_CONFIG {
        uuid id PK
        string kind
        string provider
        text encrypted_credentials
        jsonb settings
        bool is_active
    }
```

## Justificativas

- `BaseModel`/`SoftDeleteModel` centralizam rastreabilidade (seção 9.2 do prompt) e UUIDv7 ([ADR-0015](../../adr/0015-django-52-uuidv7.md)).
- Outbox/inbox implementam o [ADR-0005](../../adr/0005-eventos-de-dominio-outbox.md); a constraint única `(event_id, handler)` garante processamento único por handler.
- `IntegrationConfig` fica no `core` por ser infraestrutura compartilhada por vários módulos (finance, enrollment, communication); credenciais criptografadas ([ADR-0013](../../adr/0013-criptografia-campos-sensiveis.md)). Uma configuração ativa por tipo de integração.

## Código

```python
# apps/core/models/base.py
"""Base abstrata de models do ALVORVIA."""
from __future__ import annotations

import uuid
from typing import Any, ClassVar

from django.db import models
from django.utils import timezone
from uuid6 import uuid7

from apps.core.data_classification import DataClass


def new_uuid() -> uuid.UUID:
    """Gera um UUIDv7 (ordenável no tempo) para chaves primárias."""
    return uuid7()


class BaseModel(models.Model):
    """Base de todas as entidades de negócio.

    Fornece identificador UUIDv7 e campos de rastreabilidade. Os campos
    ``created_by``/``updated_by`` são preenchidos pelos services a partir do
    contexto do ator corrente (``apps.core.context.current_actor``).
    """

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False, db_comment="Identificador (UUIDv7)")
    created_at = models.DateTimeField(auto_now_add=True, db_comment="Data/hora de criação (UTC)")
    updated_at = models.DateTimeField(auto_now=True, db_comment="Data/hora da última alteração (UTC)")
    created_by = models.UUIDField(null=True, blank=True, editable=False, db_comment="identity.User que criou")
    updated_by = models.UUIDField(null=True, blank=True, editable=False, db_comment="identity.User que alterou por último")

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {}

    class Meta:
        abstract = True


class ActiveManager(models.Manager["SoftDeleteModel"]):
    """Manager que exclui registros logicamente removidos."""

    def get_queryset(self) -> models.QuerySet[Any]:
        return super().get_queryset().filter(deleted_at__isnull=True)


class SoftDeleteModel(BaseModel):
    """Entidade com exclusão lógica, para dados com obrigação de histórico."""

    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True, db_comment="Data/hora da exclusão lógica")
    deleted_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que excluiu")

    objects = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def soft_delete(self, actor_id: uuid.UUID | None) -> None:
        """Marca o registro como excluído. Deve ser chamado apenas por services."""
        self.deleted_at = timezone.now()
        self.deleted_by = actor_id
        self.save(update_fields=["deleted_at", "deleted_by", "updated_at"])
```

```python
# apps/core/models/events.py
"""Persistência do outbox/inbox de eventos de domínio (ADR-0005)."""
from django.db import models

from apps.core.models.base import new_uuid


class OutboxEvent(models.Model):
    """Evento de domínio gravado na mesma transação da alteração que o originou."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        DISPATCHED = "dispatched", "Despachado"
        FAILED = "failed", "Falhou"

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False)
    event_type = models.CharField(max_length=120, db_comment="Nome do evento, ex.: EnrollmentConfirmed")
    version = models.PositiveSmallIntegerField(default=1)
    aggregate_type = models.CharField(max_length=120)
    aggregate_id = models.UUIDField()
    payload = models.JSONField(db_comment="Dados mínimos do evento, sem dados sensíveis")
    actor_id = models.UUIDField(null=True, blank=True)
    correlation_id = models.CharField(max_length=64, blank=True)
    occurred_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.TextField(blank=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "core_outbox_event"
        db_table_comment = "Outbox transacional de eventos de domínio"
        indexes = [
            models.Index(fields=["status", "occurred_at"], name="outbox_status_occurred_idx",
                         condition=models.Q(status="pending")),
            models.Index(fields=["aggregate_type", "aggregate_id"], name="outbox_aggregate_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(status__in=["pending", "dispatched", "failed"]),
                                   name="outbox_status_valid"),
        ]


class InboxRecord(models.Model):
    """Registro de processamento de um evento por um handler (idempotência)."""

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False)
    event_id = models.UUIDField()
    handler = models.CharField(max_length=200, db_comment="Caminho do handler, ex.: finance.events.handlers.generate_installments")
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "core_inbox_record"
        constraints = [models.UniqueConstraint(fields=["event_id", "handler"], name="inbox_event_handler_uniq")]
```

```python
# apps/core/models/integrations.py
"""Configuração de integrações externas por tenant (ADR-0009)."""
from django.db import models

from apps.core.fields import EncryptedTextField
from apps.core.models.base import BaseModel


class IntegrationConfig(BaseModel):
    """Provedor e credenciais de uma integração externa do tenant."""

    class Kind(models.TextChoices):
        PAYMENT_GATEWAY = "payment_gateway", "Gateway de pagamento"
        SIGNATURE = "signature", "Assinatura eletrônica"
        EMAIL = "email", "E-mail"
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        INVOICE = "invoice", "NFS-e"

    kind = models.CharField(max_length=30, choices=Kind.choices)
    provider = models.CharField(max_length=60, db_comment="Identificador do adaptador, ex.: fake, gateway_x")
    encrypted_credentials = EncryptedTextField(db_comment="Credenciais em JSON, criptografadas (ADR-0013)")
    settings = models.JSONField(default=dict, blank=True, db_comment="Configurações não secretas")
    webhook_token = models.CharField(max_length=64, unique=True, db_comment="Token opaco usado na URL de webhook")
    is_active = models.BooleanField(default=True)
    is_sandbox = models.BooleanField(default=False)

    class Meta:
        db_table = "core_integration_config"
        constraints = [
            models.UniqueConstraint(fields=["kind"], condition=models.Q(is_active=True),
                                    name="integration_one_active_per_kind"),
        ]
```

`EncryptedTextField` (em `apps/core/fields.py`) é um `TextField` cujo `get_prep_value` cifra com `MultiFernet` e `from_db_value` decifra; não suporta lookups além de `isnull`.
