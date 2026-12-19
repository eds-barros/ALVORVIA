"""Persistência do outbox/inbox de eventos de domínio (ADR-0005)."""

from __future__ import annotations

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
            models.Index(
                fields=["status", "occurred_at"],
                name="outbox_status_occurred_idx",
                condition=models.Q(status="pending"),
            ),
            models.Index(fields=["aggregate_type", "aggregate_id"], name="outbox_aggregate_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "dispatched", "failed"]),
                name="outbox_status_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.event_type}({self.aggregate_id})"


class InboxRecord(models.Model):
    """Registro de processamento de um evento por um handler (idempotência)."""

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False)
    event_id = models.UUIDField()
    handler = models.CharField(
        max_length=200, db_comment="Caminho do handler, ex.: finance.events.handlers.generate_installments"
    )
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "core_inbox_record"
        db_table_comment = "Eventos já processados por handler (idempotência)"
        constraints = [models.UniqueConstraint(fields=["event_id", "handler"], name="inbox_event_handler_uniq")]

    def __str__(self) -> str:
        return f"{self.handler}:{self.event_id}"
