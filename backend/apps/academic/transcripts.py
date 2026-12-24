"""Histórico escolar da educação básica (RF-ACA-010). Débito financeiro nunca impede a emissão (RN-MAT-004)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.academic import pdf
from apps.academic.diary import _invalid
from apps.academic.models import ClassResult, EnrollmentResult, Outcome, PriorStudy
from apps.academic.report_cards import grade_text, number, tenant_id
from apps.audit.interfaces import AuditAction, record
from apps.core.data_classification import DataClass
from apps.core.exceptions import ConflictError, DomainError, NotFoundError
from apps.curriculum.interfaces import class_group_infos
from apps.documents.interfaces import (
    Document,
    Download,
    UploadedFile,
    add_version,
    create_document,
    download_url,
    find_document,
)
from apps.enrollment.interfaces import student_enrollments
from apps.institution.interfaces import period_info, unit_cnpj, unit_names
from apps.people.interfaces import contract_party, student_info
from apps.platform.interfaces import tenant_legal

OWNER, CATEGORY = "people.Student", "academic_transcript"
FIELDS = (
    "year", "level_name", "school_name", "city", "state", "outcome", "total_hours", "attendance_pct", "subjects",
)  # fmt: skip
MIN_YEAR = 1950
SUBJECTS_MAX = 40


@dataclass(frozen=True, slots=True)
class SubjectInput:
    name: str
    grade: str = ""
    hours: Decimal | None = None


@dataclass(frozen=True, slots=True)
class PriorStudyInput:
    year: int
    level_name: str
    school_name: str
    city: str
    state: str
    outcome: str
    total_hours: Decimal | None = None
    attendance_pct: Decimal | None = None
    subjects: list[SubjectInput] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Year:
    """Ano do histórico: cursado aqui (``prior_id`` vazio) ou em outra escola."""

    year: int
    level_name: str
    school_name: str
    place: str
    outcome: str
    is_final: bool
    total_hours: Decimal | None
    attendance_pct: Decimal | None
    subjects: list[SubjectInput]
    prior_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class Transcript:
    student_id: uuid.UUID
    student_name: str
    registration_number: str
    unit_id: uuid.UUID
    years: list[Year]
    document: Document | None


_IN_PROGRESS = {"active": "Cursando", "locked": "Matrícula trancada", "transferred": "Transferido"}


def get_transcript(student_id: uuid.UUID) -> Transcript:
    student = student_info(student_id)
    if student is None:
        raise NotFoundError("Aluno não encontrado.", code="student_not_found")
    years = [_prior_year(p) for p in PriorStudy.objects.filter(student_id=student_id)] + _own_years(student_id)
    years.sort(key=lambda y: (y.year, y.prior_id is None))
    return Transcript(
        student_id, student.name, student.registration_number, student.unit_id, years,
        find_document(OWNER, student_id, CATEGORY),
    )  # fmt: skip


def _prior_year(p: PriorStudy) -> Year:
    subjects = [
        SubjectInput(s["name"], s["grade"], Decimal(s["hours"]) if s["hours"] is not None else None)
        for s in p.subjects
    ]  # fmt: skip
    return Year(
        p.year, p.level_name, p.school_name, f"{p.city}/{p.state}", p.outcome, True, p.total_hours,
        p.attendance_pct, subjects, p.id,
    )  # fmt: skip


def _own_years(student_id: uuid.UUID) -> list[Year]:
    enrollments = [e for e in student_enrollments([student_id]) if e.status != "cancelled" and e.class_group_id]
    groups = class_group_infos({e.class_group_id for e in enrollments})
    units = unit_names({e.unit_id for e in enrollments})
    found = {
        r.enrollment_id: r
        for r in EnrollmentResult.objects.filter(
            enrollment_id__in=[e.id for e in enrollments], class_result__status=ClassResult.Status.PUBLISHED
        ).prefetch_related("subjects")
    }
    out = []
    for e in enrollments:
        period, group, result = period_info(e.academic_period_id), groups.get(e.class_group_id), found.get(e.id)  # type: ignore[arg-type]
        if period is None or group is None:
            continue
        subjects = (
            [
                SubjectInput(
                    x.subject_name,
                    x.concept or (grade_text(x.final_average) if x.final_average is not None else ""),
                    x.workload_hours,
                )
                for x in result.subjects.all()
            ]
            if result
            else []
        )
        out.append(
            Year(
                period.start_date.year, group.level_name, units.get(e.unit_id, ""), "",
                Outcome(result.status).label if result else _IN_PROGRESS.get(e.status, "Sem resultado publicado"),
                result is not None, sum((s.hours or Decimal(0) for s in subjects), Decimal(0)) if result else None,
                result.attendance_pct if result else None, subjects,
            )
        )  # fmt: skip
    return out


# --------------------------------------------------------------------------- estudos anteriores


def _values(data: PriorStudyInput) -> dict[str, Any]:
    values: dict[str, Any] = {f: getattr(data, f) for f in FIELDS}
    for f in ("level_name", "school_name", "city", "outcome"):
        values[f] = values[f].strip()
        if not values[f]:
            raise _invalid(f, "Preencha este campo.")
    values["state"] = data.state.strip().upper()
    if not MIN_YEAR <= data.year <= timezone.localdate().year:
        raise _invalid("year", "Informe um ano válido, até o atual.")
    names = [s.name.strip() for s in data.subjects]
    if not all(names) or len({n.casefold() for n in names}) != len(names):
        raise _invalid("subjects", "Informe o nome de cada disciplina, sem repetir.")
    if len(names) > SUBJECTS_MAX:
        raise _invalid("subjects", f"Use até {SUBJECTS_MAX} disciplinas por ano.")
    values["subjects"] = [
        {"name": n, "grade": s.grade.strip(), "hours": str(s.hours) if s.hours is not None else None}
        for n, s in zip(names, data.subjects, strict=True)
    ]
    return values


def _audit_prior(action: str, item: PriorStudy, changes: dict[str, Any]) -> None:
    record(action, entity_type=PriorStudy._meta.label, entity_id=item.id, changes=changes)


def get_prior(prior_id: uuid.UUID) -> PriorStudy:
    found: PriorStudy | None = PriorStudy.objects.filter(id=prior_id).first()
    if found is None:
        raise NotFoundError("Registro não encontrado.", code="prior_study_not_found")
    return found


@transaction.atomic
def save_prior(student_id: uuid.UUID, data: PriorStudyInput, item: PriorStudy | None = None) -> PriorStudy:
    values = _values(data)
    others = PriorStudy.objects.filter(student_id=student_id, year=data.year, level_name__iexact=values["level_name"])
    if (others.exclude(id=item.id) if item else others).exists():
        raise ConflictError("Este ano e esta série já estão no histórico.", code="prior_study_duplicate")
    action = AuditAction.UPDATE if item else AuditAction.CREATE
    old = {f: str(getattr(item, f)) for f in FIELDS} if item else {}
    item = item or PriorStudy(student_id=student_id)
    for f, v in values.items():
        setattr(item, f, v)
    item.save()
    changes = {f: [old.get(f), str(v)] for f, v in values.items() if old.get(f) != str(v)}
    if changes:
        _audit_prior(action, item, changes)
    return item


@transaction.atomic
def delete_prior(item: PriorStudy) -> None:
    _audit_prior(AuditAction.DELETE, item, {"year": [str(item.year), None], "level_name": [item.level_name, None]})
    item.delete()


# --------------------------------------------------------------------------- emissão


def _pdf_year(y: Year) -> pdf.TranscriptYear:
    return pdf.TranscriptYear(
        str(y.year), y.level_name, y.school_name, y.place or "—", y.outcome,
        f"{number(y.total_hours)} h" if y.total_hours else "—",
        f"{number(y.attendance_pct)}%" if y.attendance_pct is not None else "—",
        {s.name: (s.grade or "—", number(s.hours)) for s in y.subjects},
    )  # fmt: skip


@transaction.atomic
def issue(student_id: uuid.UUID) -> Download:
    """Gera o PDF e o arquiva nos documentos do aluno. Cada emissão é uma versão."""
    data = get_transcript(student_id)
    student = student_info(student_id)
    party = contract_party(student.person_id) if student else None
    if party is None:
        raise DomainError("O cadastro do aluno não está disponível.", code="transcript_data_missing")
    if not any(y.is_final for y in data.years):
        raise ConflictError(
            "Ainda não há ano concluído: publique o resultado ou registre os estudos anteriores.",
            code="transcript_empty",
        )
    legal_name, cnpj = tenant_legal(tenant_id())
    unit = unit_names([data.unit_id]).get(data.unit_id, "")
    content = pdf.transcript(
        institution=[
            ("Instituição", legal_name), ("CNPJ", _cnpj(unit_cnpj(data.unit_id) or cnpj)), ("Unidade", unit),
        ],
        student=[
            # Documento oficial: nome civil.
            ("Aluno", party.full_name), ("RA", data.registration_number),
            ("Nascimento", f"{party.birth_date:%d/%m/%Y}" if party.birth_date else ""),
        ],
        years=[_pdf_year(y) for y in data.years],
        footer=f"RA {data.registration_number} · Emitido em {timezone.localdate():%d/%m/%Y}",
    )  # fmt: skip
    upload = UploadedFile(f"historico-escolar-{data.registration_number}.pdf", content)
    document = data.document
    if document:
        add_version(document.id, upload)
    else:
        document = create_document(
            owner_type=OWNER, owner_id=student_id, category=CATEGORY, title="Histórico escolar", upload=upload,
            data_class=DataClass.PERSONAL,
        )  # fmt: skip
    return download_url(document.id)


def _cnpj(v: str) -> str:
    return f"{v[:2]}.{v[2:5]}.{v[5:8]}/{v[8:12]}-{v[12:]}" if len(v) == 14 else v  # noqa: PLR2004
