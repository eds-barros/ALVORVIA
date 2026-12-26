"""PDFs do módulo acadêmico: boletim, ata do conselho e histórico escolar. Só leiaute, sem consulta ao banco."""

from __future__ import annotations

from dataclasses import dataclass, field

from apps.core.pdf import Pairs, PdfBuilder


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


def report_cards(institution: str, pages: list[CardPage], footer: str) -> bytes:
    """Um boletim por página."""
    b = PdfBuilder(landscape=True)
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
    b = PdfBuilder()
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
    b = PdfBuilder(landscape=True)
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
