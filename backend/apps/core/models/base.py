"""Base abstrata de models do ALVORVIA (docs/dados/modulos/core.md)."""

from __future__ import annotations

import uuid
from typing import Any, ClassVar

from django.db import models
from django.utils import timezone
from uuid6 import uuid7

from apps.core.data_classification import DataClass


def new_uuid() -> uuid.UUID:
    """Gera um UUIDv7 (ordenável no tempo) para chaves primárias (ADR-0015)."""
    return uuid.UUID(int=uuid7().int)


class BaseModel(models.Model):
    """Base de todas as entidades de negócio.

    Fornece identificador UUIDv7 e campos de rastreabilidade. Os campos
    ``created_by``/``updated_by`` são preenchidos pelos services a partir do
    contexto do ator corrente (``apps.core.context.current_actor_id``).
    """

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False, db_comment="Identificador (UUIDv7)")
    created_at = models.DateTimeField(auto_now_add=True, db_comment="Data/hora de criação (UTC)")
    updated_at = models.DateTimeField(auto_now=True, db_comment="Data/hora da última alteração (UTC)")
    created_by = models.UUIDField(null=True, blank=True, editable=False, db_comment="identity.User que criou")
    updated_by = models.UUIDField(
        null=True, blank=True, editable=False, db_comment="identity.User que alterou por último"
    )

    #: Classificação LGPD de todos os campos não técnicos; vazio = model sem dados pessoais (core.E001).
    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {}

    class Meta:
        abstract = True


class ActiveManager(models.Manager[Any]):
    """Manager que exclui registros logicamente removidos."""

    def get_queryset(self) -> models.QuerySet[Any]:
        return super().get_queryset().filter(deleted_at__isnull=True)


class SoftDeleteModel(BaseModel):
    """Entidade com exclusão lógica, para dados com obrigação de histórico."""

    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True, db_comment="Data/hora da exclusão lógica")
    deleted_by = models.UUIDField(null=True, blank=True, db_comment="identity.User que excluiu")

    objects = ActiveManager()
    all_objects = models.Manager()  # noqa: DJ012 (ordem define o manager padrão: objects)

    class Meta:
        abstract = True

    def soft_delete(self, actor_id: uuid.UUID | None) -> None:
        """Marca o registro como excluído. Deve ser chamado apenas por services."""
        self.deleted_at = timezone.now()
        self.deleted_by = actor_id
        self.save(update_fields=["deleted_at", "deleted_by", "updated_at"])
