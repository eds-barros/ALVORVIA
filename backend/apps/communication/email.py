"""Porta de envio de e-mail (RF-COM-002).

A implementação usa o backend de e-mail do Django: a API do Amazon SES em staging e produção
(``ses.py``), Mailpit ou console no ambiente local e ``locmem`` nos testes. Trocar de provedor é
configuração, não código.
"""

from __future__ import annotations

from typing import Protocol

from django.conf import settings
from django.core.mail import EmailMessage


class EmailProvider(Protocol):
    """Envia uma mensagem de texto e devolve o identificador do provedor (ou vazio)."""

    def send(self, to: str, subject: str, body: str) -> str: ...


class DjangoEmailProvider:
    """Envio pelo ``EMAIL_BACKEND`` configurado."""

    def send(self, to: str, subject: str, body: str) -> str:
        message = EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [to])
        message.send(fail_silently=False)
        return str(message.extra_headers.get("Message-ID", ""))


def email_provider() -> EmailProvider:
    """Provedor de e-mail em uso."""
    return DjangoEmailProvider()
