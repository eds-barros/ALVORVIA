"""Primitivas de proteção de dados pessoais (ADR-0013).

- ``encrypt``/``decrypt``: MultiFernet; a primeira chave de ``FIELD_ENCRYPTION_KEYS`` cifra e
  todas decifram, o que permite rotação com re-cifragem em lote.
- ``pii_hmac``: HMAC-SHA256 para colunas de busca exata e unicidade (ex.: ``cpf_hmac``).
"""

from __future__ import annotations

import hashlib
import hmac
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class DecryptionError(Exception):
    """O valor não pôde ser decifrado com nenhuma das chaves configuradas."""


@lru_cache(maxsize=1)
def _fernet() -> MultiFernet:
    keys = [k for k in settings.FIELD_ENCRYPTION_KEYS if k]
    if not keys:
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEYS não configurado (ADR-0013).")
    return MultiFernet([Fernet(k.encode()) for k in keys])


def reset_key_cache() -> None:
    """Descarta as chaves em memória (uso em testes e após rotação)."""
    _fernet.cache_clear()


def encrypt(plaintext: str) -> str:
    """Cifra um texto e devolve o token Fernet em ASCII."""
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt(token: str) -> str:
    """Decifra um token Fernet produzido por ``encrypt``."""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise DecryptionError("Falha ao decifrar valor protegido.") from exc


def rotate(token: str) -> str:
    """Re-cifra um token com a chave primária atual (rotação de chaves)."""
    return _fernet().rotate(token.encode("ascii")).decode("ascii")


def uses_current_key(token: str) -> bool:
    """Se o token foi cifrado com a primeira chave da lista."""
    key = next(k for k in settings.FIELD_ENCRYPTION_KEYS if k)
    try:
        Fernet(key.encode()).decrypt(token.encode("ascii"))
    except InvalidToken:
        return False
    return True


def pii_hmac(value: str) -> str:
    """HMAC-SHA256 hexadecimal de um identificador pessoal já normalizado."""
    key = settings.PII_HMAC_KEY.encode("utf-8")
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()
