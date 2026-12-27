"""Troca da chave dos campos cifrados (ADR-0013, docs/operacao/rotacao-de-chaves.md)."""

from __future__ import annotations

from typing import Any

import pytest
from cryptography.fernet import Fernet
from django.core.management import CommandError, call_command
from django.db import connection

from apps.core import crypto
from apps.identity.models import TotpDevice, User

pytestmark = pytest.mark.postgres


def _raw() -> str:
    with connection.cursor() as cursor:
        cursor.execute("SELECT encrypted_secret FROM public.identity_totp_device")
        return str(cursor.fetchone()[0])


def test_troca_de_chave_do_inicio_ao_fim(tenants: list[Any], settings: Any) -> None:
    old, new = settings.FIELD_ENCRYPTION_KEYS[0], Fernet.generate_key().decode()
    user = User.objects.create_user("chave@example.com")
    TotpDevice.objects.create(user=user, encrypted_secret="SEGREDO")
    call_command("rotate_field_keys", "--check")
    try:
        settings.FIELD_ENCRYPTION_KEYS = [new, old]
        crypto.reset_key_cache()
        with pytest.raises(CommandError, match="1 valores"):
            call_command("rotate_field_keys", "--check")
        call_command("rotate_field_keys")
        call_command("rotate_field_keys", "--check")
        after = _raw()
        call_command("rotate_field_keys")  # repetir não regrava
        assert _raw() == after

        settings.FIELD_ENCRYPTION_KEYS = [new]  # a antiga pode sair
        crypto.reset_key_cache()
        assert TotpDevice.objects.get().encrypted_secret == "SEGREDO"
    finally:
        settings.FIELD_ENCRYPTION_KEYS = [old]
        crypto.reset_key_cache()
