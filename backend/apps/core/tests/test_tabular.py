"""Relatórios em tabela: Excel e PDF a partir da mesma estrutura (RF-BI-002, ADR-0045)."""

from __future__ import annotations

import io
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest
from openpyxl import load_workbook

from apps.core import tabular
from apps.core.exceptions import ConflictError, DomainError
from apps.core.tabular import Column, Stamp, TableReport

STAMP = Stamp("Escola Exemplo Ltda.", "Ana Secretaria", datetime(2026, 12, 26, 14, 5, tzinfo=UTC))
REPORT = TableReport(
    title="Parcelas",
    columns=(
        Column("Aluno"), Column("RA", excel_only=True), Column("Vencimento", "date"), Column("Valor", "money"),
        Column("Frequência", "pct"),
    ),
    rows=[
        ["Zoë =1+1", "0001", date(2026, 3, 5), Decimal("1234.50"), Decimal("87.5")],
        ["=HYPERLINK(1)", "0002", None, Decimal("10"), None],
    ],
    filters=[("Unidade", "Sede"), ("Busca", "=cmd()")],
    total=["Total", None, None, Decimal("1244.50"), None],
    notes=["Observação."],
    signatures=("Secretaria",),
)  # fmt: skip


def test_excel_guarda_numeros_e_datas_e_neutraliza_formulas() -> None:
    book = load_workbook(io.BytesIO(tabular.render(REPORT, "xlsx", STAMP)))
    data, about = book["dados"], book["sobre"]
    assert [c.value for c in data[1]] == ["Aluno", "RA", "Vencimento", "Valor", "Frequência"]
    assert data["B2"].value == "0001"  # o zero à esquerda não se perde
    assert (data["C2"].value.date(), data["C2"].number_format) == (date(2026, 3, 5), "dd/mm/yyyy")
    assert (data["D2"].value, data["D2"].number_format) == (1234.5, "R$ #,##0.00")
    assert (data["A3"].value, data["A3"].data_type) == ("'=HYPERLINK(1)", "s")
    assert data["C3"].value is None
    assert (data["A4"].value, data["D4"].value, data["D4"].font.bold) == ("Total", 1244.5, True)
    # O total fica fora do filtro automático.
    assert (data.auto_filter.ref, data.freeze_panes) == ("A1:E3", "A2")
    rows = {a.value: b.value for a, b in about.iter_rows(max_col=2)}
    assert (rows["Instituição"], rows["Busca"]) == ("Escola Exemplo Ltda.", "'=cmd()")
    assert rows["Emissão"] == "Emitido em 26/12/2026 às 14:05 por Ana Secretaria"


def test_pdf_deixa_de_fora_a_coluna_de_apoio(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.core.pdf import PdfBuilder

    seen: dict[str, Any] = {}
    original = PdfBuilder.table

    def table(self: Any, header: Any, rows: Any, widths: Any, **extra: Any) -> None:
        seen.update(header=header, rows=rows, **extra)
        original(self, header, rows, widths, **extra)

    monkeypatch.setattr(PdfBuilder, "table", table)
    assert tabular.render(REPORT, "pdf", STAMP).startswith(b"%PDF")
    assert seen["header"] == [["Aluno", "Vencimento", "Valor", "Frequência"]]
    assert seen["rows"] == [
        ["Zoë =1+1", "05/03/2026", "R$ 1.234,50", "87,5%"], ["=HYPERLINK(1)", "—", "R$ 10,00", "—"],
        ["Total", "", "R$ 1.244,50", ""],
    ]  # fmt: skip
    assert (seen["text_columns"], seen["bold_last"]) == ({0}, True)


def test_ata_com_muitas_disciplinas_nao_parte_as_palavras() -> None:
    from reportlab.pdfbase.pdfmetrics import stringWidth

    subjects = 13
    columns = [Column("RA", width=2.7), Column("Aluno", width=5), *[Column("Portuguesa", "number", 1.7)] * subjects]
    columns += [Column("Frequência", "pct", 1.7), Column("Resultado", width=2.8)]
    report = TableReport("Ata", columns, [["1", "Lia", *[Decimal("7")] * subjects, Decimal("90"), "Aprovado"]])
    assert tabular.render(report, "pdf", STAMP).startswith(b"%PDF")
    page = 841.9 - 2 * 1.5 * 28.35  # A4 deitado, menos as margens
    available = page * 1.7 / sum(c.width for c in columns) - 4
    assert stringWidth("Portuguesa", "Helvetica-Bold", 6) <= available


@pytest.mark.parametrize(
    ("value", "kind", "text"),
    [
        (Decimal("8"), "number", "8,0"), (Decimal("7.25"), "number", "7,25"), (Decimal("1234.5"), "number", "1.234,5"),
        ("Parecer", "number", "Parecer"), (3, "int", "3"), (Decimal("0"), "money", "R$ 0,00"), ("", "text", "—"),
    ],
)  # fmt: skip
def test_texto_dos_valores(value: Any, kind: Any, text: str) -> None:
    assert tabular.display(value, kind) == text


def test_limites_e_formato() -> None:
    with pytest.raises(ConflictError) as empty:
        tabular.ensure_exportable(0, "xlsx")
    assert empty.value.code == "report_empty"
    tabular.ensure_exportable(tabular.ROW_LIMITS["pdf"], "pdf")
    with pytest.raises(ConflictError) as pdf:
        tabular.ensure_exportable(tabular.ROW_LIMITS["pdf"] + 1, "pdf")
    assert pdf.value.code == "report_too_large"
    assert "1.500 linhas" in str(pdf.value.detail) and "escolha o Excel" in str(pdf.value.detail)
    with pytest.raises(ConflictError) as xlsx:
        tabular.ensure_exportable(tabular.ROW_LIMITS["xlsx"] + 1, "xlsx")
    assert "Excel" not in str(xlsx.value.detail)
    assert tabular.parse_format(None) == "xlsx"
    with pytest.raises(DomainError):
        tabular.parse_format("csv")
