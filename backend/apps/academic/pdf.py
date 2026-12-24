"""PDFs do módulo acadêmico: boletim, ata do conselho e histórico escolar. Só leiaute, sem consulta ao banco."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from apps.core.exceptions import DomainError

#: Codificação das fontes padrão do PDF (cobre o português).
PDF_ENCODING = "cp1252"
Pairs = Sequence[tuple[str, str]]
GRID = "#9CA3AF"
HEADER = "#E5E7EB"


@dataclass(frozen=True, slots=True)
class CardPage:
    """Boletim de um aluno."""

    head: Pairs
    stages: list[str]
    #: Disciplina, (nota, faltas) por etapa e as colunas finais.
    rows: list[list[str]]
    final_columns: list[str]
    summary: Pairs
    #: (disciplina · etapa, texto) dos pareceres.
    reports: Pairs = field(default_factory=list)


def _text(value: str) -> str:
    try:
        value.encode(PDF_ENCODING)
    except UnicodeEncodeError as exc:
        raise DomainError(
            f"O caractere “{exc.object[exc.start]}” não pode ser impresso no documento.",
            code="document_character_unsupported",
        ) from exc
    return escape(value).replace("\n", "<br/>")


class _Builder:
    """Reúne estilos e blocos do reportlab, importado só quando um PDF é gerado."""

    def __init__(self, *, landscape: bool = False) -> None:
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.pagesizes import landscape as turn
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import cm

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

    def add(self, text: str, style: Any = None) -> None:
        from reportlab.platypus import Paragraph

        self.story.append(Paragraph(_text(text), style or self.body))

    def gap(self, height: float = 0.3) -> None:
        from reportlab.platypus import Spacer

        self.story.append(Spacer(1, height * self.cm))

    def page_break(self) -> None:
        from reportlab.platypus import PageBreak

        self.story.append(PageBreak())

    def pairs(self, items: Pairs) -> None:
        from reportlab.platypus import Paragraph

        for label, value in items:
            self.story.append(Paragraph(f"<b>{_text(label)}:</b> {_text(value or '—')}", self.body))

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
        cells = [[Paragraph(_text(c), self.bold if i in text_columns else self.bold_center)
                  for i, c in enumerate(row)] for row in header]  # fmt: skip
        cells += [[Paragraph(_text(c), self.cell if i in text_columns else self.center)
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

        line = [Paragraph("_" * 34 + "<br/>" + _text(n), self.center) for n in names]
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


def report_cards(institution: str, pages: list[CardPage], footer: str) -> bytes:
    """Um boletim por página."""
    b = _Builder(landscape=True)
    for i, p in enumerate(pages):
        if i:
            b.page_break()
        b.add(institution, b.h1)
        b.add("Boletim escolar", b.h1)
        b.add(" · ".join(f"{label}: {value}" for label, value in p.head))
        n = len(p.stages)
        top = ["Disciplina", *(x for s in p.stages for x in (s, "")), *p.final_columns]
        sub = ["", *(x for _ in p.stages for x in ("Nota", "Faltas")), *("" for _ in p.final_columns)]
        spans = [((0, 0), (0, 1))]
        spans += [((1 + 2 * k, 0), (2 + 2 * k, 0)) for k in range(n)]
        spans += [((1 + 2 * n + k, 0), (1 + 2 * n + k, 1)) for k in range(len(p.final_columns))]
        widths = [4.2, *([1.5, 1.3] * n), *([1.7] * (len(p.final_columns) - 1)), 3.0][
            : 1 + 2 * n + len(p.final_columns)
        ]
        b.table([top, sub], p.rows, widths, spans=spans)
        b.gap()
        b.pairs(p.summary)
        for title, text in p.reports:
            b.add(title, b.h2)
            b.add(text)
    return b.build("Boletim escolar", footer)


def council_minutes(*, head: Pairs, participants: str, notes: str, rows: list[list[str]]) -> bytes:
    b = _Builder()
    b.add("Ata do conselho de classe", b.h1)
    b.pairs(head)
    b.add("Participantes", b.h2)
    b.add(participants)
    if notes:
        b.add("Registro da reunião", b.h2)
        b.add(notes)
    b.add("Deliberações", b.h2)
    if rows:
        header = [["Aluno", "Situação apurada", "Deliberação", "Situação final", "Motivo"]]
        b.table(header, rows, [3.4, 2.6, 2, 2.6, 5], text_columns={0, 1, 2, 3, 4})
    else:
        b.add("O conselho não deliberou sobre alunos específicos.")
    b.signatures(["Direção", "Coordenação", "Secretaria"])
    return b.build("Ata do conselho de classe")


@dataclass(frozen=True, slots=True)
class TranscriptYear:
    year: str
    level: str
    school: str
    place: str
    outcome: str
    hours: str
    attendance: str
    #: Disciplina → (nota, carga horária).
    subjects: dict[str, tuple[str, str]]


def transcript(institution: Pairs, student: Pairs, years: list[TranscriptYear], footer: str) -> bytes:
    b = _Builder(landscape=True)
    b.add("Histórico escolar", b.h1)
    b.pairs([(" · ".join(k for k, _ in institution), " · ".join(v for _, v in institution))])
    b.pairs(student)
    b.add("Estudos realizados", b.h2)
    b.table(
        [["Ano", "Série", "Escola", "Cidade/UF", "Carga horária", "Frequência", "Resultado"]],
        [[y.year, y.level, y.school, y.place, y.hours, y.attendance, y.outcome] for y in years],
        [1.2, 2.4, 5, 3, 1.8, 1.8, 3.4], text_columns={1, 2, 3, 6},
    )  # fmt: skip
    graded = [y for y in years if y.subjects]
    if graded:
        b.add("Aproveitamento por disciplina (nota e carga horária)", b.h2)
        names = sorted({n for y in graded for n in y.subjects}, key=str.casefold)
        top = ["Disciplina", *(x for y in graded for x in (f"{y.year} · {y.level}", ""))]
        sub = ["", *(x for _ in graded for x in ("Nota", "CH"))]
        rows = [[n, *(x for y in graded for x in y.subjects.get(n, ("—", "—")))] for n in names]
        spans = [((0, 0), (0, 1)), *(((1 + 2 * k, 0), (2 + 2 * k, 0)) for k in range(len(graded)))]
        b.table([top, sub], rows, [4, *([1.3, 1.1] * len(graded))], spans=spans)
    b.signatures(["Secretaria", "Direção"])
    return b.build("Histórico escolar", footer)
