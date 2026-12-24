"""API das cobranças: emissão, conferência, configuração do gateway, webhook e portal (HU-FIN-002, 003; HU-POR-002)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

import segno
from django.db.models import QuerySet
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.interfaces import ModuleEnabled, can_access_unit, scope_queryset
from apps.core.api.request import actor_id
from apps.core.exceptions import AuthenticationFailedError, NotFoundError
from apps.core.models import IntegrationConfig
from apps.finance import calc, charges, payments, settlement
from apps.finance.adapters import registry
from apps.finance.adapters.gateway import GatewayError, WebhookInvalidError
from apps.finance.api import serializers as s
from apps.finance.api.views import (
    NO_STORE,
    RECEIVE,
    TAG,
    FinanceView,
    _check_installment,
    _installment_response,
    _valid,
)
from apps.finance.models import Charge, Installment
from apps.finance.plans import late_terms
from apps.institution.interfaces import period_names, unit_names
from apps.people.interfaces import person_for_user, person_names, portal_students, student_infos

GATEWAY = "finance.gateway.manage"
ATTENTION_LIMIT = 200
Status = Installment.Status


class ChargeCreateView(FinanceView):
    required_permission = RECEIVE

    @extend_schema(tags=TAG, request=None, responses=s.InstallmentSerializer, summary="Emite boleto e PIX da parcela")
    def post(self, request: Request, installment_id: uuid.UUID) -> Response:
        _check_installment(request, installment_id, RECEIVE)
        return _installment_response(request, charges.request_charge(installment_id).installment)


def _attention_rows(items: Iterable[Charge]) -> list[dict[str, Any]]:
    items = list(items)
    accounts = [c.installment.account for c in items]
    students = student_infos({a.student_id for a in accounts})
    payers = person_names({a.payer_person_id for a in accounts})
    units = unit_names({a.unit_id for a in accounts})
    rows = []
    for c in items:
        item, account = c.installment, c.installment.account
        student = students.get(account.student_id)
        expected = None
        if c.received_on and item.status == Status.OPEN:
            expected = payments.quote_for(item, c.received_on).total
        rows.append(
            {f: getattr(c, f) for f in ("id", "status", "review_reason", "received_on", "received_amount")}
            | {
                "error": c.last_error,
                "enrollment_id": account.enrollment_id,
                "installment_id": item.id,
                "student_name": student.name if student else "",
                "payer_name": payers.get(account.payer_person_id, ""),
                "unit_name": units.get(account.unit_id, ""),
                "sequence": item.sequence,
                "due_date": item.due_date,
                "installment_status": item.status,
                "expected_amount": expected,
                # Mesma regra de ``settlement.resolve``: sem baixa parcial nem de parcela fechada.
                "can_accept": c.review_reason == Charge.ReviewReason.REFUNDED
                or (item.status == Status.OPEN and c.received_amount is not None and c.received_on is not None
                    and c.received_amount >= _minimum(item, c)),
            }
        )  # fmt: skip
    return rows


def _minimum(item: Installment, charge: Charge) -> Any:
    assert charge.received_on is not None  # noqa: S101
    due = payments.quote_for(item, charge.received_on)
    return due.net - due.punctuality


class ChargeAttentionView(FinanceView):
    """Pagamentos a conferir e cobranças que não puderam ser emitidas."""

    required_permission = RECEIVE

    @extend_schema(tags=TAG, responses=s.ChargeAttentionSerializer(many=True), summary="Cobranças que pedem ação")
    def get(self, request: Request) -> Response:
        qs: QuerySet[Charge] = scope_queryset(
            request,
            Charge.objects.filter(status__in=[Charge.Status.REVIEW, Charge.Status.FAILED]),
            RECEIVE,
            unit_field="installment__account__unit_id",
        )
        rows = _attention_rows(qs.select_related("installment__account__plan")[:ATTENTION_LIMIT])
        rows.sort(key=lambda r: r["status"] != Charge.Status.REVIEW)
        return Response(s.ChargeAttentionSerializer(rows, many=True).data, headers=NO_STORE)


def _check_charge(request: Request, charge_id: uuid.UUID) -> Charge:
    charge = Charge.objects.select_related("installment__account").filter(id=charge_id).first()
    if charge is None or not can_access_unit(request, RECEIVE, charge.installment.account.unit_id):
        raise NotFoundError("Cobrança não encontrada.", code="charge_not_found")
    return charge


class ChargeResolutionView(FinanceView):
    required_permission = RECEIVE

    @extend_schema(
        tags=TAG, request=s.ChargeResolutionSerializer, responses=s.InstallmentSerializer,
        summary="Resolve o pagamento a conferir",
    )  # fmt: skip
    def post(self, request: Request, charge_id: uuid.UUID) -> Response:
        data = _valid(s.ChargeResolutionSerializer, request)
        _check_charge(request, charge_id)
        charge = settlement.resolve(charge_id, actor_id=actor_id(request), **data)
        return _installment_response(request, charge.installment)


class ChargeSimulateView(FinanceView):
    """Paga a cobrança no gateway falso. Só existe em desenvolvimento e testes."""

    required_permission = RECEIVE

    @extend_schema(
        tags=TAG, request=s.ChargeSimulateSerializer, responses=s.InstallmentSerializer,
        summary="Simula o pagamento (só demonstração)",
    )  # fmt: skip
    def post(self, request: Request, charge_id: uuid.UUID) -> Response:
        data = _valid(s.ChargeSimulateSerializer, request)
        charge = _check_charge(request, charge_id)
        if charge.provider != registry.FAKE or registry.FAKE not in registry.providers():
            raise NotFoundError("Recurso não encontrado.")
        settlement.simulate_payment(charge_id, data.get("amount"))
        return _installment_response(request, charge.installment)


# ------------------------------------------------------------------------------------ configuração


def _gateway_body(config: IntegrationConfig | None, secret: str = "") -> dict[str, Any]:
    from django.conf import settings

    return {
        "provider": config.provider if config else "",
        "is_sandbox": config.is_sandbox if config else True,
        "webhook_path": f"/api/v1/webhooks/payments/{config.provider}/{config.webhook_token}/" if config else "",
        "webhook_secret": secret,
        "providers": registry.providers(),
        "production_allowed": settings.PAYMENT_ALLOW_PRODUCTION,
    }


class GatewayView(FinanceView):
    """A chave de API entra e nunca volta (RN-FIN-010)."""

    required_permission = GATEWAY

    @extend_schema(tags=TAG, responses=s.GatewaySerializer, summary="Gateway de pagamento da escola")
    def get(self, request: Request) -> Response:
        return Response(s.GatewaySerializer(_gateway_body(registry.active_config())).data, headers=NO_STORE)

    @extend_schema(
        tags=TAG, request=s.GatewayInputSerializer, responses=s.GatewaySerializer, summary="Configura o gateway"
    )  # fmt: skip
    def put(self, request: Request) -> Response:
        saved = registry.save_gateway(actor_id=actor_id(request), **_valid(s.GatewayInputSerializer, request))
        return Response(s.GatewaySerializer(_gateway_body(saved.config, saved.webhook_secret)).data, headers=NO_STORE)


class PaymentWebhookView(APIView):
    """Aviso do gateway: autentica, agenda a consulta e responde na hora.

    Responde 200 mesmo para cobrança desconhecida: a conta da escola pode ter cobranças feitas fora do
    ALVORVIA, e o Asaas suspende a fila de avisos depois de 15 respostas diferentes de 200.
    """

    authentication_classes = []
    permission_classes = []

    @extend_schema(
        tags=["webhooks"], request=OpenApiTypes.OBJECT, responses={200: None, 401: None, 404: None}, auth=[],
        operation_id="payment_webhook",
    )  # fmt: skip
    def post(self, request: Request, provider: str, token: str) -> Response:
        # Sem exigir a integração ativa: boletos já emitidos continuam pagáveis depois da troca de gateway.
        known = IntegrationConfig.objects.filter(kind=registry.KIND, provider=provider, webhook_token=token).exists()
        if not known or provider not in registry.providers():
            raise NotFoundError("Recurso não encontrado.")
        try:
            settlement.receive_webhook(provider, request._request.body, request.headers)
        except (WebhookInvalidError, GatewayError):
            raise AuthenticationFailedError("Autenticação do aviso inválida.", code="webhook_invalid") from None
        return Response(status=status.HTTP_200_OK)


# ------------------------------------------------------------------------------------------ portal


class PortalFinanceView(APIView):
    """Não há permissão de perfil: só quem paga a matrícula, e acompanha o aluno, vê as parcelas (HU-POR-002)."""

    permission_classes = [IsAuthenticated, ModuleEnabled]
    required_module = "finance"


def _portal_items(request: Request) -> QuerySet[Installment]:
    user_id = actor_id(request)
    payer_id = person_for_user(user_id)
    if payer_id is None:
        return Installment.objects.none()
    students = [st.student_id for st in portal_students(user_id, timezone.localdate())]
    return Installment.objects.filter(
        account__payer_person_id=payer_id, account__student_id__in=students
    ).select_related("account__plan")


def _portal_rows(items: Iterable[Installment]) -> list[dict[str, Any]]:
    items = list(items)
    today = timezone.localdate()
    has_gateway = registry.active_config() is not None
    live = {
        c.installment_id: c
        for c in Charge.objects.filter(installment__in=items, status__in=[*Charge.CURRENT, Charge.Status.REVIEW])
    }
    infos = _periods(items)
    rows = []
    for x in items:
        charge = live.get(x.id)
        is_open = x.status == Status.OPEN
        due = payments.quote_for(x, today) if is_open else None
        is_payable = charge is not None and charge.status == Charge.Status.ISSUED
        if charge is not None and charge.is_day_only and charge.due_date < today:
            is_payable = False
        rules = late_terms(x.account.plan)
        rows.append(
            {
                "id": x.id,
                "student_id": x.account.student_id,
                "period_name": infos.get(x.account.enrollment_id, ""),
                "sequence": x.sequence,
                "installments_count": x.account.plan.installments_count,
                "competence": x.competence,
                "due_date": x.due_date,
                "net_amount": x.net_amount,
                "punctuality_amount": due.punctuality if due else calc.ZERO,
                "charges_amount": due.fee + due.interest if due else calc.ZERO,
                "due_today": due.total if due else None,
                "late_fee_pct": rules.fee_pct,
                "late_interest_pct": rules.interest_pct,
                "status": x.status,
                "is_overdue": is_open and x.due_date < today,
                "paid_on": x.paid_on,
                "paid_amount": x.paid_amount,
                "charge_state": _charge_state(charge, is_open=is_open, is_payable=is_payable, has_gateway=has_gateway),
                "charge_error": charge.last_error if charge and charge.status == Charge.Status.FAILED else "",
                "pix_payload": charge.pix_payload if charge and is_payable else "",
                "digitable_line": charge.digitable_line if charge and is_payable else "",
                "bank_slip_url": charge.bank_slip_url if charge and is_payable else "",
                "is_day_only": bool(charge and is_payable and charge.is_day_only),
            }
        )
    return rows


def _charge_state(charge: Charge | None, *, is_open: bool, is_payable: bool, has_gateway: bool) -> str:
    if not is_open:
        return "none"
    if charge is not None and charge.status == Charge.Status.REVIEW:
        return "review"
    if is_payable:
        return "ready"
    if charge is not None and charge.status == Charge.Status.QUEUED:
        return "queued"
    if not has_gateway:
        return "unavailable"
    return "failed" if charge is not None and charge.status == Charge.Status.FAILED else "available"


def _periods(items: list[Installment]) -> dict[uuid.UUID, str]:
    names = period_names({x.account.plan.academic_period_id for x in items})
    return {x.account.enrollment_id: names.get(x.account.plan.academic_period_id, "") for x in items}


class PortalInstallmentListView(PortalFinanceView):
    @extend_schema(
        tags=TAG, responses=s.PortalInstallmentSerializer(many=True), summary="Parcelas do aluno, para quem paga"
    )  # fmt: skip
    def get(self, request: Request, student_id: uuid.UUID) -> Response:
        items = _portal_items(request).filter(account__student_id=student_id).exclude(status=Status.CANCELLED)
        rows = _portal_rows(items.order_by("due_date", "sequence"))
        return Response(s.PortalInstallmentSerializer(rows, many=True).data, headers=NO_STORE)


def _portal_item(request: Request, installment_id: uuid.UUID) -> Installment:
    item = _portal_items(request).filter(id=installment_id).exclude(status=Status.CANCELLED).first()
    if item is None:
        raise NotFoundError("Parcela não encontrada.", code="installment_not_found")
    return item


def _portal_detail(request: Request, installment_id: uuid.UUID) -> Response:
    row = _portal_rows([_portal_item(request, installment_id)])[0]
    payload = row["pix_payload"]
    # Fundo branco nos dois temas: o leitor do banco precisa do contraste.
    row["pix_qr"] = (
        segno.make(payload, error="m").svg_data_uri(scale=4, dark="#111827", light="#ffffff") if payload else ""
    )
    return Response(s.PortalInstallmentDetailSerializer(row).data, headers=NO_STORE)


class PortalInstallmentView(PortalFinanceView):
    @extend_schema(tags=TAG, responses=s.PortalInstallmentDetailSerializer, summary="Parcela com PIX e boleto")
    def get(self, request: Request, installment_id: uuid.UUID) -> Response:
        return _portal_detail(request, installment_id)


class PortalChargeView(PortalFinanceView):
    @extend_schema(
        tags=TAG, request=None, responses=s.PortalInstallmentDetailSerializer, summary="Gera o PIX e o boleto"
    )  # fmt: skip
    def post(self, request: Request, installment_id: uuid.UUID) -> Response:
        _portal_item(request, installment_id)
        charges.request_charge(installment_id)
        return _portal_detail(request, installment_id)
