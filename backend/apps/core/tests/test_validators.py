"""Validadores de CNPJ (numérico e alfanumérico) e CPF."""

from __future__ import annotations

import pytest

from apps.core.validators import is_valid_cnpj, is_valid_cpf, normalize_cnpj, normalize_cpf


@pytest.mark.parametrize(
    ("raw", "valid"),
    [
        ("11.222.333/0001-81", True),
        ("11222333000180", False),
        ("12.ABC.345/01DE-35", True),  # exemplo oficial do CNPJ alfanumérico (RFB)
        ("12.abc.345/01de-35", True),  # normalizado para maiúsculas
        ("12ABC34501DE36", False),
        ("00000000000000", False),
        ("1122233300018", False),
        ("12ABC34501DEA5", False),  # dígitos verificadores devem ser numéricos
    ],
)
def test_cnpj(raw: str, valid: bool) -> None:
    assert is_valid_cnpj(normalize_cnpj(raw)) is valid


@pytest.mark.parametrize(
    ("raw", "valid"),
    [("529.982.247-25", True), ("52998224724", False), ("111.111.111-11", False), ("123", False)],
)
def test_cpf(raw: str, valid: bool) -> None:
    assert is_valid_cpf(normalize_cpf(raw)) is valid
