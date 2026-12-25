"""Leitura das planilhas (CSV do Excel brasileiro, XLSX) e neutralização de fórmulas."""

from __future__ import annotations

from datetime import date, datetime

import pytest
from openpyxl import Workbook

from apps.core.exceptions import DomainError
from apps.imports.spreadsheet import build_xlsx, read_sheet, safe_cell, template
from apps.imports.validation import RowResult, parse_date, read_cpf


def _xlsx(rows: list[list[object]]) -> bytes:
    import io

    book = Workbook()
    sheet = book.worksheets[0]
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def test_csv_windows_1252_with_comma_and_blank_lines() -> None:
    text = (
        "Aluno_ID_Legado,aluno_nome,aluno_data_nascimento,unidade_codigo,extra\n"
        "A-1,  João   Ávila ,01/02/2015,SEDE,x\n,,,,\n"
    )
    data = text.encode("cp1252")
    sheet = read_sheet("x.CSV", data, max_rows=10)
    assert sheet.rows == [
        (2, {"aluno_id_legado": "A-1", "aluno_nome": "João Ávila", "aluno_data_nascimento": "01/02/2015",
             "unidade_codigo": "SEDE"}),
    ]  # fmt: skip


def test_xlsx_cells_are_converted_to_text() -> None:
    header = ["aluno_id_legado", "aluno_nome", "aluno_data_nascimento", "unidade_codigo", "aluno_cpf"]
    born = datetime(2015, 2, 10)  # noqa: DTZ001 (o Excel não guarda fuso)
    data = _xlsx([header, [1001, "Lia", born, "SEDE", 1000000028.0], [None] * 5])
    sheet = read_sheet("x.xlsx", data, max_rows=10)
    assert sheet.rows == [
        (2, {"aluno_id_legado": "1001", "aluno_nome": "Lia", "aluno_data_nascimento": "2015-02-10",
             "unidade_codigo": "SEDE", "aluno_cpf": "1000000028"}),
    ]  # fmt: skip
    row = RowResult(2, sheet.rows[0][1])
    assert read_cpf(row, "aluno_cpf") == "01000000028"  # zeros à esquerda restaurados


def test_xlsx_without_header_and_date_formats() -> None:
    with pytest.raises(DomainError) as empty:
        read_sheet("x.xlsx", _xlsx([]), max_rows=10)
    assert empty.value.code == "import_empty"
    assert parse_date("10/02/2015") == date(2015, 2, 10)
    assert parse_date("2015-02-10") == date(2015, 2, 10)
    assert parse_date("10.02.2015") == date(2015, 2, 10)
    assert parse_date("31/02/2015") is None


def test_formula_neutralized_and_templates() -> None:
    assert safe_cell("=1+1") == "'=1+1"
    assert safe_cell("@SUM(A1)") == "'@SUM(A1)"
    assert safe_cell("Maria") == "Maria"
    assert build_xlsx(["a"], [["=x"]]).startswith(b"PK")
    assert template("csv").startswith(b"\xef\xbb\xbfaluno_id_legado;")
    assert template("xlsx").startswith(b"PK")
