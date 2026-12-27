"""Validação e gravação dos saldos em aberto (RF-IMP-003, ADR-0043).

Cada linha é um título. O aluno já precisa estar cadastrado, e quem paga precisa ter vínculo com ele: uma
dívida lançada na pessoa errada expõe a família e não pode depender de aviso.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.utils import timezone

from apps.core.validators import normalize_cpf
from apps.finance.interfaces import OpenBalance, import_balance
from apps.imports.models import ExternalReference
from apps.imports.spreadsheet import Sheet
from apps.imports.validation import CPF_LENGTH, EXTERNAL_ID_MAX, RowResult, parse_date, read_cpf
from apps.institution.interfaces import unit_names
from apps.people.interfaces import (
    StudentInfo,
    financial_guardian_options,
    persons_by_cpf,
    student_infos,
    students_by_person,
    students_by_registration,
)

DESCRIPTION_MAX = 120
MIN_YEAR = 2000
MAX_AHEAD = timedelta(days=730)
OLD = timedelta(days=5 * 365)
MAX_AMOUNT = Decimal("9999999.99")
STUDENT_COLUMNS = ("aluno_id_legado", "aluno_ra", "aluno_cpf")
_BR_MONEY = re.compile(r"(\d+|\d{1,3}(\.\d{3})+)(,\d{1,2})?")
_PLAIN_MONEY = re.compile(r"\d+\.\d{1,2}")


def parse_money(value: str) -> Decimal | None:
    """``1.234,56``, ``1234,56`` ou ``1234.56``. Mais de duas casas, sinal ou texto: ``None``."""
    text = value.removeprefix("R$").strip()
    if _BR_MONEY.fullmatch(text):
        return Decimal(text.replace(".", "").replace(",", "."))
    return Decimal(text) if _PLAIN_MONEY.fullmatch(text) else None


@dataclass
class Lookup:
    by_legacy: dict[str, uuid.UUID]
    by_number: dict[str, uuid.UUID]
    people: dict[str, uuid.UUID]
    by_person: dict[uuid.UUID, uuid.UUID]
    payers: dict[str, uuid.UUID]
    students: dict[uuid.UUID, StudentInfo]
    units: dict[uuid.UUID, str]
    unit_ids: set[uuid.UUID] | None
    imported: set[str]
    today: date
    seen: set[str] = field(default_factory=set)
    options: dict[uuid.UUID, dict[uuid.UUID, tuple[str, bool]]] = field(default_factory=dict)

    def payer_options(self, student_id: uuid.UUID) -> dict[uuid.UUID, tuple[str, bool]]:
        if student_id not in self.options:
            found = financial_guardian_options(student_id, self.today)
            self.options[student_id] = {o.person_id: (o.name, o.is_default) for o in found}
        return self.options[student_id]


def _title_id(row: RowResult, ctx: Lookup) -> str:
    value = row.raw.get("titulo_id_legado", "")
    if not value:
        row.error("titulo_id_legado", "Informe o identificador do título na origem.")
    elif len(value) > EXTERNAL_ID_MAX:
        row.error("titulo_id_legado", "Identificador longo demais.")
    elif value in ctx.seen:
        row.error("titulo_id_legado", "Título repetido na planilha.")
    elif value in ctx.imported:
        row.error("titulo_id_legado", "Título já importado deste sistema de origem.")
    ctx.seen.add(value)
    return value


def find_student(row: RowResult, ctx: Lookup) -> StudentInfo | None:
    """Todos os identificadores preenchidos precisam apontar para o mesmo aluno."""
    filled = [c for c in STUDENT_COLUMNS if row.raw.get(c)]
    if not filled:
        row.error("aluno_id_legado", "Informe o identificador na origem, o RA ou o CPF do aluno.")
        return None
    found: set[uuid.UUID] = set()
    for column in filled:
        value = row.raw[column]
        if column == "aluno_cpf":
            cpf = read_cpf(row, column)
            if cpf is None:
                return None
            person = ctx.people.get(cpf)
            student_id = ctx.by_person.get(person) if person else None
        else:
            student_id = (ctx.by_legacy if column == "aluno_id_legado" else ctx.by_number).get(value)
        if student_id is None:
            row.error(column, "Aluno não encontrado.")
            return None
        found.add(student_id)
    if len(found) > 1:
        row.error(filled[0], "Os identificadores são de alunos diferentes.")
        return None
    student = ctx.students.get(found.pop())
    if student is None or (ctx.unit_ids is not None and student.unit_id not in ctx.unit_ids):
        row.error(filled[0], "Aluno não encontrado.")  # não revela aluno de outra unidade
        return None
    return student


def find_payer(row: RowResult, ctx: Lookup, student: StudentInfo) -> tuple[uuid.UUID, str] | None:
    options = ctx.payer_options(student.id)
    legacy = row.raw.get("responsavel_id_legado", "")
    found: set[uuid.UUID | None] = set()
    if legacy:
        found.add(ctx.payers.get(legacy))
    if row.raw.get("responsavel_cpf"):
        cpf = read_cpf(row, "responsavel_cpf")
        if cpf is None:
            return None
        found.add(ctx.people.get(cpf))
    column = "responsavel_id_legado" if legacy else "responsavel_cpf"
    if not found:
        default = next((p for p, (_, is_default) in options.items() if is_default), None)
        if default is None:
            row.error(column, "O aluno não tem responsável financeiro no cadastro. Informe quem paga.")
            return None
        found.add(default)
    if len(found) > 1:
        row.error(column, "Os identificadores são de pessoas diferentes.")
        return None
    person_id = found.pop()
    if person_id is None or person_id not in options:
        row.error(column, "Quem paga precisa estar cadastrado como responsável do aluno.")
        return None
    return person_id, options[person_id][0]


def _due_date(row: RowResult, ctx: Lookup) -> date | None:
    value = row.raw.get("vencimento", "")
    if not value:
        row.error("vencimento", "Informe o vencimento.")
        return None
    due = parse_date(value)
    if due is None:
        row.error("vencimento", "Data inválida: use DD/MM/AAAA.")
    elif due.year < MIN_YEAR or due > ctx.today + MAX_AHEAD:
        row.error("vencimento", "Vencimento fora do intervalo aceito.")
    elif due < ctx.today - OLD:
        row.warn("vencimento", "Vencido há mais de 5 anos: confira com o Jurídico se ainda pode ser cobrado.")
    return due


def _amount(row: RowResult) -> Decimal | None:
    value = row.raw.get("valor_em_aberto", "")
    if not value:
        row.error("valor_em_aberto", "Informe o valor em aberto.")
        return None
    amount = parse_money(value)
    if amount is None:
        row.error("valor_em_aberto", "Valor inválido: use, por exemplo, 1234,56.")
    elif not 0 < amount <= MAX_AMOUNT:
        row.error("valor_em_aberto", "Valor fora do intervalo aceito.")
    return amount


def _row(line: int, raw: dict[str, str], ctx: Lookup) -> RowResult:
    row = RowResult(line, raw)
    external_id = _title_id(row, ctx)
    student = find_student(row, ctx)
    payer = find_payer(row, ctx, student) if student else None
    description = raw.get("descricao", "")
    if not description:
        row.error("descricao", "Informe a descrição.")
    elif len(description) > DESCRIPTION_MAX:
        row.error("descricao", "Descrição longa demais.")
    due, amount = _due_date(row, ctx), _amount(row)
    row.normalized = {
        "external_id": external_id,
        "student_id": str(student.id) if student else None,
        "student_name": student.name if student else "",
        "unit_id": str(student.unit_id) if student else None,
        "unit_name": ctx.units.get(student.unit_id, "") if student else "",
        "payer_person_id": str(payer[0]) if payer else None,
        "payer_name": payer[1] if payer else "",
        "description": description,
        "due_date": due.isoformat() if due else None,
        "amount": f"{amount:.2f}" if amount is not None and amount <= MAX_AMOUNT else None,
    }
    return row


def load(sheet: Sheet, source_system: str, unit_ids: set[uuid.UUID] | None) -> Lookup:
    """Alunos e responsáveis citados na planilha, lidos de uma vez."""

    def column(name: str) -> set[str]:
        return {raw.get(name, "") for _, raw in sheet.rows} - {""}

    kinds = ExternalReference.EntityType
    refs = ExternalReference.objects.filter(source_system=source_system)

    def legacy(kind: str, ids: set[str]) -> dict[str, uuid.UUID]:
        return dict(refs.filter(entity_type=kind, external_id__in=ids).values_list("external_id", "entity_id"))

    cpfs = {normalize_cpf(v) for v in column("aluno_cpf") | column("responsavel_cpf")}
    people = persons_by_cpf({c.zfill(CPF_LENGTH) for c in cpfs if c.isdigit()})
    by_legacy = legacy(kinds.STUDENT, column("aluno_id_legado"))
    by_number = students_by_registration(column("aluno_ra"))
    by_person = students_by_person(people.values())
    students = student_infos({*by_legacy.values(), *by_number.values(), *by_person.values()})
    return Lookup(
        by_legacy=by_legacy, by_number=by_number, people=people, by_person=by_person,
        payers=legacy(kinds.PERSON, column("responsavel_id_legado")), students=students,
        units=unit_names({s.unit_id for s in students.values()}), unit_ids=unit_ids,
        imported=set(legacy(kinds.RECEIVABLE, column("titulo_id_legado"))), today=timezone.localdate(),
    )  # fmt: skip


def validate(sheet: Sheet, source_system: str, unit_ids: set[uuid.UUID] | None) -> list[RowResult]:
    """Valida todas as linhas. ``unit_ids``: unidades que o ator alcança (``None`` = todas)."""
    ctx = load(sheet, source_system, unit_ids)
    return [_row(line, raw, ctx) for line, raw in sheet.rows]


def save(data: dict[str, Any]) -> uuid.UUID:
    """Grava o título no Financeiro e devolve a parcela criada."""
    return import_balance(
        OpenBalance(
            student_id=uuid.UUID(data["student_id"]), payer_person_id=uuid.UUID(data["payer_person_id"]),
            unit_id=uuid.UUID(data["unit_id"]), description=data["description"],
            due_date=date.fromisoformat(data["due_date"]), amount=Decimal(data["amount"]),
        )
    )  # fmt: skip
