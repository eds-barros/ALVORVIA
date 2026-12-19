"""Criptografia de campos e HMAC (ADR-0013)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from cryptography.fernet import Fernet
from django.test import override_settings

from apps.core import crypto
from apps.core.fields import EncryptedTextField


@pytest.fixture(autouse=True)
def _reset_keys() -> Iterator[None]:
    crypto.reset_key_cache()
    yield
    crypto.reset_key_cache()


def test_encrypt_round_trip_and_ciphertext_differs() -> None:
    token = crypto.encrypt("Diagnóstico: TEA")
    assert token != "Diagnóstico: TEA"
    assert "TEA" not in token
    assert crypto.decrypt(token) == "Diagnóstico: TEA"


def test_rotation_keeps_old_tokens_readable() -> None:
    old_key, new_key = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    with override_settings(FIELD_ENCRYPTION_KEYS=[old_key]):
        crypto.reset_key_cache()
        token = crypto.encrypt("segredo")
    with override_settings(FIELD_ENCRYPTION_KEYS=[new_key, old_key]):
        crypto.reset_key_cache()
        assert crypto.decrypt(token) == "segredo"
        rotated = crypto.rotate(token)
    with override_settings(FIELD_ENCRYPTION_KEYS=[new_key]):
        crypto.reset_key_cache()
        assert crypto.decrypt(rotated) == "segredo"
        with pytest.raises(crypto.DecryptionError):
            crypto.decrypt(token)


def test_pii_hmac_is_deterministic_and_keyed() -> None:
    value = crypto.pii_hmac("12345678909")
    assert value == crypto.pii_hmac("12345678909")
    assert value != crypto.pii_hmac("12345678900")
    assert len(value) == 64
    with override_settings(PII_HMAC_KEY="outra-chave"):
        assert crypto.pii_hmac("12345678909") != value


def test_encrypted_field_prep_and_load() -> None:
    field = EncryptedTextField()
    stored = field.get_prep_value("credencial")
    assert stored != "credencial"
    assert field.from_db_value(stored, None, None) == "credencial"  # type: ignore[arg-type]
    assert field.get_prep_value(None) is None
    assert field.get_prep_value("") == ""


def test_encrypted_field_rejects_filters() -> None:
    field = EncryptedTextField()
    with pytest.raises(TypeError):
        field.get_lookup("exact")
    assert field.get_lookup("isnull") is not None
