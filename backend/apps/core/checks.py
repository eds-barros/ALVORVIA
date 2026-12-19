"""System checks da fundação.

- ``core.E001``: model com dados pessoais tem campo sem classificação LGPD (ADR-0016).
- ``core.E002``: ``PERSONAL_DATA`` cita campo inexistente.
"""

from __future__ import annotations

from typing import Any

from django.apps import apps
from django.core.checks import CheckMessage, Error, Tags, register
from django.db import models

from apps.core.data_classification import TECHNICAL_FIELDS


def classifiable_field_names(model: type[models.Model]) -> list[str]:
    """Campos próprios do model que exigem classificação (concretos e M2M declarados)."""
    names: list[str] = []
    for field in model._meta.get_fields(include_hidden=False):
        if field.auto_created and not field.concrete:
            continue  # relações reversas
        if not (field.concrete or field.many_to_many):
            continue
        if field.name in TECHNICAL_FIELDS:
            continue
        names.append(field.name)
    return names


def classification_errors(model: type[models.Model]) -> list[CheckMessage]:
    """Erros de classificação LGPD de um model (vazio se não declara dados pessoais)."""
    declared: dict[str, Any] = getattr(model, "PERSONAL_DATA", {}) or {}
    if not declared:
        return []
    errors: list[CheckMessage] = []
    fields = set(classifiable_field_names(model))
    missing = sorted(fields - set(declared))
    unknown = sorted(set(declared) - fields - TECHNICAL_FIELDS)
    label = model._meta.label
    if missing:
        errors.append(
            Error(
                f"{label}: campos sem classificação LGPD: {', '.join(missing)}.",
                hint="Declare cada campo em PERSONAL_DATA (docs/dados/classificacao-dados-pessoais.md).",
                obj=model,
                id="core.E001",
            )
        )
    if unknown:
        errors.append(
            Error(
                f"{label}: PERSONAL_DATA cita campos inexistentes: {', '.join(unknown)}.",
                obj=model,
                id="core.E002",
            )
        )
    return errors


@register(Tags.models)
def check_personal_data_classification(app_configs: Any = None, **kwargs: Any) -> list[CheckMessage]:
    """Garante que todo model do projeto com dados pessoais classifique todos os seus campos."""
    errors: list[CheckMessage] = []
    for model in apps.get_models():
        if model.__module__.startswith("apps."):
            errors.extend(classification_errors(model))
    return errors
