"""Eventos de domínio: publicação transacional (outbox) e registro de handlers (ADR-0005).

Uso típico em um service::

    from apps.core.events import DomainEvent, publish

    @dataclass(frozen=True, kw_only=True)
    class EnrollmentConfirmed(DomainEvent):
        event_type: ClassVar[str] = "EnrollmentConfirmed"
        aggregate_type: ClassVar[str] = "enrollment.Enrollment"
        student_id: uuid.UUID

    with transaction.atomic():
        enrollment.save()
        publish(EnrollmentConfirmed(aggregate_id=enrollment.id, student_id=...))

E em outro módulo (``apps/finance/events/handlers.py``)::

    @on_event("EnrollmentConfirmed")
    def generate_installments(event: OutboxEvent) -> None: ...
"""

from apps.core.events.publisher import DomainEvent, publish
from apps.core.events.registry import EventHandler, handlers_for, on_event

__all__ = ["DomainEvent", "EventHandler", "handlers_for", "on_event", "publish"]
