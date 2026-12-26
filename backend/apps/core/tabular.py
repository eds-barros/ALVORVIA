"""Relatórios em tabela: a mesma estrutura gera o Excel e o PDF (RF-BI-002, ADR-0045).

Cada módulo monta o seu ``TableReport``; aqui há só formatação, sem consulta ao banco.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from apps.core.exceptions import ConflictError, DomainError

Kind = Literal["text", "int", "number", "money", "pct", "date"]
Format = Literal["xlsx", "pdf"]
FORMATS: tuple[Format, ...] = ("xlsx", "pdf")
CONTENT_TYPES: dict[str, str] = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}
#: Acima disto, o arquivo é grande demais para sair na própria requisição (RNF-DES-05).
ROW_LIMITS: dict[str, int] = {"xlsx": 10_000, "pdf": 1_500}
#: Mais colunas do que isto pedem a página deitada.
PORTRAIT_COLUMNS = 6
#: A partir daqui (ata com muitas disciplinas), a letra diminui para não partir as palavras.
DENSE_COLUMNS = 11
EXCEL_FORMATS: dict[Kind, str] = {
    "text": "@", "int": "0", "number": "#,##0.00", "money": 'R$ #,##0.00', "pct": '0.0"%"', "date": "dd/mm/yyyy",
}  # fmt: skip
_FORMULA = ("=", "+", "-", "@", "\t", "\r")


@dataclass(frozen=True, slots=True)
class Column:
    title: str
    kind: Kind = "text"
    #: Largura relativa no PDF.
    width: float = 2.0
    #: Coluna de apoio, que não cabe no papel.
    excel_only: bool = False


@dataclass(frozen=True, slots=True)
class TableReport:
    """``rows`` traz os valores crus (data, decimal, texto); ``None`` sai vazio."""

    title: str
    columns: Sequence[Column]
    rows: Sequence[Sequence[Any]]
    #: O que foi filtrado, para quem lê o arquivo depois.
    filters: Sequence[tuple[str, str]] = ()
    total: Sequence[Any] | None = None
    notes: Sequence[str] = ()
    signatures: Sequence[str] = field(default=())


@dataclass(frozen=True, slots=True)
class Stamp:
    """Quem emitiu, por qual instituição e quando."""

    institution: str
    author: str
    at: datetime

    @property
    def text(self) -> str:
        by = f" por {self.author}" if self.author else ""
        return f"Emitido em {self.at:%d/%m/%Y às %H:%M}{by}"


def safe_cell(value: Any) -> str:
    """Neutraliza fórmulas ao exportar para planilha (CWE-1236)."""
    text = "" if value is None else str(value)
    return f"'{text}" if text[:1] in _FORMULA else text


def parse_format(raw: str | None) -> Format:
    for known in FORMATS:
        if (raw or "xlsx") == known:
            return known
    raise DomainError(
        "Formato inválido.", code="validation_error", errors={"file_format": [f"Use {' ou '.join(FORMATS)}."]}
    )


def ensure_exportable(total: int, fmt: Format) -> None:
    """Recusa antes de montar: nada a exportar, ou linhas demais para o formato."""
    if total == 0:
        raise ConflictError("Não há dados para exportar com estes filtros.", code="report_empty")
    if total > ROW_LIMITS[fmt]:
        limit = f"{ROW_LIMITS[fmt]:,}".replace(",", ".")
        hint = " ou escolha o Excel" if fmt == "pdf" and total <= ROW_LIMITS["xlsx"] else ""
        raise ConflictError(
            f"O relatório passa do limite de {limit} linhas. Filtre por unidade ou período{hint}.",
            code="report_too_large",
        )


def _thousands(value: Decimal, places: int) -> str:
    return f"{value:,.{places}f}".translate(str.maketrans(",.", ".,"))


def display(value: Any, kind: Kind) -> str:
    """Texto do valor como aparece no PDF."""
    if value is None or value == "":
        return "—"
    if isinstance(value, date):
        return f"{value:%d/%m/%Y}"
    if isinstance(value, Decimal):
        if kind == "money":
            return f"R$ {_thousands(value, 2)}"
        if kind == "pct":
            return f"{_thousands(value, 1)}%"
        text = _thousands(value, 2)
        return text[:-1] if text.endswith("0") else text
    return str(value)


# ----------------------------------------------------------------------------------------------- Excel


def _excel_value(value: Any) -> Any:
    return value if value is None or isinstance(value, int | Decimal | date) else safe_cell(value)


def render_xlsx(report: TableReport, stamp: Stamp) -> bytes:
    """Aba ``dados`` pronta para filtrar e somar; aba ``sobre`` com título, filtros e emissão."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    book = Workbook()
    sheet = book.worksheets[0]
    sheet.title = "dados"
    bold = Font(bold=True)
    sheet.append([safe_cell(c.title) for c in report.columns])
    for row in report.rows:
        sheet.append([_excel_value(v) for v in row])
    last = sheet.max_row
    if report.total is not None:
        sheet.append([_excel_value(v) for v in report.total])
    for i, column in enumerate(report.columns, start=1):
        letter = get_column_letter(i)
        longest = max((len(display(r[i - 1], column.kind)) for r in report.rows), default=0)
        sheet.column_dimensions[letter].width = max(10, min(48, max(longest, len(column.title)) + 2))
        sheet.cell(1, i).font = bold
        for line in range(2, sheet.max_row + 1):
            cell = sheet.cell(line, i)
            if not isinstance(cell.value, str):
                cell.number_format = EXCEL_FORMATS[column.kind]
            if line > last:
                cell.font = bold
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(report.columns))}{last}"

    about = book.create_sheet("sobre")
    pairs = [("Relatório", report.title), ("Instituição", stamp.institution), *report.filters]
    pairs += [("Emissão", stamp.text), *(("Observação", n) for n in report.notes)]
    for label, value in pairs:
        about.append([safe_cell(label), safe_cell(value)])
        about.cell(about.max_row, 1).font = bold
    about.column_dimensions["A"].width = 22
    about.column_dimensions["B"].width = 90
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


# ------------------------------------------------------------------------------------------------- PDF


def render_pdf(report: TableReport, stamp: Stamp) -> bytes:
    from apps.core.pdf import PdfBuilder

    shown = [i for i, c in enumerate(report.columns) if not c.excel_only]
    columns = [report.columns[i] for i in shown]

    def line(row: Sequence[Any], *, blank: str) -> list[str]:
        return [blank if row[i] is None else display(row[i], report.columns[i].kind) for i in shown]

    b = PdfBuilder(landscape=len(columns) > PORTRAIT_COLUMNS, lenient=True)
    b.add(stamp.institution, b.h1)
    b.add(report.title, b.h1)
    if report.filters:
        b.add(" · ".join(f"{label}: {value}" for label, value in report.filters))
    rows = [line(row, blank="—") for row in report.rows]
    if report.total is not None:
        rows.append(line(report.total, blank=""))
    b.table(
        [[c.title for c in columns]],
        rows,
        [c.width for c in columns],
        text_columns={i for i, c in enumerate(columns) if c.kind == "text"},
        bold_last=report.total is not None,
        dense=len(columns) >= DENSE_COLUMNS,
    )
    if report.notes:
        b.gap()
        for note in report.notes:
            b.add(note, b.cell)
    if report.signatures:
        b.signatures(list(report.signatures))
    return b.build(report.title, stamp.text)


def render(report: TableReport, fmt: Format, stamp: Stamp) -> bytes:
    ensure_exportable(len(report.rows), fmt)
    return render_pdf(report, stamp) if fmt == "pdf" else render_xlsx(report, stamp)
