"""Leitura e escrita das planilhas de importação (CSV e XLSX; ADR-0031).

Defesas: tamanho máximo do arquivo, limite de linhas lido em fluxo (sem carregar a planilha
inteira), XLSX só pelo modo somente leitura do openpyxl e células exportadas que começam com
``= + - @`` prefixadas com apóstrofo (injeção de fórmula, CWE-1236).
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from apps.core.exceptions import DomainError
from apps.core.tabular import safe_cell
from apps.imports.models import ImportJob


@dataclass(frozen=True)
class Column:
    name: str
    label: str
    required: bool = False
    example: str = ""


GUARDIAN_SLOTS = (1, 2)

STUDENT_COLUMNS: tuple[Column, ...] = (
    Column("aluno_id_legado", "Identificador do aluno no sistema de origem", True, "A-1001"),
    Column("aluno_nome", "Nome civil do aluno", True, "Maria Exemplo Souza"),
    Column("aluno_nome_social", "Nome social do aluno", example=""),
    Column("aluno_data_nascimento", "Data de nascimento (DD/MM/AAAA)", True, "15/03/2015"),
    Column("aluno_cpf", "CPF do aluno", example=""),
    Column("aluno_sexo", "F, M ou vazio", example="F"),
    Column("aluno_email", "E-mail do aluno", example=""),
    Column("aluno_telefone", "Celular do aluno com DDD", example=""),
    Column("aluno_mae", "Nome da mãe", example="Ana Exemplo Souza"),
    Column("aluno_pai", "Nome do pai", example=""),
    Column("unidade_codigo", "Código da unidade no ALVORVIA", True, "CENTRO"),
)


def _guardian_columns(n: int) -> tuple[Column, ...]:
    first = n == 1
    return (
        Column(
            f"responsavel{n}_id_legado", f"Identificador do responsável {n} na origem", example="R-501" if first else ""
        ),
        Column(f"responsavel{n}_nome", f"Nome do responsável {n}", example="Ana Exemplo Souza" if first else ""),
        Column(f"responsavel{n}_cpf", f"CPF do responsável {n}", example=""),
        Column(f"responsavel{n}_email", f"E-mail do responsável {n}", example="ana@exemplo.com" if first else ""),
        Column(
            f"responsavel{n}_telefone", f"Celular do responsável {n} com DDD", example="11987654321" if first else ""
        ),
        Column(
            f"responsavel{n}_parentesco",
            "mae, pai, tutor, avo, irmao, padrasto ou outro",
            example="mae" if first else "",
        ),
        Column(f"responsavel{n}_legal", "Responsável legal? S ou N", example="S" if first else ""),
        Column(f"responsavel{n}_financeiro", "Responsável financeiro? S ou N", example="S" if first else ""),
    )


COLUMNS: tuple[Column, ...] = STUDENT_COLUMNS + tuple(c for n in GUARDIAN_SLOTS for c in _guardian_columns(n))
COLUMN_NAMES = tuple(c.name for c in COLUMNS)
Columns = tuple[Column, ...]

# Um título por linha (RF-IMP-003). O aluno é achado por um dos três identificadores.
BALANCE_COLUMNS: Columns = (
    Column("titulo_id_legado", "Identificador do título no sistema de origem", True, "T-9001"),
    Column("aluno_id_legado", "Identificador do aluno na origem, se ele foi importado de lá", example="A-1001"),
    Column("aluno_ra", "RA do aluno no ALVORVIA", example=""),
    Column("aluno_cpf", "CPF do aluno", example=""),
    Column("responsavel_id_legado", "Identificador de quem paga na origem", example=""),
    Column("responsavel_cpf", "CPF de quem paga; vazio usa o responsável financeiro do aluno", example=""),
    Column("descricao", "O que está sendo cobrado", True, "Mensalidade 05/2026"),
    Column("vencimento", "Vencimento original (DD/MM/AAAA)", True, "10/05/2026"),
    Column("valor_em_aberto", "Quanto falta pagar, em reais", True, "850,00"),
)

# A turma em que o aluno estuda hoje (RF-IMP-006).
ENROLLMENT_COLUMNS: Columns = (
    Column("aluno_id_legado", "Identificador do aluno na origem, se ele foi importado de lá", example="A-1001"),
    Column("aluno_ra", "RA do aluno no ALVORVIA", example=""),
    Column("aluno_cpf", "CPF do aluno", example=""),
    Column("periodo", "Nome do período letivo no ALVORVIA", True, "Ano letivo 2027"),
    Column("turma", "Nome da turma no ALVORVIA", True, "5º A"),
    Column("responsavel_id_legado", "Identificador de quem paga na origem", example=""),
    Column("responsavel_cpf", "CPF de quem paga; vazio usa o responsável financeiro do aluno", example=""),
)

COLUMNS_BY_KIND: dict[str, Columns] = {
    ImportJob.Kind.STUDENTS: COLUMNS,
    ImportJob.Kind.BALANCES: BALANCE_COLUMNS,
    ImportJob.Kind.ENROLLMENTS: ENROLLMENT_COLUMNS,
}

XLSX_MAGIC = b"PK\x03\x04"
MAX_CELL = 300


@dataclass(frozen=True)
class Sheet:
    rows: list[tuple[int, dict[str, str]]]  # (número da linha na planilha, coluna → texto)


def _fail(message: str, code: str) -> DomainError:
    return DomainError(message, code=code, errors={"file": [message]})


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return " ".join(str(value).split())[:MAX_CELL]


def _header(cells: list[Any]) -> list[str]:
    return [_cell(c).lower().replace(" ", "_") for c in cells]


def _records(header: list[str], rows: Iterator[list[Any]], max_rows: int, columns: Columns) -> Sheet:
    missing = [c.name for c in columns if c.required and c.name not in header]
    if missing:
        raise _fail(f"Colunas obrigatórias ausentes: {', '.join(missing)}.", "import_missing_columns")
    names = {c.name for c in columns}
    known = [(i, name) for i, name in enumerate(header) if name in names]
    out: list[tuple[int, dict[str, str]]] = []
    for line, cells in enumerate(rows, start=2):
        values = {name: _cell(cells[i]) if i < len(cells) else "" for i, name in known}
        if not any(values.values()):
            continue
        if len(out) >= max_rows:
            raise _fail(f"A planilha passa de {max_rows} linhas. Divida o arquivo.", "import_too_many_rows")
        out.append((line, values))
    if not out:
        raise _fail("A planilha não tem linhas de dados.", "import_empty")
    return Sheet(out)


def _read_csv(data: bytes, max_rows: int, columns: Columns) -> Sheet:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - cp1252 decodifica quase tudo
        raise _fail("Não foi possível ler o arquivo CSV.", "import_unreadable")
    first = text.split("\n", 1)[0]
    delimiter = ";" if first.count(";") >= first.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    header = next(reader, None)
    if not header:
        raise _fail("A planilha não tem cabeçalho.", "import_empty")
    return _records(_header(list(header)), (list(r) for r in reader), max_rows, columns)


def _read_xlsx(data: bytes, max_rows: int, columns: Columns) -> Sheet:
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (InvalidFileException, KeyError, OSError, ValueError) as exc:
        raise _fail("Não foi possível ler o arquivo XLSX.", "import_unreadable") from exc
    try:
        sheet = workbook.worksheets[0]
        rows = sheet.iter_rows(values_only=True)
        header = next(rows, None)
        if not header:
            raise _fail("A planilha não tem cabeçalho.", "import_empty")
        return _records(_header(list(header)), (list(r) for r in rows), max_rows, columns)
    finally:
        workbook.close()


def read_sheet(file_name: str, data: bytes, *, max_rows: int, columns: Columns = COLUMNS) -> Sheet:
    """Lê CSV (``;`` ou ``,``, UTF-8 ou Windows-1252) ou XLSX (primeira aba)."""
    name = file_name.lower()
    if name.endswith(".xlsx"):
        if not data.startswith(XLSX_MAGIC):
            raise _fail("O arquivo não é um XLSX válido.", "import_unreadable")
        return _read_xlsx(data, max_rows, columns)
    if name.endswith(".csv"):
        return _read_csv(data, max_rows, columns)
    raise _fail("Envie um arquivo .csv ou .xlsx.", "import_file_type")


def build_xlsx(header: list[str], rows: list[list[str]], notes: list[list[str]] | None = None) -> bytes:
    """Gera um XLSX com uma aba de dados e, opcionalmente, uma aba de instruções."""
    workbook = Workbook()
    sheet = workbook.worksheets[0]
    sheet.title = "dados"
    sheet.append(header)
    for row in rows:
        sheet.append([safe_cell(v) for v in row])
    for column in sheet.columns:
        sheet.column_dimensions[column[0].column_letter].width = max(14, min(40, len(str(column[0].value)) + 2))
    if notes:
        info = workbook.create_sheet("instrucoes")
        for note in notes:
            info.append([safe_cell(v) for v in note])
        info.column_dimensions["A"].width = 28
        info.column_dimensions["B"].width = 60
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def build_csv(header: list[str], rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe_cell(v) for v in row])
    return buffer.getvalue().encode("utf-8-sig")


def template(fmt: str, columns: Columns = COLUMNS) -> bytes:
    """Modelo da planilha com uma linha de exemplo fictícia."""
    header = [c.name for c in columns]
    example = [c.example for c in columns]
    if fmt == "csv":
        return build_csv(header, [example])
    notes = [["coluna", "conteúdo"]] + [[c.name, c.label + (" (obrigatória)" if c.required else "")] for c in columns]
    return build_xlsx(header, [example], notes)
