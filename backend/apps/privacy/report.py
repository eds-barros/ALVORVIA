"""Relatório do titular em PDF (leitura) e JSON (formato estruturado). Só leiaute."""

from __future__ import annotations

import json
from datetime import datetime

from apps.core.pdf import Pairs, PdfBuilder
from apps.core.personal_data import Section, text

#: Células maiores que isto não cabem em coluna: a linha vira uma lista de campos.
LONG_CELL = 200
NOTE = (
    "Este relatório reúne os dados pessoais que a instituição guarda no sistema ALVORVIA. Não inclui "
    "documentos em papel nem dados de outras pessoas. Os documentos digitalizados são listados; peça a "
    "cópia à escola."
)


def _add(b: PdfBuilder, section: Section) -> None:
    b.add(section.title, b.h2)
    if not section.columns:
        b.pairs([(label, value) for label, value in section.fields if value])
    elif any(len(cell) > LONG_CELL for row in section.rows for cell in row):
        for row in section.rows:
            b.pairs([(c, v) for c, v in zip(section.columns, row, strict=True) if v])
            b.gap()
    else:
        columns = set(range(len(section.columns)))
        b.table([section.columns], section.rows, [1.0] * len(section.columns), text_columns=columns)
        b.gap()


def as_pdf(head: Pairs, sections: list[Section], footer: str) -> bytes:
    b = PdfBuilder(landscape=True, lenient=True)
    b.add("Relatório de dados pessoais", b.h1)
    b.pairs(head)
    b.add(NOTE)
    for section in sections:
        _add(b, section)
    return b.build("Relatório de dados pessoais", footer)


def as_json(head: Pairs, sections: list[Section], generated_at: datetime) -> bytes:
    body = {
        "gerado_em": generated_at.isoformat(),
        "identificacao": {label: text(value) for label, value in head},
        "secoes": [s.as_data() for s in sections],
    }
    return json.dumps(body, ensure_ascii=False, indent=2).encode()
