"""Montagem de PDF com o reportlab, comum aos documentos emitidos pelos módulos. Só leiaute."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from apps.core.exceptions import DomainError

#: Codificação das fontes padrão do PDF (cobre o português).
PDF_ENCODING = "cp1252"
Pairs = Sequence[tuple[str, str]]
GRID = "#9CA3AF"
HEADER = "#E5E7EB"


def pdf_text(value: str) -> str:
    try:
        value.encode(PDF_ENCODING)
    except UnicodeEncodeError as exc:
        raise DomainError(
            f"O caractere “{exc.object[exc.start]}” não pode ser impresso no documento.",
            code="document_character_unsupported",
        ) from exc
    return escape(value).replace("\n", "<br/>")


class PdfBuilder:
    """Reúne estilos e blocos do reportlab, importado só quando um PDF é gerado."""

    def __init__(self, *, landscape: bool = False, lenient: bool = False) -> None:
        """``lenient``: troca por "?" o caractere fora da fonte, em vez de recusar o documento."""
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.pagesizes import landscape as turn
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import cm

        self.lenient = lenient
        self.cm = cm
        self.size = turn(A4) if landscape else A4
        self.width = self.size[0] - 3 * cm
        self.body = ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13, spaceAfter=6)
        self.cell = ParagraphStyle("cell", parent=self.body, fontSize=8, leading=10, spaceAfter=0)
        self.center = ParagraphStyle("center", parent=self.cell, alignment=TA_CENTER)
        self.bold = ParagraphStyle("bold", parent=self.cell, fontName="Helvetica-Bold")
        self.bold_center = ParagraphStyle("bold_center", parent=self.bold, alignment=TA_CENTER)
        self.h1 = ParagraphStyle(
            "h1", parent=self.body, fontName="Helvetica-Bold", fontSize=13, leading=17, alignment=TA_CENTER
        )
        self.h2 = ParagraphStyle("h2", parent=self.body, fontName="Helvetica-Bold", fontSize=10, spaceBefore=8)
        self.story: list[Any] = []

    def text(self, value: str) -> str:
        if self.lenient:
            value = value.encode(PDF_ENCODING, "replace").decode(PDF_ENCODING)
        return pdf_text(value)

    def add(self, text: str, style: Any = None) -> None:
        from reportlab.platypus import Paragraph

        self.story.append(Paragraph(self.text(text), style or self.body))

    def gap(self, height: float = 0.3) -> None:
        from reportlab.platypus import Spacer

        self.story.append(Spacer(1, height * self.cm))

    def page_break(self) -> None:
        from reportlab.platypus import PageBreak

        self.story.append(PageBreak())

    def pairs(self, items: Pairs) -> None:
        from reportlab.platypus import Paragraph

        for label, value in items:
            self.story.append(Paragraph(f"<b>{self.text(label)}:</b> {self.text(value or '—')}", self.body))

    def table(
        self,
        header: list[list[str]],
        rows: list[list[str]],
        widths: list[float],
        *,
        spans: Iterable[tuple[tuple[int, int], tuple[int, int]]] = (),
        text_columns: set[int] = frozenset({0}),  # type: ignore[assignment]
    ) -> None:
        """``widths``: proporções; a tabela ocupa a largura da página e repete o cabeçalho."""
        from reportlab.lib.colors import HexColor
        from reportlab.platypus import Paragraph, Table, TableStyle

        scale = self.width / sum(widths)
        cells = [[Paragraph(self.text(c), self.bold if i in text_columns else self.bold_center)
                  for i, c in enumerate(row)] for row in header]  # fmt: skip
        cells += [[Paragraph(self.text(c), self.cell if i in text_columns else self.center)
                   for i, c in enumerate(row)] for row in rows]  # fmt: skip
        style = [
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor(GRID)),
            ("BACKGROUND", (0, 0), (-1, len(header) - 1), HexColor(HEADER)),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            *(("SPAN", a, b) for a, b in spans),
        ]
        self.story.append(
            Table(cells, colWidths=[w * scale for w in widths], repeatRows=len(header), style=TableStyle(style))
        )

    def signatures(self, names: list[str]) -> None:
        from reportlab.platypus import KeepTogether, Paragraph, Spacer, Table

        line = [Paragraph("_" * 34 + "<br/>" + self.text(n), self.center) for n in names]
        self.story.append(
            KeepTogether([Spacer(1, 1.6 * self.cm), Table([line], colWidths=[self.width / len(names)] * len(names))])
        )

    def build(self, title: str, footer: str = "") -> bytes:
        from reportlab.platypus import SimpleDocTemplate

        def page(canvas: Any, doc: Any) -> None:
            canvas.setFont("Helvetica", 8)
            canvas.drawString(1.5 * self.cm, 1 * self.cm, footer)
            canvas.drawRightString(self.size[0] - 1.5 * self.cm, 1 * self.cm, f"Página {doc.page}")

        buffer = BytesIO()
        SimpleDocTemplate(
            buffer, pagesize=self.size, title=title, author="ALVORVIA", leftMargin=1.5 * self.cm,
            rightMargin=1.5 * self.cm, topMargin=1.5 * self.cm, bottomMargin=1.8 * self.cm,
        ).build(self.story, onFirstPage=page, onLaterPages=page)  # fmt: skip
        return buffer.getvalue()
