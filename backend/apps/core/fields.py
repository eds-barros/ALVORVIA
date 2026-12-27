"""Campos de model customizados."""

from __future__ import annotations

from typing import Any

from django.db import models
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.models.expressions import Expression

from apps.core import crypto


class EncryptedTextField(models.TextField):  # type: ignore[type-arg]
    """Texto cifrado na aplicação com MultiFernet (ADR-0013).

    O banco guarda apenas o token. Não suporta filtros nem ordenação (somente ``isnull``);
    para busca exata, use uma coluna HMAC auxiliar (``apps.core.crypto.pii_hmac``).
    """

    description = "Texto cifrado (Fernet)"

    def get_prep_value(self, value: Any) -> Any:
        value = super().get_prep_value(value)
        if value is None or value == "":
            return value
        return crypto.encrypt(str(value))

    def from_db_value(self, value: str | None, expression: Expression, connection: BaseDatabaseWrapper) -> str | None:
        if value is None or value == "":
            return value
        return crypto.decrypt(value)

    def get_lookup(self, lookup_name: str) -> Any:
        if lookup_name != "isnull":
            raise TypeError(f"EncryptedTextField não suporta o filtro '{lookup_name}'.")
        return super().get_lookup(lookup_name)


def encrypted_columns() -> list[tuple[str, str]]:
    """Tabela e coluna de cada campo cifrado, para a troca de chave e o teste de restauração."""
    from django.apps import apps

    return sorted(
        (model._meta.db_table, field.column)
        for model in apps.get_models()
        for field in model._meta.local_fields
        if isinstance(field, EncryptedTextField)
    )
