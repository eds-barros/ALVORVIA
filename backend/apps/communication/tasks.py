"""Envio assíncrono dos e-mails de notificação (RF-COM-002)."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

import structlog
from celery import shared_task
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.communication.email import email_provider
from apps.communication.models import EmailDelivery, PushDelivery, PushSubscription
from apps.communication.webpush import PushGoneError, push_provider
from apps.core.tasks import TenantAtomicTask
from apps.core.tenancy import current_tenant_id
from apps.identity.interfaces import active_member_contacts

logger = structlog.get_logger(__name__)

BATCH_SIZE = 200
MAX_ATTEMPTS = 5
STUCK_AFTER = timedelta(minutes=30)


def stuck_emails() -> int:
    """E-mails à espera há mais tempo do que as tentativas normais levam (relatório de saúde)."""
    limit = timezone.now() - STUCK_AFTER
    return EmailDelivery.objects.filter(status=EmailDelivery.Status.PENDING, created_at__lt=limit).count()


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


def send_push_batch(limit: int = BATCH_SIZE) -> int:
    """Envia um lote de notificações push pendentes a todos os navegadores de cada destinatário."""
    rows = list(
        PushDelivery.objects.select_for_update(skip_locked=True)
        .filter(status=PushDelivery.Status.PENDING)
        .order_by("created_at")[:limit]
    )
    if not rows:
        return 0
    provider = push_provider()
    subscriptions: dict[Any, list[PushSubscription]] = {}
    for sub in PushSubscription.objects.filter(user_id__in=[r.user_id for r in rows]):
        subscriptions.setdefault(sub.user_id, []).append(sub)
    sent = 0
    for row in rows:
        targets = subscriptions.get(row.user_id, [])
        if provider is None or not targets:
            row.status = PushDelivery.Status.SKIPPED
            row.last_error = "Push desligado." if provider is None else "Sem navegador inscrito."
            row.save(update_fields=["status", "last_error", "updated_at"])
            continue
        payload = json.dumps({"title": row.title, "body": row.body, "url": row.url}).encode()
        delivered, failed = 0, False
        for sub in targets:
            try:
                provider.send(sub.endpoint, sub.p256dh, sub.auth, payload)
                sub.last_success_at = timezone.now()
                sub.save(update_fields=["last_success_at", "updated_at"])
                delivered += 1
            except PushGoneError:
                sub.delete()
            except Exception as exc:  # falha de um navegador não pode travar o lote
                failed = True
                row.last_error = type(exc).__name__
        if delivered:
            row.status, row.sent_at = PushDelivery.Status.SENT, timezone.now()
            sent += 1
        elif failed:
            row.attempts += 1
            if row.attempts >= MAX_ATTEMPTS:
                row.status = PushDelivery.Status.FAILED
        else:
            row.status, row.last_error = PushDelivery.Status.SKIPPED, "Assinaturas expiradas."
        row.save(update_fields=["status", "attempts", "sent_at", "last_error", "updated_at"])
    logger.info("communication.push_sent", sent=sent, batch=len(rows))
    return sent


@shared_task(base=TenantAtomicTask, name="apps.communication.tasks.send_pending_emails")
def send_pending_emails() -> int:
    """Envia um lote de e-mails e de notificações push pendentes do tenant corrente."""
    return send_batch() + send_push_batch()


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
