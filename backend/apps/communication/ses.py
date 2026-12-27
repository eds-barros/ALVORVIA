"""Envio de e-mail pela API do Amazon SES (RF-COM-002, DT-18).

``EMAIL_BACKEND`` de staging e produção. Usa a função da tarefa ECS: não há senha SMTP para guardar.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.mail import EmailMessage
from django.core.mail.backends.base import BaseEmailBackend

#: Recusas que passam sozinhas: limite por segundo e cota do dia.
SERVER_ERROR = 500
TRANSIENT = frozenset({"TooManyRequestsException", "LimitExceededException", "ThrottlingException", "Throttling"})


class SesUnavailableError(OSError):
    """Falha passageira. É ``OSError`` para as tarefas que repetem em erro de rede a repetirem também."""


class SesRejectedError(Exception):
    """O SES recusou a mensagem (remetente não verificado, conta suspensa, sandbox): repetir não resolve."""


class SesEmailBackend(BaseEmailBackend):
    """Os erros levam só o código: o texto do SES cita o endereço do destinatário, que iria para os logs."""

    def __init__(self, fail_silently: bool = False, **kwargs: Any) -> None:
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.client: Any = boto3.client(
            "sesv2",
            region_name=settings.SES_REGION,
            config=Config(connect_timeout=5, read_timeout=15, retries={"mode": "standard", "max_attempts": 3}),
        )

    def send_messages(self, email_messages: Sequence[EmailMessage]) -> int:
        sent = 0
        for message in email_messages:
            try:
                self._send(message)
                sent += 1
            except (SesUnavailableError, SesRejectedError):
                if not self.fail_silently:
                    raise
        return sent

    def _send(self, message: EmailMessage) -> None:
        params: dict[str, Any] = {
            "FromEmailAddress": message.from_email,
            "Destination": {"ToAddresses": message.to, "CcAddresses": message.cc, "BccAddresses": message.bcc},
            "Content": {"Raw": {"Data": message.message().as_bytes(linesep="\r\n")}},
        }
        if settings.SES_CONFIGURATION_SET:
            params["ConfigurationSetName"] = settings.SES_CONFIGURATION_SET
        try:
            response = self.client.send_email(**params)
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", "Unknown"))
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0)
            if code in TRANSIENT or status >= SERVER_ERROR:
                raise SesUnavailableError(code) from None
            raise SesRejectedError(code) from None
        except BotoCoreError as exc:
            raise SesUnavailableError(type(exc).__name__) from None
        message.extra_headers["Message-ID"] = response["MessageId"]
