"""Os logs não podem expor o link (com token) nem o destinatário dos e-mails de identidade."""

from __future__ import annotations

import logging
from typing import Any
from unittest import mock

import pytest
from django.core import mail
from structlog.stdlib import ProcessorFormatter

from apps.core.logging import FOREIGN_PRE_CHAIN, FORMATTER_PROCESSORS
from apps.identity.tasks import enqueue_identity_email, send_identity_email

SECRET_LINK = "http://alfa.alvorvia.localhost/convite?token=segredo-do-convite"
CONTEXT: dict[str, Any] = {"name": "Pessoa", "institution": "Escola", "link": SECRET_LINK, "valid_days": 7}


def test_worker_receives_hidden_args_repr() -> None:
    """Com worker real, o Celery registra ``argsrepr``/``kwargsrepr`` no lugar dos valores."""
    with mock.patch.object(send_identity_email, "apply_async") as apply_async:
        enqueue_identity_email("invitation", "pessoa@example.com", CONTEXT)
    kwargs = apply_async.call_args.kwargs
    assert kwargs["args"] == ("invitation", "pessoa@example.com", CONTEXT)
    assert "segredo" not in kwargs["argsrepr"] and "pessoa" not in kwargs["argsrepr"]
    assert kwargs["kwargsrepr"] == "{}"


def test_formatted_logs_mask_token_and_recipient(caplog: pytest.LogCaptureFixture) -> None:
    """Em modo eager os argumentos aparecem no registro, mas a saída formatada os mascara."""
    with caplog.at_level(logging.INFO, logger="celery.app.trace"):
        enqueue_identity_email("invitation", "pessoa@example.com", CONTEXT)
    assert len(mail.outbox) == 1
    assert SECRET_LINK in mail.outbox[0].body

    formatter = ProcessorFormatter(processors=FORMATTER_PROCESSORS, foreign_pre_chain=FOREIGN_PRE_CHAIN)
    output = "\n".join(formatter.format(record) for record in caplog.records)
    assert output
    assert "segredo-do-convite" not in output
    assert "pessoa@example.com" not in output
