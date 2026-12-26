"""Dados pessoais do titular espalhados pelos módulos (ADR-0044, RN-LGPD-004, RN-LGPD-007).

Cada módulo registra uma fonte no ``ready()`` e responde só pelos próprios dados: o que guarda, o que
impede a eliminação, o que precisa ser mantido e o que apaga. O relatório do titular e a eliminação
percorrem as fontes na mesma transação; um módulo novo entra sem mudar o ``privacy``.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import DomainError


@dataclass(frozen=True, slots=True)
class DataSubject:
    """Titular, com as chaves pelas quais os módulos o conhecem."""

    person_id: uuid.UUID
    student_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    cpf: str = field(default="", repr=False)
    #: Algum módulo tem registro de guarda obrigatória: nome, nascimento e CPF permanecem.
    keep_identity: bool = True


@dataclass(frozen=True, slots=True)
class Section:
    """Bloco do relatório: pares (``fields``) ou tabela (``columns`` e ``rows``)."""

    title: str
    fields: list[tuple[str, str]] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.rows and not any(value for _, value in self.fields)

    def as_data(self) -> dict[str, Any]:
        """Forma estruturada, para o arquivo JSON."""
        if self.columns:
            return {"title": self.title, "items": [dict(zip(self.columns, row, strict=True)) for row in self.rows]}
        return {"title": self.title, "fields": dict(self.fields)}


@dataclass(frozen=True, slots=True)
class Erased:
    """O que o módulo eliminou e o que manteve, em texto para o titular."""

    removed: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)


class PersonalDataSource:
    """Base das fontes: o módulo implementa só o que se aplica a ele."""

    name = ""
    order = 100

    def collect(self, subject: DataSubject) -> list[Section]:
        return []

    def review_notes(self, subject: DataSubject) -> list[str]:
        """Avisos para quem atende, nunca incluídos no relatório."""
        return []

    def blockers(self, subject: DataSubject) -> list[str]:
        """Códigos do que impede a eliminação."""
        return []

    def retentions(self, subject: DataSubject) -> list[str]:
        """Registros que obrigam a manter a identificação do titular (prazos: AV-09)."""
        return []

    def erase(self, subject: DataSubject, reason: str) -> Erased:
        return Erased()


_sources: dict[str, PersonalDataSource] = {}


def register_personal_data(source: PersonalDataSource) -> None:
    """Registra a fonte de um módulo (chamado no ``ready()`` do app)."""
    _sources[source.name] = source


def sources() -> list[PersonalDataSource]:
    return sorted(_sources.values(), key=lambda s: (s.order, s.name))


def collect(subject: DataSubject) -> list[Section]:
    return [section for source in sources() for section in source.collect(subject) if not section.is_empty]


def _each(method: str, subject: DataSubject) -> list[str]:
    return [item for source in sources() for item in getattr(source, method)(subject)]


def review_notes(subject: DataSubject) -> list[str]:
    return _each("review_notes", subject)


def blockers(subject: DataSubject) -> list[str]:
    return _each("blockers", subject)


def retentions(subject: DataSubject) -> list[str]:
    return _each("retentions", subject)


@transaction.atomic
def erase(subject: DataSubject, *, reason: str) -> Erased:
    """Elimina em todos os módulos ou em nenhum (RN-LGPD-004)."""
    found = blockers(subject)
    if found:
        raise DomainError(
            "A pessoa tem vínculo ativo; encerre-o antes de anonimizar.",
            code="person_has_active_links",
            errors={"blockers": found},
        )
    kept = retentions(subject)
    subject = replace(subject, keep_identity=bool(kept))
    removed: list[str] = []
    for source in sources():
        result = source.erase(subject, reason)
        removed += result.removed
        kept += result.kept
    return Erased(removed=removed, kept=list(dict.fromkeys(kept)))


# ------------------------------------------------------------------ formatação do relatório


def text(value: Any) -> str:
    """Valor como o titular o lê: datas brasileiras, sim/não, decimal com vírgula."""
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return "Sim" if value else "Não"
    if isinstance(value, datetime):
        return f"{timezone.localtime(value):%d/%m/%Y %H:%M}"
    if isinstance(value, date):
        return f"{value:%d/%m/%Y}"
    if isinstance(value, Decimal):
        return f"{value.normalize():f}".replace(".", ",")
    return str(value)


def money(value: Decimal | None) -> str:
    if value is None:
        return ""
    return "R$ " + f"{value:,.2f}".translate(str.maketrans(",.", ".,"))


def table(title: str, columns: list[str], rows: Iterable[Iterable[Any]]) -> Section:
    return Section(title, columns=columns, rows=[[text(v) for v in row] for row in rows])


def pairs(title: str, items: Iterable[tuple[str, Any]]) -> Section:
    return Section(title, fields=[(label, text(value)) for label, value in items])
