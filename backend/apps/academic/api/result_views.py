"""API de resultado final, conselho, boletim e histórico (HU-ACA-004, HU-ACA-005, RF-ACA-006 a RF-ACA-010)."""

from __future__ import annotations

import uuid
from collections import Counter
from typing import Any

from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from apps.academic import council, diary, frequency, report_cards, results, transcripts
from apps.academic.api import result_serializers as s
from apps.academic.api.views import (
    NO_STORE,
    OVERRIDE,
    TAG,
    VIEW,
    AcademicView,
    DiaryBaseView,
    _author,
    _scope,
    _section_rows,
    _uuid_param,
    _valid,
)
from apps.academic.models import ClassResult, EnrollmentResult
from apps.access.interfaces import can_access_unit
from apps.audit.interfaces import AuditAction, record
from apps.core.api.pagination import PAGE_PARAMS, paged, paginated_schema
from apps.core.api.request import actor_id
from apps.core.exceptions import NotFoundError, PermissionDeniedError
from apps.curriculum.interfaces import (
    ClassGroupInfo,
    SectionInfo,
    class_group_names,
    class_groups_for,
    sections_of_groups,
)
from apps.documents.interfaces import download_url
from apps.enrollment.interfaces import EnrollmentInfo, class_enrollments, enrollment_info, student_enrollments
from apps.institution.interfaces import active_units, period_names, running_periods, unit_names
from apps.people.interfaces import portal_students, student_info, student_infos

MANAGE = "academic.result.manage"
COUNCIL = "academic.council.manage"
PDF = {(200, "application/pdf"): OpenApiTypes.BINARY}
STAGE_PARAM = OpenApiParameter("stage_id", uuid.UUID, required=False, description="Até esta etapa; padrão: o ano")
Status = ClassResult.Status


def _pdf(data: bytes, name: str) -> HttpResponse:
    response = HttpResponse(data, content_type="application/pdf", headers=NO_STORE)
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response


def _group(request: Request, class_group_id: uuid.UUID, permission: str) -> ClassGroupInfo:
    group = results.get_group(class_group_id)
    if not can_access_unit(request, permission, group.unit_id):
        raise PermissionDeniedError("Você não tem acesso a esta turma.", code="class_group_out_of_scope")
    return group


# --------------------------------------------------------------------------- resultado da turma


class ResultListView(AcademicView):
    """Situação da apuração por turma, nos períodos em andamento."""

    required_permission = VIEW

    @extend_schema(
        tags=TAG, parameters=[OpenApiParameter("unit_id", uuid.UUID, required=False), *PAGE_PARAMS],
        responses={200: paginated_schema("ClassResultPage", s.ClassResultRowSerializer)},
        operation_id="academic_results_list",
    )  # fmt: skip
    def get(self, request: Request) -> Response:
        units = {u for u, _ in active_units() if can_access_unit(request, VIEW, u)}
        if unit_id := _uuid_param(request, "unit_id"):
            units &= {unit_id}
        periods = [p for p in running_periods() if p.unit_id in units]
        groups = [g for p in periods for g in class_groups_for(p.unit_id, p.id)]
        period_name = {p.id: p.name for p in periods}
        return paged(self, request, groups, lambda page: self._rows(page, period_name))

    @staticmethod
    def _rows(groups: list[ClassGroupInfo], period_name: dict[uuid.UUID, str]) -> Any:
        ids = [g.id for g in groups]
        pending = results.pending_by_group(groups, sections_of_groups(ids))
        found = {r.class_group_id: r.status for r in ClassResult.objects.filter(class_group_id__in=ids)}
        students = Counter(e.class_group_id for e in class_enrollments(ids))
        counts: dict[uuid.UUID, Counter[str]] = {}
        outcomes = EnrollmentResult.objects.filter(class_result__class_group_id__in=ids)
        for group_id, value in outcomes.values_list("class_result__class_group_id", "status"):
            counts.setdefault(group_id, Counter())[value] += 1
        unit_name = unit_names({g.unit_id for g in groups})
        rows = [
            {
                "class_group_id": g.id,
                "class_group_name": g.name,
                "level_name": g.level_name,
                "unit_name": unit_name.get(g.unit_id, ""),
                "period_name": period_name.get(g.academic_period_id, ""),
                "status": found.get(g.id, Status.OPEN),
                "pending_total": 0 if found.get(g.id) == Status.PUBLISHED else len(pending[g.id]),
                "students_total": students[g.id],
                "counts": [{"status": k, "total": n} for k, n in sorted(counts.get(g.id, Counter()).items())],
            }
            for g in groups
        ]
        return s.ClassResultRowSerializer(rows, many=True).data


def _council_body(item: ClassResult | None) -> dict[str, Any] | None:
    found = council.get_council(item)
    if found is None:
        return None
    return {
        "held_on": found.held_on, "participants": found.participants, "notes": found.notes,
        "decisions": found.decisions.all(), "has_document": found.document_id is not None,
    }  # fmt: skip


def _result_body(request: Request, group: ClassGroupInfo) -> dict[str, Any]:
    item = ClassResult.objects.filter(class_group_id=group.id).first()
    rows = list(item.students.prefetch_related("subjects__scheme")) if item else []
    infos = student_infos({r.student_id for r in rows})
    can_council = can_access_unit(request, COUNCIL, group.unit_id)
    is_published = item is not None and item.status == Status.PUBLISHED
    minutes = _council_body(item)
    students = [
        {
            "enrollment_id": r.enrollment_id, "student_id": r.student_id,
            "student_name": infos[r.student_id].name if r.student_id in infos else "",
            "registration_number": infos[r.student_id].registration_number if r.student_id in infos else "",
            "status": r.status, "base_status": r.base_status,
            "can_deliberate": results.can_deliberate(r.base_status, group.unit_id),
            "attendance_pct": r.attendance_pct, "min_attendance_pct": r.min_attendance_pct,
            "absent_hours": r.absent_hours,
            "subjects": [
                {
                    "subject_name": x.subject_name, "year_average": x.year_average,
                    "exam_score": x.exam_score if results.is_below_year(x) else None,
                    "final_average": x.final_average, "concept": x.concept, "stages_count": x.stages_count,
                    "status": x.status,
                }
                for x in r.subjects.all()
            ],
        }
        for r in rows
    ]  # fmt: skip
    body = {
        "class_group_id": group.id, "class_group_name": group.name, "level_name": group.level_name,
        "period_name": period_names([group.academic_period_id]).get(group.academic_period_id, ""),
        "status": item.status if item else Status.OPEN,
        "computed_at": item.computed_at if item else None, "published_at": item.published_at if item else None,
        "stages": results.regular_stages(group.academic_period_id),
        "pending": [] if is_published else results.pending(group),
        "students": sorted(students, key=lambda x: str(x["student_name"]).casefold()),
        # O motivo da deliberação pode citar saúde: só para quem registra o conselho.
        "council": minutes if can_council else None, "has_council": minutes is not None,
        "can_manage": can_access_unit(request, MANAGE, group.unit_id), "can_council": can_council,
        "can_reopen": is_published and can_access_unit(request, OVERRIDE, group.unit_id),
    }  # fmt: skip
    return dict(s.ClassResultSerializer(body).data)


class ResultView(AcademicView):
    required_permission = VIEW

    @extend_schema(tags=TAG, responses={200: s.ClassResultSerializer}, operation_id="academic_results_retrieve")
    def get(self, request: Request, class_group_id: uuid.UUID) -> Response:
        return Response(_result_body(request, _group(request, class_group_id, VIEW)), headers=NO_STORE)


class ResultComputeView(AcademicView):
    """Apura o resultado da turma: frequência, nota, recuperação final e conselho (RN-ACA-004)."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=None, responses={200: s.ClassResultSerializer}, operation_id="academic_results_compute"
    )  # fmt: skip
    def post(self, request: Request, class_group_id: uuid.UUID) -> Response:
        group = _group(request, class_group_id, MANAGE)
        results.compute(group.id)
        return Response(_result_body(request, group), headers=NO_STORE)


class ResultPublishView(AcademicView):
    """Publica para as famílias. Depois disso, só a Direção reabre."""

    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=None, responses={200: s.ClassResultSerializer}, operation_id="academic_results_publish"
    )  # fmt: skip
    def post(self, request: Request, class_group_id: uuid.UUID) -> Response:
        group = _group(request, class_group_id, MANAGE)
        results.publish_result(group.id)
        return Response(_result_body(request, group), headers=NO_STORE)


class ResultReopenView(AcademicView):
    required_permission = VIEW

    @extend_schema(
        tags=TAG, request=s.ReopenSerializer, responses={200: s.ClassResultSerializer},
        operation_id="academic_results_reopen",
    )  # fmt: skip
    def post(self, request: Request, class_group_id: uuid.UUID) -> Response:
        group = _group(request, class_group_id, VIEW)
        reason = _valid(s.ReopenSerializer, request)["reason"]
        results.reopen_result(group.id, reason, can_override=can_access_unit(request, OVERRIDE, group.unit_id))
        return Response(_result_body(request, group), headers=NO_STORE)


class CouncilView(AcademicView):
    """Registra o conselho de classe e gera a ata (T-141)."""

    required_permission = COUNCIL

    @extend_schema(
        tags=TAG, request=s.CouncilWriteSerializer, responses={200: s.ClassResultSerializer},
        operation_id="academic_council_update",
    )  # fmt: skip
    def put(self, request: Request, class_group_id: uuid.UUID) -> Response:
        group = _group(request, class_group_id, COUNCIL)
        data = _valid(s.CouncilWriteSerializer, request)
        council.save_council(
            group.id, data["held_on"], data["participants"], data["notes"],
            [council.DecisionInput(**d) for d in data["decisions"]],
        )  # fmt: skip
        return Response(_result_body(request, group), headers=NO_STORE)


class CouncilDocumentView(AcademicView):
    required_permission = COUNCIL

    @extend_schema(tags=TAG, responses={200: s.AcademicDownloadSerializer}, operation_id="academic_council_document")
    def get(self, request: Request, class_group_id: uuid.UUID) -> Response:
        group = _group(request, class_group_id, COUNCIL)
        found = council.get_council(ClassResult.objects.filter(class_group_id=group.id).first())
        if found is None or found.document_id is None:
            raise NotFoundError("A turma ainda não tem ata.", code="council_not_found")
        return Response(s.AcademicDownloadSerializer(download_url(found.document_id)).data, headers=NO_STORE)


# --------------------------------------------------------------------------- recuperação final


def _exam_body(request: Request, section: SectionInfo) -> dict[str, Any]:
    _, author = _scope(request, section.id)
    stage = results.final_stage(section.academic_period_id)
    group_id = section.class_group_id
    found = ClassResult.objects.filter(class_group_id=group_id).first() if group_id else None
    result_status = found.status if found else Status.OPEN
    rows = results.exam_rows(section) if stage else []
    can_edit, needs_reason, locked = False, False, "O período letivo não tem recuperação final."
    if stage and result_status == Status.PUBLISHED:
        locked = "O resultado final já foi publicado."
    elif stage:
        can_edit, needs_reason, locked = diary.stage_condition(section, stage, author)
    infos = student_infos({r.result.student_id for r in rows})
    total = len(results.regular_stages(section.academic_period_id))
    first = rows[0] if rows else None
    body = {
        "section": _section_rows([section])[0], "stage": stage, "result_status": result_status,
        "max_value": results.exam_max(first, total) if first else None,
        "passing_grade": first.scheme.final_recovery_passing_grade if first and first.scheme else None,
        "rows": sorted(
            (
                {
                    "id": r.id, "year_average": r.year_average, "exam_score": r.exam_score,
                    "final_average": r.final_average if r.exam_score is not None else None, "status": r.status,
                    "student_name": infos[r.result.student_id].name,
                    "registration_number": infos[r.result.student_id].registration_number,
                }
                for r in rows if r.result.student_id in infos
            ),
            key=lambda x: str(x["student_name"]).casefold(),
        ),
        "can_edit": can_edit, "needs_reason": needs_reason, "locked_reason": locked,
    }  # fmt: skip
    return dict(s.ExamSheetSerializer(body).data)


class FinalRecoveryView(DiaryBaseView):
    """Notas da recuperação final ou do exame, só de quem ficou abaixo da média do ano (RF-ACA-006)."""

    @extend_schema(tags=TAG, responses={200: s.ExamSheetSerializer}, operation_id="academic_final_recovery_retrieve")
    def get(self, request: Request, section_id: uuid.UUID) -> Response:
        section, _ = _scope(request, section_id)
        return Response(_exam_body(request, section), headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=s.ExamWriteSerializer, responses={200: s.ExamSheetSerializer},
        operation_id="academic_final_recovery_update",
    )  # fmt: skip
    def put(self, request: Request, section_id: uuid.UUID) -> Response:
        section, _ = _scope(request, section_id)
        data = _valid(s.ExamWriteSerializer, request)
        entries = [results.ExamEntry(x["id"], x["value"]) for x in data["scores"]]
        results.save_exams(section, entries, _author(request, section, data["reason"]))
        return Response(_exam_body(request, section), headers=NO_STORE)


# --------------------------------------------------------------------------- boletim


def _audit_reports(cards: list[report_cards.ReportCard]) -> None:
    """Parecer descritivo é dado sensível: a emissão fica na auditoria."""
    for card in cards:
        if any(c.report for line in card.subjects for c in line.stages):
            record(
                AuditAction.VIEW_SENSITIVE, entity_type="enrollment.Enrollment", entity_id=card.enrollment.id,
                unit_id=card.enrollment.unit_id, fields_viewed=["report"],
            )  # fmt: skip


class ClassReportCardsView(AcademicView):
    """Boletins da turma em um PDF, um aluno por página (T-142)."""

    required_permission = MANAGE

    @extend_schema(tags=TAG, parameters=[STAGE_PARAM], responses=PDF, operation_id="academic_class_report_cards")
    def get(self, request: Request, class_group_id: uuid.UUID) -> HttpResponse:
        group = _group(request, class_group_id, MANAGE)
        cards = report_cards.cards(class_enrollments([group.id]))
        data = report_cards.render(cards, _uuid_param(request, "stage_id"))
        _audit_reports(cards)
        return _pdf(data, "boletins.pdf")


class EnrollmentReportCardView(AcademicView):
    required_permission = MANAGE

    @extend_schema(tags=TAG, parameters=[STAGE_PARAM], responses=PDF, operation_id="academic_report_card")
    def get(self, request: Request, enrollment_id: uuid.UUID) -> HttpResponse:
        found = enrollment_info(enrollment_id)
        if found is None or not can_access_unit(request, MANAGE, found.unit_id):
            raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
        cards = report_cards.cards([found])
        data = report_cards.render(cards, _uuid_param(request, "stage_id"))
        _audit_reports(cards)
        return _pdf(data, "boletim.pdf")


def _portal_enrollments(request: Request, student_id: uuid.UUID) -> list[EnrollmentInfo]:
    """Matrículas do aluno para ele e para os responsáveis sem restrição (RN-CAD-005)."""
    if student_id not in {x.student_id for x in portal_students(actor_id(request), timezone.localdate())}:
        raise NotFoundError("Aluno não encontrado.", code="student_not_found")
    return [e for e in student_enrollments([student_id]) if e.class_group_id]


def _portal_card(card: report_cards.ReportCard) -> dict[str, Any]:
    return {
        "enrollment_id": card.enrollment.id, "period_name": card.period_name,
        "class_group_name": card.class_group_name, "stages": card.stages, "has_content": card.has_content,
        "result": card.result.status if card.result else None,
        "attendance_pct": card.result.attendance_pct if card.result else None,
        "subjects": [
            {
                "subject_name": x.name, "stages": x.stages,
                "final": x.final and {
                    "year_average": x.final.year_average, "exam_score": x.exam_score,
                    "final_average": x.final.final_average, "concept": x.final.concept,
                    "absent_hours": x.final.absent_hours, "status": x.final.status,
                },
            }
            for x in card.subjects
        ],
    }  # fmt: skip


class PortalReportCardsView(DiaryBaseView):
    """Notas e faltas das etapas fechadas, da matrícula mais recente à mais antiga (T-403)."""

    @extend_schema(
        tags=TAG, responses={200: s.PortalReportCardSerializer(many=True)}, operation_id="portal_report_cards"
    )  # fmt: skip
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        enrollments = _portal_enrollments(request, student_id)
        by_id = {c.enrollment.id: c for c in report_cards.cards(enrollments)}
        rows = [_portal_card(by_id[e.id]) for e in enrollments]
        return Response(s.PortalReportCardSerializer(rows, many=True).data, headers=NO_STORE)


class PortalAcademicSummaryView(DiaryBaseView):
    """Frequência e última nota do período em andamento, para o início do portal (T-401, RF-POR-002)."""

    @extend_schema(
        tags=TAG, responses={200: s.PortalAcademicSummarySerializer}, operation_id="portal_academic_summary"
    )  # fmt: skip
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        _portal_enrollments(request, student_id)
        found = frequency.student_frequency(student_id)
        current = None
        if found:
            item = found[0]
            e = item.enrollment
            groups = class_group_names([e.class_group_id]) if e.class_group_id else {}
            current = {
                "enrollment_id": e.id,
                "period_name": period_names([e.academic_period_id]).get(e.academic_period_id, ""),
                "class_group_name": groups.get(e.class_group_id, "") if e.class_group_id else "",
                "attendance_pct": item.total.attendance_pct,
                "absent_hours": item.total.absent,
                "limit_hours": item.limit_hours,
                "latest_grade": report_cards.latest_grade(e),
            }
        return Response(s.PortalAcademicSummarySerializer({"current": current}).data, headers=NO_STORE)


class PortalReportCardPdfView(DiaryBaseView):
    @extend_schema(tags=TAG, parameters=[STAGE_PARAM], responses=PDF, operation_id="portal_report_card_pdf")
    def get(self, request: Request, student_id: uuid.UUID, enrollment_id: uuid.UUID) -> HttpResponse:
        found = [e for e in _portal_enrollments(request, student_id) if e.id == enrollment_id]
        if not found:
            raise NotFoundError("Matrícula não encontrada.", code="enrollment_not_found")
        data = report_cards.render(report_cards.cards(found), _uuid_param(request, "stage_id"))
        return _pdf(data, "boletim.pdf")


# --------------------------------------------------------------------------- histórico


def _ensure_student(request: Request, student_id: uuid.UUID) -> None:
    student = student_info(student_id)
    if student is None or not can_access_unit(request, MANAGE, student.unit_id):
        raise NotFoundError("Aluno não encontrado.", code="student_not_found")


def _transcript_body(student_id: uuid.UUID) -> dict[str, Any]:
    data = transcripts.get_transcript(student_id)
    version = data.document.current_version if data.document else None
    body = {
        "student_id": data.student_id, "student_name": data.student_name,
        "registration_number": data.registration_number, "years": data.years,
        "issued_at": version.created_at if version else None, "issues_total": version.version if version else 0,
    }  # fmt: skip
    return dict(s.TranscriptSerializer(body).data)


def _prior_input(data: dict[str, Any]) -> transcripts.PriorStudyInput:
    subjects = [transcripts.SubjectInput(**x) for x in data.pop("subjects")]
    return transcripts.PriorStudyInput(**data, subjects=subjects)


class TranscriptView(AcademicView):
    """Histórico escolar do aluno (T-142, RF-ACA-010)."""

    required_permission = MANAGE

    @extend_schema(tags=TAG, responses={200: s.TranscriptSerializer}, operation_id="academic_transcript_retrieve")
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        _ensure_student(request, student_id)
        return Response(_transcript_body(student_id), headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=None, responses={201: s.AcademicDownloadSerializer}, operation_id="academic_transcript_issue",
        description="Gera o PDF e o arquiva nos documentos do aluno; cada emissão é uma versão.",
    )  # fmt: skip
    def post(self, request: Request, student_id: uuid.UUID) -> Response:
        _ensure_student(request, student_id)
        download = transcripts.issue(student_id)
        return Response(s.AcademicDownloadSerializer(download).data, status=status.HTTP_201_CREATED, headers=NO_STORE)


class PriorStudyCreateView(AcademicView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.PriorStudyWriteSerializer, responses={201: s.TranscriptSerializer},
        operation_id="academic_prior_studies_create",
    )  # fmt: skip
    def post(self, request: Request, student_id: uuid.UUID) -> Response:
        _ensure_student(request, student_id)
        transcripts.save_prior(student_id, _prior_input(_valid(s.PriorStudyWriteSerializer, request)))
        return Response(_transcript_body(student_id), status=status.HTTP_201_CREATED, headers=NO_STORE)


class PriorStudyView(AcademicView):
    required_permission = MANAGE

    @extend_schema(
        tags=TAG, request=s.PriorStudyWriteSerializer, responses={200: s.TranscriptSerializer},
        operation_id="academic_prior_studies_update",
    )  # fmt: skip
    def put(self, request: Request, prior_id: uuid.UUID) -> Response:
        item = transcripts.get_prior(prior_id)
        _ensure_student(request, item.student_id)
        transcripts.save_prior(item.student_id, _prior_input(_valid(s.PriorStudyWriteSerializer, request)), item)
        return Response(_transcript_body(item.student_id), headers=NO_STORE)

    @extend_schema(tags=TAG, responses={204: None}, operation_id="academic_prior_studies_destroy")
    def delete(self, request: Request, prior_id: uuid.UUID) -> Response:
        item = transcripts.get_prior(prior_id)
        _ensure_student(request, item.student_id)
        transcripts.delete_prior(item)
        return Response(status=status.HTTP_204_NO_CONTENT)
