"""Geração do dicionário de dados a partir dos models (ADR-0016)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from django.apps import AppConfig, apps
from django.conf import settings
from django.db import models

from apps.core.checks import classifiable_field_names
from apps.core.data_classification import TECHNICAL_FIELDS, DataClass
from apps.core.fields import EncryptedTextField

HEADER = "<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->\n\n"
UNCLASSIFIED = "**NÃO CLASSIFICADO**"


@dataclass(frozen=True)
class FieldRow:
    """Linha do dicionário para um campo."""

    name: str
    column: str
    type: str
    nullable: bool
    unique: bool
    default: str
    data_class: str
    encrypted: bool
    description: str


def _schema_of(app_config: AppConfig) -> str:
    shared = app_config.name in settings.SHARED_APPS
    tenant = app_config.name in settings.TENANT_APPS
    if shared and tenant:
        return "public e tenant"
    return "public" if shared else "tenant"


def _type_of(field: models.Field) -> str:  # type: ignore[type-arg]
    related = field.related_model
    if field.is_relation and related is not None and not isinstance(related, str):
        kind = "M2M" if field.many_to_many else "FK"
        return f"{kind} → {related._meta.label}"
    if isinstance(field, EncryptedTextField):
        return "EncryptedTextField"
    internal = field.get_internal_type()
    max_length = getattr(field, "max_length", None)
    return f"{internal}({max_length})" if max_length and internal == "CharField" else internal


def _default_of(field: models.Field) -> str:  # type: ignore[type-arg]
    if not field.has_default():
        return "—"
    default = field.default
    if callable(default):
        return f"`{getattr(default, '__name__', 'callable')}()`"
    return f"`{default!r}`"


def _data_class_of(field_name: str, declared: dict[str, DataClass]) -> str:
    if field_name in TECHNICAL_FIELDS or not declared:
        return DataClass.NON_PERSONAL.label
    if field_name not in declared:
        return UNCLASSIFIED
    return str(DataClass(declared[field_name]).label)


def _rows(model: type[models.Model]) -> list[FieldRow]:
    declared: dict[str, DataClass] = getattr(model, "PERSONAL_DATA", {}) or {}
    rows: list[FieldRow] = []
    names = {f.name for f in model._meta.concrete_fields} | set(classifiable_field_names(model))
    for field in model._meta.get_fields(include_hidden=False):
        if field.name not in names or not isinstance(field, models.Field):
            continue
        description = field.db_comment or str(field.help_text or "") or "—"
        rows.append(
            FieldRow(
                name=field.name,
                column=field.column if field.concrete else "—",
                type=_type_of(field),
                nullable=bool(field.null),
                unique=bool(field.unique),
                default=_default_of(field),
                data_class=_data_class_of(field.name, declared),
                encrypted=isinstance(field, EncryptedTextField),
                description=description.replace("|", r"\|"),
            )
        )
    return rows


def _yes(value: bool) -> str:
    return "sim" if value else "não"


def _constraints_and_indexes(model: type[models.Model]) -> list[str]:
    meta = model._meta
    items: list[str] = []
    for constraint in meta.constraints:
        fields = getattr(constraint, "fields", ()) or ()
        expressions = getattr(constraint, "expressions", ()) or ()
        target = ", ".join(fields) if fields else ", ".join(str(e) for e in expressions)
        condition = getattr(constraint, "condition", None)
        suffix = f" — condição: `{condition}`" if condition is not None else ""
        items.append(f"- Restrição `{constraint.name}` ({type(constraint).__name__}): {target}{suffix}\n")
    for index in meta.indexes:
        partial = f" — parcial: `{index.condition}`" if index.condition is not None else ""
        items.append(f"- Índice `{index.name}`: {', '.join(index.fields)}{partial}\n")
    return ["\n**Restrições e índices**\n\n", *items] if items else []


def render_app(app_config: AppConfig) -> str:
    """Markdown do dicionário de um app."""
    lines = [
        HEADER,
        f"# Dicionário de dados — `{app_config.label}`\n\n",
        f"Schema: **{_schema_of(app_config)}** · App: `{app_config.name}`\n",
    ]
    for model in sorted(app_config.get_models(), key=lambda m: m._meta.db_table):
        meta = model._meta
        lines.append(f"\n## `{meta.db_table}` — {meta.object_name}\n\n")
        if meta.db_table_comment:
            lines.append(f"{meta.db_table_comment}\n\n")
        elif model.__doc__:
            lines.append(f"{model.__doc__.strip().splitlines()[0]}\n\n")
        lines.append("| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |\n")
        lines.append("|---|---|---|---|---|---|---|---|---|\n")
        for row in _rows(model):
            lines.append(
                f"| `{row.name}` | `{row.column}` | {row.type} | {_yes(row.nullable)} | {_yes(row.unique)} | "
                f"{row.default} | {row.data_class} | {_yes(row.encrypted)} | {row.description} |\n"
            )
        lines.extend(_constraints_and_indexes(model))
    return "".join(lines)


def local_app_configs() -> list[AppConfig]:
    """Apps do projeto (``apps.*``) que possuem models."""
    return sorted(
        (c for c in apps.get_app_configs() if c.name.startswith("apps.") and list(c.get_models())),
        key=lambda c: c.label,
    )


def render_all() -> dict[str, str]:
    """Mapa nome do arquivo → conteúdo, incluindo o índice."""
    files = {f"{c.label}.md": render_app(c) for c in local_app_configs()}
    index = [HEADER, "# Dicionário de dados gerado\n\n", "| App | Tabelas |\n", "|---|---|\n"]
    for config in local_app_configs():
        tables = ", ".join(f"`{m._meta.db_table}`" for m in sorted(config.get_models(), key=lambda m: m._meta.db_table))
        index.append(f"| [{config.label}]({config.label}.md) | {tables} |\n")
    files["README.md"] = "".join(index)
    return files


def default_output_dir() -> Path:
    """Diretório padrão: ``docs/dados/dicionario`` na raiz do repositório."""
    return Path(settings.BASE_DIR).parent / "docs" / "dados" / "dicionario"
