"""Relatórios de inadimplência e de parcelas em Excel e PDF (RF-BI-002, ADR-0045)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import QuerySet
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access.interfaces import common_units
from apps.audit.interfaces import export_report
from apps.core.api.reports import FILE_FORMAT, REPORT_FILE, ReportOptionSerializer
from apps.core.tabular import Column, TableReport, ensure_exportable, parse_format
from apps.finance import calc, delinquency
from apps.finance.api.dunning_views import DELINQUENCY, delinquency_scope
from apps.finance.api.views import DUE, FILTERS, NO_STORE, OVERDUE, REVIEW, TAG, VIEW, FinanceView, _filtered
from apps.finance.models import Installment
from apps.institution.interfaces import active_units, unit_names
from apps.people.interfaces import person_names, student_infos

EXPORT = "finance.report.export"
SEARCH = OpenApiParameter("q", str, description="Aluno, RA ou responsável financeiro")
UNIT = OpenApiParameter("unit", uuid.UUID)
Status = Installment.Status
STATE_LABELS = {
    DUE: "A vencer", OVERDUE: "Vencidas", REVIEW: "A revisar", "paid": "Pagas", "waived": "Isentas",
    "cancelled": "Canceladas",
}  # fmt: skip
DEBTOR_COLUMNS = (
    Column("Responsável financeiro", width=5), Column("Alunos", width=5), Column("Parcelas vencidas", "int", 1.7),
    Column("Maior atraso (dias)", "int", 1.7), Column("Valor vencido", "money", 2.3),
    Column("Para pagar hoje", "money", 2.3), Column("Último lembrete", "date", 2), Column("Envio", width=2.4),
)  # fmt: skip
INSTALLMENT_COLUMNS = (
    Column("Vencimento", "date", 1.9), Column("Aluno", width=4.2), Column("RA", excel_only=True),
    Column("Responsável financeiro", width=4.2), Column("Unidade", excel_only=True), Column("Parcela", width=2.6),
    Column("Competência", "date", excel_only=True), Column("Valor", "money", 2.1), Column("Desconto", "money", 1.9),
    Column("A pagar no prazo", "money", 2.1), Column("Situação", width=1.8), Column("Pago em", "date", 1.9),
    Column("Valor pago", "money", 2.1),
)  # fmt: skip


class FinanceReportOptionsSerializer(serializers.Serializer):  # type: ignore[type-arg]
    units = ReportOptionSerializer(many=True)


def _export_scope(request: Request, qs: QuerySet[Installment], view: str) -> QuerySet[Installment]:
    """Só as unidades em que o ator consulta **e** exporta."""
    units = common_units(request, EXPORT, view)
    return qs if units is None else qs.filter(account__unit_id__in=list(units))


def _head(request: Request, unit_id: str) -> list[tuple[str, str]]:
    found = unit_names([uuid.UUID(unit_id)]) if unit_id else {}
    rows = [("Unidade", next(iter(found.values()), "") if unit_id else "Todas do perfil")]
    if term := request.query_params.get("q", "").strip():
        rows.append(("Busca", term))
    return rows


def _trail(request: Request, *names: str) -> dict[str, Any]:
    """Filtros para a auditoria. O texto da busca costuma ser um nome: registra só que houve busca."""
    values: dict[str, Any] = {n: request.query_params.get(n, "") for n in names}
    if request.query_params.get("q", "").strip():
        values["search"] = "sim"
    return values


class ReportOptionsView(FinanceView):
    """Unidades que o ator pode exportar."""

    required_permission = EXPORT

    @extend_schema(tags=TAG, responses=FinanceReportOptionsSerializer, summary="Unidades dos relatórios")
    def get(self, request: Request) -> Response:
        allowed = common_units(request, EXPORT)
        units = [{"id": u, "name": name} for u, name in active_units() if allowed is None or u in allowed]
        return Response(FinanceReportOptionsSerializer({"units": units}).data, headers=NO_STORE)


class DelinquencyReportView(FinanceView):
    """Os mesmos números da tela Inadimplência (T-151), sem paginação."""

    required_permission = EXPORT

    @extend_schema(
        tags=TAG, parameters=[SEARCH, UNIT, FILE_FORMAT], responses=REPORT_FILE, summary="Exporta a inadimplência"
    )
    def get(self, request: Request) -> HttpResponse:
        fmt = parse_format(request.query_params.get("file_format"))
        today = timezone.localdate()
        found = delinquency.report(_export_scope(request, delinquency_scope(request), DELINQUENCY), today)
        ensure_exportable(len(found.debtors), fmt)
        payers = person_names({d.payer_person_id for d in found.debtors})
        students = student_infos({x for d in found.debtors for x in d.student_ids})
        notices = delinquency.last_notices(d.payer_person_id for d in found.debtors)
        rows: list[list[Any]] = []
        for d in found.debtors:
            last = notices.get(d.payer_person_id)
            rows.append(
                [
                    payers.get(d.payer_person_id),
                    ", ".join(sorted(students[x].name for x in d.student_ids if x in students)), d.installments,
                    d.max_delay, d.amount, d.updated_amount, last.sent_on if last else None,
                    last.get_outcome_display() if last else "Nenhum",
                ]
            )  # fmt: skip
        total = ["Total", None, found.installments, None, found.amount, found.updated_amount, None, None]
        head = [*_head(request, request.query_params.get("unit", "")), ("Posição em", f"{today:%d/%m/%Y}")]
        notes = [
            "“Para pagar hoje” inclui multa e juros até a data da posição.",
            "Documento interno de cobrança: contém dados pessoais e não deve ser repassado a terceiros.",
        ]
        report = TableReport("Inadimplência", DEBTOR_COLUMNS, rows, head, total, notes)
        return export_report(request, report, fmt, entity_type="finance.Installment", filters=_trail(request, "unit"))


def _state(item: Installment, today: date) -> str:
    if item.status == Status.OPEN:
        return "Vencida" if item.due_date < today else "A vencer"
    return str(item.get_status_display())


class InstallmentReportView(FinanceView):
    """Parcelas com os mesmos filtros da lista (T-150)."""

    required_permission = EXPORT

    @extend_schema(
        tags=TAG,
        parameters=[
            SEARCH, UNIT, OpenApiParameter("status", str, enum=FILTERS), OpenApiParameter("due_from", date),
            OpenApiParameter("due_to", date), FILE_FORMAT,
        ],
        responses=REPORT_FILE,
        summary="Exporta as parcelas",
    )  # fmt: skip
    def get(self, request: Request) -> HttpResponse:
        fmt = parse_format(request.query_params.get("file_format"))
        qs = _export_scope(request, _filtered(request), VIEW)
        ensure_exportable(qs.count(), fmt)
        items = list(qs.select_related("account__plan").order_by("due_date", "account_id", "sequence"))
        students = student_infos({x.account.student_id for x in items})
        payers = person_names({x.account.payer_person_id for x in items})
        units = unit_names({x.account.unit_id for x in items})
        today = timezone.localdate()
        rows: list[list[Any]] = []
        for x in items:
            student = students.get(x.account.student_id)
            rows.append(
                [
                    x.due_date, student.name if student else None, student.registration_number if student else None,
                    payers.get(x.account.payer_person_id), units.get(x.account.unit_id),
                    x.label[:1].upper() + x.label[1:], x.competence, x.amount, x.discount_amount, x.net_amount,
                    _state(x, today), x.paid_on, x.paid_amount,
                ]
            )  # fmt: skip
        valid = [x for x in items if x.status not in (Status.CANCELLED, Status.WAIVED)]

        def add(values: list[Decimal]) -> Decimal:
            return sum(values, calc.ZERO)

        total: list[Any] = [
            "Total", None, None, None, None, None, None, add([x.amount for x in valid]),
            add([x.discount_amount for x in valid]), add([x.net_amount for x in valid]), None, None,
            add([x.paid_amount for x in valid if x.paid_amount is not None]),
        ]  # fmt: skip
        report = TableReport(
            "Parcelas por período", INSTALLMENT_COLUMNS, rows, self._filters(request), total,
            ["O total não soma parcelas canceladas nem isentas. Valores sem multa, juros e desconto de pontualidade."],
        )  # fmt: skip
        trail = _trail(request, "unit", "status", "due_from", "due_to")
        return export_report(request, report, fmt, entity_type="finance.Installment", filters=trail)

    def _filters(self, request: Request) -> list[tuple[str, str]]:
        def day(name: str) -> str:
            raw = request.query_params.get(name)
            return f"{date.fromisoformat(raw):%d/%m/%Y}" if raw else ""

        rows = _head(request, request.query_params.get("unit", ""))
        since, until = day("due_from"), day("due_to")
        if since or until:
            rows.append(("Vencimento", " ".join(x for x in (since and f"de {since}", until and f"até {until}") if x)))
        rows.append(("Situação", STATE_LABELS.get(request.query_params.get("status", ""), "Todas")))
        return rows
