"""Tarefas Celery da fundação: despacho do outbox e execução idempotente de handlers.

Toda tarefa de tenant herda ``TenantAtomicTask``: o schema é definido por
``tenant-schemas-celery`` e o corpo roda em ``transaction.atomic`` para que ``SET search_path``
e as consultas usem a mesma conexão de servidor no PgBouncer (multi-tenancy §9.1, R-A03).
"""

from __future__ import annotations

import uuid
from functools import partial
from typing import Any

import structlog
from celery import shared_task
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context
from tenant_schemas_celery.task import TenantTask

from apps.core.events.registry import get_handler, handlers_for
from apps.core.models import InboxRecord, OutboxEvent

logger = structlog.get_logger(__name__)

OUTBOX_BATCH_SIZE = 200
MAX_DISPATCH_ATTEMPTS = 10


class TenantAtomicTask(TenantTask):  # type: ignore[misc]
    """Tarefa executada no schema do tenant de origem e dentro de uma transação."""

    abstract = True

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        with transaction.atomic():
            return super().__call__(*args, **kwargs)


@shared_task(base=TenantAtomicTask, name="apps.core.tasks.dispatch_outbox")
def dispatch_outbox() -> int:
    """Despacha eventos pendentes do schema corrente para seus handlers. Retorna a quantidade."""
    events = list(
        OutboxEvent.objects.select_for_update(skip_locked=True)
        .filter(status=OutboxEvent.Status.PENDING)
        .order_by("occurred_at")[:OUTBOX_BATCH_SIZE]
    )
    now = timezone.now()
    for event in events:
        try:
            names = list(handlers_for(event.event_type))
            for name in names:
                transaction.on_commit(partial(_enqueue_handler, str(event.id), name))
            event.status = OutboxEvent.Status.DISPATCHED
            event.dispatched_at = now
        except Exception as exc:  # falha ao enfileirar não pode travar o lote
            event.attempts += 1
            event.last_error = repr(exc)[:2000]
            if event.attempts >= MAX_DISPATCH_ATTEMPTS:
                event.status = OutboxEvent.Status.FAILED
            logger.exception("outbox.dispatch_failed", event_id=str(event.id), event_type=event.event_type)
        event.save(update_fields=["status", "dispatched_at", "attempts", "last_error"])
    return len(events)


def _enqueue_handler(event_id: str, handler: str) -> None:
    run_event_handler.delay(event_id, handler)


class EventHandlerTask(TenantAtomicTask):
    """Base do executor de handlers: registra a falha definitiva no outbox."""

    abstract = True

    def on_failure(self, exc: BaseException, task_id: str, args: Any, kwargs: Any, einfo: Any) -> None:
        event_id, handler = args[0], args[1]
        logger.error("outbox.handler_failed", event_id=event_id, handler=handler, error=repr(exc)[:500])
        # Fora do atomic do corpo (já desfeito): nova transação curta, mesma regra do PgBouncer.
        with transaction.atomic():
            OutboxEvent.objects.filter(id=event_id).update(
                status=OutboxEvent.Status.FAILED, last_error=f"{handler}: {exc!r}"[:2000]
            )


@shared_task(
    base=EventHandlerTask,
    name="apps.core.tasks.run_event_handler",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    max_retries=8,
)
def run_event_handler(event_id: str, handler: str) -> bool:
    """Executa um handler para um evento no máximo uma vez com sucesso (inbox).

    O registro no inbox é gravado antes do handler, na mesma transação: se o handler falhar,
    ambos são desfeitos e a tarefa é reexecutada; se outra execução concorrente já gravou o
    registro, a restrição única faz esta execução terminar sem efeito.
    Retorna ``False`` quando o evento já havia sido processado por esse handler.
    """
    func = get_handler(handler)
    if func is None:
        logger.error("outbox.handler_not_found", handler=handler, event_id=event_id)
        return False
    event = OutboxEvent.objects.get(id=uuid.UUID(event_id))
    try:
        with transaction.atomic():
            InboxRecord.objects.create(event_id=event.id, handler=handler)
    except IntegrityError:
        return False
    func(event)
    return True


@shared_task(name="apps.core.tasks.dispatch_outbox_all_tenants")
def dispatch_outbox_all_tenants() -> int:
    """Varredura periódica (beat): enfileira o despacho do outbox em cada schema."""
    schemas = [get_public_schema_name()]
    schemas += list(
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )
    for schema in schemas:
        with schema_context(schema):
            dispatch_outbox.delay()
    return len(schemas)


@shared_task(name="apps.core.tasks.report_health", ignore_result=True)
def report_health() -> None:
    """Relatório de saúde (beat). Os alarmes leem a linha de log e também a falta dela."""
    from apps.core.health_report import report

    report()


def current_schema() -> str:
    """Schema corrente da conexão (diagnóstico e testes)."""
    return str(getattr(connection, "schema_name", ""))
