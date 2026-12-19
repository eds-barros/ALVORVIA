"""Envio assíncrono de e-mails transacionais de identidade."""

from __future__ import annotations

from typing import Any

import structlog
from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

logger = structlog.get_logger(__name__)

TEMPLATES = frozenset({"invitation", "password_reset", "password_changed", "lockout", "mfa_enabled"})

#: O que o Celery registra no lugar dos argumentos (logs "received"/"succeeded" e eventos).
_HIDDEN_ARGS = "[<oculto>]"
_HIDDEN_KWARGS = "{}"


def enqueue_identity_email(template: str, to: str, context: dict[str, Any]) -> None:
    """Enfileira o e-mail sem expor os argumentos nos logs do Celery.

    O contexto pode conter links com token (convite, redefinição de senha) e o destinatário é
    dado pessoal: o Celery registra ``argsrepr``/``kwargsrepr`` em vez dos valores reais.
    """
    # Em modo eager (local), o Celery ignora argsrepr; o mascaramento dos logs cobre esse caso.
    # Os stubs do Celery não declaram argsrepr/kwargsrepr, aceitos pelo apply_async desde a 4.x.
    apply_async: Any = send_identity_email.apply_async
    apply_async(
        args=(template, to, context),
        argsrepr=_HIDDEN_ARGS,
        kwargsrepr=_HIDDEN_KWARGS,
    )


@shared_task(
    name="apps.identity.tasks.send_identity_email",
    autoretry_for=(OSError,),
    retry_backoff=True,
    max_retries=5,
)
def send_identity_email(template: str, to: str, context: dict[str, Any]) -> None:
    """Renderiza ``identity/email/<template>.{subject,body}.txt`` e envia.

    Use sempre ``enqueue_identity_email``: o contexto e o destinatário não podem ir para logs.
    """
    if template not in TEMPLATES:
        raise ValueError(f"Template de e-mail desconhecido: {template}")
    subject = render_to_string(f"identity/email/{template}.subject.txt", context).strip()
    body = render_to_string(f"identity/email/{template}.body.txt", context)
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [to])
    logger.info("identity.email_sent", template=template)
