"""Validadores de identificadores brasileiros (sem dependência de apps de negócio)."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError

_CNPJ_BODY = re.compile(r"^[0-9A-Z]{12}[0-9]{2}$")
_CNPJ_WEIGHTS_1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_CNPJ_WEIGHTS_2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_CPF_PATTERN = re.compile(r"^[0-9]{11}$")
_MOD11_LOW = 2  # restos menores que 2 geram dígito 0


def normalize_cnpj(value: str) -> str:
    """Remove máscara (``.``, ``/``, ``-``, espaços) e converte para maiúsculas."""
    return re.sub(r"[\s./-]", "", value or "").upper()


def _cnpj_digit(body: str, weights: tuple[int, ...]) -> int:
    # Valor de cada caractere = código ASCII − 48 (numérico e alfanumérico, IN RFB nº 2.229/2024).
    total = sum((ord(char) - 48) * weight for char, weight in zip(body, weights, strict=True))
    remainder = total % 11
    return 0 if remainder < _MOD11_LOW else 11 - remainder


def is_valid_cnpj(value: str) -> bool:
    """Valida CNPJ numérico ou alfanumérico já normalizado (14 caracteres)."""
    if not _CNPJ_BODY.match(value) or len(set(value)) == 1:
        return False
    first = _cnpj_digit(value[:12], _CNPJ_WEIGHTS_1)
    second = _cnpj_digit(value[:12] + str(first), _CNPJ_WEIGHTS_2)
    return value[12:] == f"{first}{second}"


def validate_cnpj(value: str) -> None:
    """Validador Django: aceita apenas CNPJ normalizado e com dígitos verificadores corretos."""
    if not is_valid_cnpj(value):
        raise ValidationError("CNPJ inválido.", code="invalid_cnpj")


def normalize_cpf(value: str) -> str:
    """Mantém apenas dígitos."""
    return re.sub(r"\D", "", value or "")


def is_valid_cpf(value: str) -> bool:
    """Valida CPF normalizado (11 dígitos) pelos dígitos verificadores."""
    if not _CPF_PATTERN.match(value) or len(set(value)) == 1:
        return False
    for size in (9, 10):
        total = sum(int(value[i]) * (size + 1 - i) for i in range(size))
        digit = (total * 10) % 11 % 10
        if digit != int(value[size]):
            return False
    return True
