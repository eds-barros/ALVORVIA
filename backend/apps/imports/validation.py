"""Validação das linhas na área de staging (RF-IMP-002, HU-IMP-001).

Cada linha recebe ``issues`` (campo, gravidade, mensagem) e uma situação:
- ``invalid``: há erro; a linha não será gravada;
- ``warning``: será gravada, mas há algo a conferir (cadastro reaproveitado, possível duplicidade);
- ``valid``: sem problemas.

As mensagens não repetem o conteúdo da célula: o relatório não espalha dados pessoais.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from django.utils import timezone

from apps.core.validators import is_valid_cpf, normalize_cpf
from apps.imports.models import ExternalReference, ImportRow
from apps.imports.spreadsheet import GUARDIAN_SLOTS, Sheet
from apps.institution.interfaces import unit_ids_by_code
from apps.people.interfaces import (
    has_possible_duplicate,
    is_minor,
    persons_by_cpf,
    student_person_ids,
)

ERROR = "error"
WARNING = "warning"

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_DIGITS = re.compile(r"\D")
CPF_LENGTH = 11
PHONE_MIN, PHONE_MAX = 10, 13
EXTERNAL_ID_MAX = 80
NAME_MAX = 200
MIN_YEAR = 1900

SEXES = {"f": "female", "feminino": "female", "m": "male", "masculino": "male"}
RELATIONSHIPS = {
    "mae": "mother",
    "pai": "father",
    "tutor": "legal_guardian",
    "tutora": "legal_guardian",
    "tutor legal": "legal_guardian",
    "tutor(a) legal": "legal_guardian",
    "avo": "grandparent",
    "avo/avo": "grandparent",
    "irmao": "sibling",
    "irma": "sibling",
    "irma(o)": "sibling",
    "padrasto": "stepparent",
    "madrasta": "stepparent",
    "madrasta/padrasto": "stepparent",
    "outro": "other",
    "outra": "other",
}
YES = {"s", "sim", "x", "1", "true", "verdadeiro"}
NO = {"", "n", "nao", "0", "false", "falso"}


def _plain(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.strip().lower())
    return "".join(c for c in text if not unicodedata.combining(c))


@dataclass
class RowResult:
    row_number: int
    raw: dict[str, str]
    normalized: dict[str, Any] = field(default_factory=dict)
    issues: list[dict[str, str]] = field(default_factory=list)

    def error(self, column: str, message: str) -> None:
        self.issues.append({"field": column, "severity": ERROR, "message": message})

    def warn(self, column: str, message: str) -> None:
        self.issues.append({"field": column, "severity": WARNING, "message": message})

    @property
    def status(self) -> str:
        if any(i["severity"] == ERROR for i in self.issues):
            return ImportRow.Status.INVALID
        return ImportRow.Status.WARNING if self.issues else ImportRow.Status.VALID


@dataclass
class _Context:
    source_system: str
    units: dict[str, uuid.UUID]
    imported_students: set[str]
    known_guardians: set[str]
    cpf_people: dict[str, uuid.UUID]
    cpf_students: set[uuid.UUID]
    today: date
    seen_students: set[str] = field(default_factory=set)
    seen_cpfs: dict[str, str] = field(default_factory=dict)  # CPF → chave de quem usou (aluno ou responsável)


def parse_date(value: str) -> date | None:
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(value, fmt).date()  # noqa: DTZ007 (data sem hora)
        except ValueError:
            continue
    return None


def read_cpf(row: RowResult, column: str) -> str | None:
    value = row.raw.get(column, "")
    if not value:
        return None
    digits = normalize_cpf(value)
    if digits.isdigit() and len(digits) < CPF_LENGTH:
        digits = digits.zfill(CPF_LENGTH)  # Excel remove zeros à esquerda de células numéricas
    if not is_valid_cpf(digits):
        row.error(column, "CPF inválido (dígito verificador).")
        return None
    return digits


def _email(row: RowResult, column: str) -> str:
    value = row.raw.get(column, "").strip().lower()
    if value and not _EMAIL.match(value):
        row.error(column, "E-mail inválido.")
        return ""
    return value


def _phone(row: RowResult, column: str) -> str:
    digits = _DIGITS.sub("", row.raw.get(column, ""))
    if digits and not PHONE_MIN <= len(digits) <= PHONE_MAX:
        row.error(column, "Telefone inválido: informe DDD e número.")
        return ""
    return digits


def _flag(row: RowResult, column: str) -> bool:
    value = _plain(row.raw.get(column, ""))
    if value in YES:
        return True
    if value not in NO:
        row.error(column, "Use S ou N.")
    return False


def _name(row: RowResult, column: str, *, required: bool, label: str) -> str:
    value = row.raw.get(column, "")
    if not value:
        if required:
            row.error(column, f"Informe {label}.")
        return ""
    if len(value) > NAME_MAX:
        row.error(column, "Nome longo demais.")
    return value


def _cpf_owner(row: RowResult, ctx: _Context, column: str, cpf: str | None, owner: str) -> None:
    if not cpf:
        return
    previous = ctx.seen_cpfs.get(cpf)
    if previous is not None and previous != owner:
        row.error(column, "CPF repetido na planilha para outra pessoa.")
    ctx.seen_cpfs.setdefault(cpf, owner)


def _student_id(row: RowResult, ctx: _Context) -> str:
    external_id = row.raw.get("aluno_id_legado", "")
    if not external_id:
        row.error("aluno_id_legado", "Informe o identificador do aluno na origem.")
    elif len(external_id) > EXTERNAL_ID_MAX:
        row.error("aluno_id_legado", "Identificador longo demais.")
    elif external_id in ctx.seen_students:
        row.error("aluno_id_legado", "Aluno repetido na planilha.")
    elif external_id in ctx.imported_students:
        row.error("aluno_id_legado", "Aluno já importado deste sistema de origem.")
    ctx.seen_students.add(external_id)
    return external_id


def _birth(row: RowResult, ctx: _Context) -> date | None:
    value = row.raw.get("aluno_data_nascimento", "")
    if not value:
        row.error("aluno_data_nascimento", "Informe a data de nascimento.")
        return None
    birth = parse_date(value)
    if birth is None:
        row.error("aluno_data_nascimento", "Data inválida: use DD/MM/AAAA.")
    elif birth > ctx.today or birth.year < MIN_YEAR:
        row.error("aluno_data_nascimento", "Data de nascimento fora do intervalo aceito.")
        return None
    return birth


def _student(row: RowResult, ctx: _Context) -> dict[str, Any]:
    external_id = _student_id(row, ctx)
    name = _name(row, "aluno_nome", required=True, label="o nome do aluno")
    birth = _birth(row, ctx)

    cpf = read_cpf(row, "aluno_cpf")
    _cpf_owner(row, ctx, "aluno_cpf", cpf, f"aluno:{external_id}")
    existing_person = ctx.cpf_people.get(cpf) if cpf else None
    if existing_person and existing_person in ctx.cpf_students:
        row.error("aluno_cpf", "Já existe aluno com este CPF.")
    elif existing_person:
        row.warn("aluno_cpf", "Pessoa já cadastrada com este CPF; o cadastro será reaproveitado.")

    sex_raw = _plain(row.raw.get("aluno_sexo", ""))
    sex = SEXES.get(sex_raw, "not_informed")
    if sex_raw and sex_raw not in SEXES:
        row.error("aluno_sexo", "Use F, M ou deixe vazio.")

    code = row.raw.get("unidade_codigo", "").upper()
    unit_id = ctx.units.get(code)
    if not code:
        row.error("unidade_codigo", "Informe o código da unidade.")
    elif unit_id is None:
        row.error("unidade_codigo", "Unidade não encontrada ou inativa.")

    mother = _name(row, "aluno_mae", required=False, label="")
    if name and birth and not cpf and has_possible_duplicate(name, birth, mother):
        row.warn("aluno_nome", "Possível duplicidade: já há cadastro com o mesmo nome, nascimento e mãe.")

    return {
        "external_id": external_id,
        "full_name": name,
        "social_name": _name(row, "aluno_nome_social", required=False, label=""),
        "birth_date": birth.isoformat() if birth else None,
        "cpf": cpf,
        "sex": sex,
        "email": _email(row, "aluno_email"),
        "phone": _phone(row, "aluno_telefone"),
        "mother_name": mother,
        "father_name": _name(row, "aluno_pai", required=False, label=""),
        "unit_id": str(unit_id) if unit_id else None,
        "existing_person_id": str(existing_person) if existing_person else None,
    }


def _guardian(row: RowResult, ctx: _Context, n: int) -> dict[str, Any] | None:
    prefix = f"responsavel{n}_"
    if not any(v for k, v in row.raw.items() if k.startswith(prefix)):
        return None
    name = _name(row, prefix + "nome", required=True, label=f"o nome do responsável {n}")
    external_id = row.raw.get(prefix + "id_legado", "")
    if len(external_id) > EXTERNAL_ID_MAX:
        row.error(prefix + "id_legado", "Identificador longo demais.")
    cpf = read_cpf(row, prefix + "cpf")
    if not external_id and not cpf and not row.raw.get(prefix + "cpf"):
        row.error(prefix + "id_legado", "Informe o identificador na origem ou o CPF do responsável.")
    key = f"id:{external_id}" if external_id else f"cpf:{cpf}"
    _cpf_owner(row, ctx, prefix + "cpf", cpf, f"resp:{key}")
    relationship_raw = _plain(row.raw.get(prefix + "parentesco", ""))
    relationship = RELATIONSHIPS.get(relationship_raw)
    if not relationship_raw:
        row.error(prefix + "parentesco", "Informe o parentesco.")
    elif relationship is None:
        row.error(prefix + "parentesco", "Parentesco não reconhecido.")
    existing_person = ctx.cpf_people.get(cpf) if cpf else None
    if external_id and external_id in ctx.known_guardians:
        row.warn(prefix + "id_legado", "Responsável já importado deste sistema; o cadastro será reaproveitado.")
    elif existing_person:
        row.warn(prefix + "cpf", "Responsável já cadastrado com este CPF; o cadastro será reaproveitado.")
    return {
        "slot": n,
        "key": key,
        "external_id": external_id,
        "full_name": name,
        "cpf": cpf,
        "email": _email(row, prefix + "email"),
        "phone": _phone(row, prefix + "telefone"),
        "relationship": relationship,
        "legal": _flag(row, prefix + "legal"),
        "financial": _flag(row, prefix + "financeiro"),
    }


def _row(line: int, raw: dict[str, str], ctx: _Context) -> RowResult:
    row = RowResult(line, raw)
    student = _student(row, ctx)
    guardians = [g for n in GUARDIAN_SLOTS if (g := _guardian(row, ctx, n)) is not None]
    keys = [g["key"] for g in guardians]
    if len(keys) != len(set(keys)):
        row.error("responsavel2_id_legado", "O mesmo responsável aparece duas vezes na linha.")
    if student["cpf"] and any(g["cpf"] == student["cpf"] for g in guardians):
        row.error("aluno_cpf", "O aluno não pode ser o próprio responsável na planilha.")
    birth = date.fromisoformat(student["birth_date"]) if student["birth_date"] else None
    if birth and is_minor(birth, ctx.today) and not any(g["legal"] for g in guardians):
        row.error("responsavel1_legal", "Aluno menor sem responsável legal.")
    row.normalized = {"student": student, "guardians": guardians}
    return row


def validate(sheet: Sheet, source_system: str) -> list[RowResult]:
    """Valida todas as linhas. Consulta o banco em bloco (CPFs, unidades e origens já importadas)."""
    student_ids = {raw.get("aluno_id_legado", "") for _, raw in sheet.rows} - {""}
    guardian_ids = {raw.get(f"responsavel{n}_id_legado", "") for _, raw in sheet.rows for n in GUARDIAN_SLOTS} - {""}
    refs = ExternalReference.objects.filter(source_system=source_system)
    cpfs = set()
    for _, raw in sheet.rows:
        for column in ["aluno_cpf"] + [f"responsavel{n}_cpf" for n in GUARDIAN_SLOTS]:
            digits = normalize_cpf(raw.get(column, ""))
            if digits.isdigit():
                cpfs.add(digits.zfill(CPF_LENGTH))
    cpf_people = persons_by_cpf(cpfs)
    ctx = _Context(
        source_system=source_system,
        units=unit_ids_by_code(),
        imported_students=set(
            refs.filter(entity_type=ExternalReference.EntityType.STUDENT, external_id__in=student_ids).values_list(
                "external_id", flat=True
            )
        ),
        known_guardians=set(
            refs.filter(entity_type=ExternalReference.EntityType.PERSON, external_id__in=guardian_ids).values_list(
                "external_id", flat=True
            )
        ),
        cpf_people=cpf_people,
        cpf_students=student_person_ids(cpf_people.values()),
        today=timezone.localdate(),
    )
    return [_row(line, raw, ctx) for line, raw in sheet.rows]
