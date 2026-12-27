"""Conferência da migração (RF-IMP-007): o que saiu do sistema anterior chegou inteiro?

Compara os totais informados pela escola com o que foi gravado e lista as linhas rejeitadas que ninguém
corrigiu nem explicou. A saída traz contagens, números de linha e motivos, nunca nomes ou documentos.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from apps.enrollment.interfaces import existing_enrollments
from apps.finance.interfaces import imported_amounts
from apps.imports.balances import parse_money
from apps.imports.models import ImportJob, ImportRow
from apps.people.interfaces import student_infos

Kind = ImportJob.Kind
ZERO = Decimal(0)
#: Colunas que identificam a mesma linha em envios diferentes.
KEYS: dict[str, tuple[str, ...]] = {
    Kind.STUDENTS: ("aluno_id_legado",),
    Kind.BALANCES: ("titulo_id_legado",),
    Kind.ENROLLMENTS: ("aluno_id_legado", "aluno_ra", "aluno_cpf", "periodo"),
}
RESULT_KEYS: dict[str, str] = {
    Kind.STUDENTS: "student_id",
    Kind.BALANCES: "installment_id",
    Kind.ENROLLMENTS: "enrollment_id",
}
OPEN = (ImportJob.Status.VALIDATED, ImportJob.Status.IMPORTING)


@dataclass(frozen=True)
class Expected:
    """Totais do sistema anterior. ``None``: não informado, então não é conferido."""

    counts: Mapping[str, int | None]
    amount: Decimal | None = None


@dataclass(frozen=True)
class Rejection:
    ref: str
    kind: str
    reasons: str
    amount: Decimal = ZERO
    explanation: str = ""


@dataclass
class Report:
    imported: dict[str, int] = field(default_factory=dict)
    amount: Decimal = ZERO
    rejections: list[Rejection] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def job_ref(job_id: uuid.UUID) -> str:
    """Final do identificador do lote; o começo é parecido entre lotes do mesmo minuto."""
    return job_id.hex[-8:]


def _key(row: ImportRow, kind: str) -> str:
    values = [str(row.raw.get(c, "")).strip() for c in KEYS[kind]]
    return "|".join(values).casefold() if any(values) else ""


def _pending(rows: list[ImportRow], kind: str) -> list[ImportRow]:
    """Linhas não gravadas em nenhum envio. De cada registro reenviado, só a última tentativa conta."""
    done = {_key(r, kind) for r in rows if r.status == ImportRow.Status.IMPORTED} - {""}
    latest: dict[str, ImportRow] = {}
    for row in rows:
        key = _key(row, kind) or f"{row.job_id}:{row.row_number}"
        if row.status in (ImportRow.Status.INVALID, ImportRow.Status.FAILED) and key not in done:
            latest[key] = row
    return list(latest.values())


def _reasons(row: ImportRow) -> str:
    errors = [i for i in row.issues if i.get("severity") == "error"]
    return "; ".join(f"{i.get('field') or 'linha'}: {i.get('message', '')}" for i in errors)


def _existing(kind: str, ids: set[uuid.UUID], report: Report) -> set[uuid.UUID]:
    if kind == Kind.BALANCES:
        amounts = imported_amounts(ids)
        report.amount = sum(amounts.values(), ZERO)
        return set(amounts)
    if kind == Kind.ENROLLMENTS:
        return existing_enrollments(ids)
    students = student_infos(ids)
    incomplete = sum(not s.is_complete for s in students.values())
    if incomplete:
        report.notes.append(f"{incomplete} aluno(s) importado(s) com cadastro incompleto: não podem ser matriculados.")
    return set(students)


def _check_jobs(label: str, jobs: list[ImportJob], report: Report) -> None:
    for job in jobs:
        ref = job_ref(job.id)
        if job.status in OPEN:
            report.problems.append(f"{label}: o lote {ref} ainda não terminou ({job.get_status_display()}).")
        elif job.status == ImportJob.Status.FAILED:
            report.notes.append(f"{label}: o lote {ref} foi interrompido. Confira se o arquivo foi reenviado.")
        if job.purged_at and job.invalid_rows + job.failed_rows:
            report.problems.append(
                f"{label}: o conteúdo do lote {ref} já foi apagado; as rejeições não têm conferência."
            )


def _check_kind(kind: str, jobs: list[ImportJob], report: Report, explained: Mapping[str, str]) -> int:
    """Confere um tipo de lote e devolve quantas linhas ficaram de fora com explicação."""
    label = str(Kind(kind).label)
    _check_jobs(label, jobs, report)
    kept = [j.id for j in jobs if not j.purged_at]
    rows = list(ImportRow.objects.filter(job_id__in=kept).order_by("job__created_at", "row_number"))
    results = ImportRow.objects.filter(job__in=jobs, status=ImportRow.Status.IMPORTED).values_list("result", flat=True)
    ids = {uuid.UUID(r[RESULT_KEYS[kind]]) for r in results}
    found = _existing(kind, ids, report)
    report.imported[kind] = len(found)
    if len(found) != len(ids):
        report.problems.append(f"{label}: {len(ids) - len(found)} registro(s) importado(s) não existem mais.")
    accepted = 0
    for row in _pending(rows, kind):
        ref = f"{job_ref(row.job_id)}:{row.row_number}"
        value = parse_money(str(row.raw.get("valor_em_aberto", ""))) or ZERO
        report.rejections.append(Rejection(ref, kind, _reasons(row), value, explained.get(ref, "")))
        if ref in explained:
            accepted += 1
        else:
            report.problems.append(f"{label}: linha {ref} rejeitada, sem correção nem explicação.")
    return accepted


def reconcile(source_system: str, expected: Expected, explained: Mapping[str, str]) -> Report:
    """Confere todos os lotes do sistema de origem no schema atual. Só lê."""
    source = " ".join(source_system.split())
    report = Report()
    jobs = list(ImportJob.objects.filter(source_system=source).exclude(status=ImportJob.Status.CANCELLED))
    if not jobs:
        report.problems.append("Nenhum lote deste sistema de origem. Confira o nome.")
    for kind in KEYS:
        accepted = _check_kind(kind, [j for j in jobs if j.kind == kind], report, explained)
        total, reached = expected.counts.get(kind), report.imported[kind] + accepted
        if total is not None and total != reached:
            report.problems.append(f"{Kind(kind).label}: o sistema anterior tem {total}; aqui, a conta dá {reached}.")
    reached_amount = report.amount + sum((r.amount for r in report.rejections if r.explanation), ZERO)
    if expected.amount is not None and expected.amount != reached_amount:
        report.problems.append(
            f"Valor em aberto: o sistema anterior tem {expected.amount}; aqui, a conta dá {reached_amount}."
        )
    unknown = set(explained) - {r.ref for r in report.rejections}
    if unknown:
        report.problems.append(f"Explicação para linha que não está pendente: {', '.join(sorted(unknown))}.")
    return report
