"""Envio assíncrono dos e-mails de notificação (RF-COM-002)."""

from __future__ import annotations

import structlog
from celery import shared_task
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.communication.email import email_provider
from apps.communication.models import EmailDelivery
from apps.communication.services import current_tenant_id
from apps.core.tasks import TenantAtomicTask
from apps.identity.interfaces import active_member_contacts

logger = structlog.get_logger(__name__)

BATCH_SIZE = 200
MAX_ATTEMPTS = 5


def send_batch(limit: int = BATCH_SIZE) -> int:
    """Envia um lote de e-mails pendentes do tenant corrente. Retorna quantos foram enviados.

    O endereço é lido no envio: quem deixou de ser membro ativo é descartado.
    """
    rows = list(
        EmailDelivery.objects.select_for_update(skip_locked=True)
        .filter(status=EmailDelivery.Status.PENDING)
        .order_by("created_at")[:limit]
    )
    if not rows:
        return 0
    contacts = active_member_contacts(current_tenant_id(), [r.user_id for r in rows])
    provider = email_provider()
    sent = 0
    for row in rows:
        contact = contacts.get(row.user_id)
        if contact is None:
            row.status = EmailDelivery.Status.SKIPPED
            row.last_error = "Destinatário não é mais membro ativo."
        else:
            try:
                row.provider_message_id = provider.send(contact.email, row.subject, row.body)[:200]
                row.status = EmailDelivery.Status.SENT
                row.sent_at = timezone.now()
                row.last_error = ""
                sent += 1
            except Exception as exc:  # falha de um envio não pode travar o lote
                row.attempts += 1
                row.last_error = type(exc).__name__
                if row.attempts >= MAX_ATTEMPTS:
                    row.status = EmailDelivery.Status.FAILED
        row.save(update_fields=["status", "attempts", "sent_at", "provider_message_id", "last_error", "updated_at"])
    logger.info("communication.emails_sent", sent=sent, batch=len(rows))
    return sent


@shared_task(base=TenantAtomicTask, name="apps.communication.tasks.send_pending_emails")
def send_pending_emails() -> int:
    """Envia um lote de e-mails pendentes do tenant corrente."""
    return send_batch()


@shared_task(name="apps.communication.tasks.send_pending_emails_all_tenants")
def send_pending_emails_all_tenants() -> int:
    """Varredura periódica: reenvia pendentes (falhas transitórias e lotes acima do limite)."""
    schemas = (
        get_tenant_model().objects.exclude(schema_name=get_public_schema_name()).values_list("schema_name", flat=True)
    )
    count = 0
    for schema in schemas:
        with schema_context(schema):
            send_pending_emails.delay()
        count += 1
    return count
