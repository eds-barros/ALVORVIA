"""Envio pelo SES (DT-18): conteúdo, repetição e o que não pode ir para os logs."""

from __future__ import annotations

from typing import Any

import pytest
from botocore.exceptions import EndpointConnectionError
from botocore.stub import ANY, Stubber
from django.core.mail import EmailMessage

from apps.communication.email import DjangoEmailProvider
from apps.communication.ses import SesEmailBackend, SesRejectedError, SesUnavailableError

TO = "familia@example.com"


@pytest.fixture
def ses(settings: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    settings.SES_REGION, settings.SES_CONFIGURATION_SET = "sa-east-1", "alvorvia-test"
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "teste")
    backend = SesEmailBackend()
    monkeypatch.setattr("django.core.mail.get_connection", lambda *a, **k: backend)
    with Stubber(backend.client) as stub:
        yield backend, stub


def _message() -> EmailMessage:
    return EmailMessage("Reunião", "Olá, Lia.", "ALVORVIA <nao-responda@example.com>", [TO])


def test_envia_e_devolve_o_identificador(ses: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _, stub = ses
    stub.add_response(
        "send_email", {"MessageId": "ses-1"},
        {
            "FromEmailAddress": ANY, "ConfigurationSetName": "alvorvia-test", "Content": {"Raw": {"Data": ANY}},
            "Destination": {"ToAddresses": [TO], "CcAddresses": [], "BccAddresses": []},
        },
    )  # fmt: skip
    assert DjangoEmailProvider().send(TO, "Reunião", "Olá, Lia.") == "ses-1"
    stub.assert_no_pending_responses()


@pytest.mark.parametrize(
    ("code", "status", "expected"),
    [
        ("TooManyRequestsException", 429, SesUnavailableError),
        ("InternalFailure", 500, SesUnavailableError),
        ("MessageRejected", 400, SesRejectedError),
        ("AccessDeniedException", 403, SesRejectedError),
    ],
)
def test_erro_diz_se_vale_repetir_e_nao_cita_o_destinatario(
    ses: Any, monkeypatch: pytest.MonkeyPatch, code: str, status: int, expected: type[Exception]
) -> None:
    backend, stub = ses
    monkeypatch.setattr("time.sleep", lambda _s: None)
    for _ in range(3):
        stub.add_client_error("send_email", code, f"Email address is not verified: {TO}", http_status_code=status)
    with pytest.raises(expected) as raised:
        backend.send_messages([_message()])
    assert str(raised.value) == code
    assert raised.value.__suppress_context__  # o erro original traz o endereço


def test_sem_rede_repete(ses: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    backend, _ = ses

    def offline(**_kwargs: Any) -> None:
        raise EndpointConnectionError(endpoint_url="https://email.sa-east-1.amazonaws.com")

    monkeypatch.setattr(backend.client, "send_email", offline)
    with pytest.raises(OSError, match="EndpointConnectionError"):  # o que as tarefas de identidade repetem
        backend.send_messages([_message()])
    backend.fail_silently = True
    assert backend.send_messages([_message()]) == 0
