"""API do Console da Plataforma: ``/api/v1/platform/`` (schema public, RF-PLT-001 a 010)."""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.api.pagination import StandardPagination, paginated_schema
from apps.core.api.request import user_of
from apps.core.exceptions import NotFoundError
from apps.platform.api import serializers as s
from apps.platform.api.permissions import PlatformPermission
from apps.platform.models import Module, Plan, SubscriptionInvoice, Tenant, TenantModule
from apps.platform.permissions import PLATFORM_ROLES, platform_permissions
from apps.platform.selectors import effective_module_codes
from apps.platform.services import catalog
from apps.platform.services.tenants import NewTenant, change_status, create_tenant, retry_provisioning

TAG = ["platform"]


class ConsoleView(APIView):
    permission_classes = [IsAuthenticated, PlatformPermission]


def _paginate(view: APIView, request: Request, qs: QuerySet[Any], serializer: type) -> Response:
    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request, view=view)
    return paginator.get_paginated_response(serializer(page, many=True).data)


def _tenant(tenant_id: uuid.UUID) -> Tenant:
    tenant = Tenant.objects.select_related("plan").filter(id=tenant_id).first()
    if tenant is None:
        raise NotFoundError("Tenant não encontrado.")
    return tenant


class PlatformMeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=TAG, responses={200: s.PlatformMeSerializer}, operation_id="platform_me")
    def get(self, request: Request) -> Response:
        user = user_of(request)
        roles = sorted(n for n in user.groups.values_list("name", flat=True) if n in PLATFORM_ROLES)
        if user.is_superuser:
            roles = ["platform_superadmin", *[r for r in roles if r != "platform_superadmin"]]
        body = {
            "user_id": str(user.id),
            "display_name": user.display_name,
            "roles": roles,
            "permissions": sorted(platform_permissions(user)),
        }
        return Response(body, headers={"Cache-Control": "no-store"})


class TenantListView(ConsoleView):
    permission_map = {"GET": "platform.tenant.view", "POST": "platform.tenant.manage"}

    @extend_schema(
        tags=TAG,
        responses={200: paginated_schema("PaginatedTenantList", s.TenantSerializer)},
        operation_id="platform_tenants_list",
    )
    def get(self, request: Request) -> Response:
        qs = Tenant.objects.select_related("plan").prefetch_related("domains").order_by("display_name")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        if request.query_params.get("search"):
            term = request.query_params["search"][:100]
            qs = qs.filter(display_name__icontains=term) | qs.filter(slug__icontains=term.lower())
        return _paginate(self, request, qs, s.TenantSerializer)

    @extend_schema(
        tags=TAG,
        request=s.TenantCreateSerializer,
        responses={202: s.TenantSerializer},
        operation_id="platform_tenants_create",
    )
    def post(self, request: Request) -> Response:
        data = s.TenantCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        tenant = create_tenant(
            NewTenant(
                slug=v["slug"],
                display_name=v["display_name"],
                legal_name=v["legal_name"],
                cnpj=v["cnpj"],
                plan_code=v["plan"],
                contact_email=v["contact_email"],
                admin_email=v["admin_email"],
                admin_name=v["admin_name"],
            )
        )
        # 202: o provisionamento do schema segue de forma assíncrona (status "provisioning").
        return Response(s.TenantSerializer(tenant).data, status=status.HTTP_202_ACCEPTED)


class TenantDetailView(ConsoleView):
    required_permission = "platform.tenant.view"

    @extend_schema(tags=TAG, responses={200: s.TenantSerializer}, operation_id="platform_tenants_retrieve")
    def get(self, request: Request, tenant_id: uuid.UUID) -> Response:
        return Response(s.TenantSerializer(_tenant(tenant_id)).data)


class TenantStatusView(ConsoleView):
    required_permission = "platform.tenant.manage"

    @extend_schema(
        tags=TAG,
        request=s.TenantStatusSerializer,
        responses={200: s.TenantSerializer},
        operation_id="platform_tenants_set_status",
    )
    def post(self, request: Request, tenant_id: uuid.UUID) -> Response:
        data = s.TenantStatusSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        tenant = change_status(
            tenant_id,
            data.validated_data["status"],
            reason=data.validated_data["reason"],
            data_retention_until=data.validated_data["data_retention_until"],
        )
        return Response(s.TenantSerializer(tenant).data)


class TenantRetryProvisioningView(ConsoleView):
    required_permission = "platform.tenant.manage"

    @extend_schema(
        tags=TAG,
        request=s.TenantRetrySerializer,
        responses={202: s.TenantSerializer},
        operation_id="platform_tenants_retry",
    )
    def post(self, request: Request, tenant_id: uuid.UUID) -> Response:
        data = s.TenantRetrySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        tenant = retry_provisioning(tenant_id, data.validated_data["admin_email"], data.validated_data["admin_name"])
        return Response(s.TenantSerializer(tenant).data, status=status.HTTP_202_ACCEPTED)


class TenantModulesView(ConsoleView):
    required_permission = "platform.plan.view"

    @extend_schema(tags=TAG, responses={200: s.TenantModulesSerializer}, operation_id="platform_tenant_modules")
    def get(self, request: Request, tenant_id: uuid.UUID) -> Response:
        tenant = _tenant(tenant_id)
        overrides = TenantModule.objects.filter(tenant=tenant).select_related("module").order_by("module_id")
        body = {
            "effective": sorted(effective_module_codes(tenant)),
            "overrides": s.TenantModuleSerializer(overrides, many=True).data,
        }
        return Response(body)


class TenantModuleDetailView(ConsoleView):
    required_permission = "platform.plan.manage"

    @extend_schema(
        tags=TAG,
        request=s.TenantModuleWriteSerializer,
        responses={204: None},
        operation_id="platform_tenant_module_set",
    )
    def put(self, request: Request, tenant_id: uuid.UUID, module_code: str) -> Response:
        data = s.TenantModuleWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        tenant = _tenant(tenant_id)
        if data.validated_data["enabled"] is None:
            catalog.clear_tenant_module(tenant, module_code)
        else:
            catalog.set_tenant_module(
                tenant, module_code, enabled=data.validated_data["enabled"], reason=data.validated_data["reason"]
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ModuleListView(ConsoleView):
    required_permission = "platform.plan.view"

    @extend_schema(tags=TAG, responses={200: s.ModuleSerializer(many=True)}, operation_id="platform_modules_list")
    def get(self, request: Request) -> Response:
        qs = Module.objects.prefetch_related("depends_on").order_by("-is_core", "code")
        return Response(s.ModuleSerializer(qs, many=True).data)


class PlanListView(ConsoleView):
    permission_map = {"GET": "platform.plan.view", "POST": "platform.plan.manage"}

    @extend_schema(tags=TAG, responses={200: s.PlanSerializer(many=True)}, operation_id="platform_plans_list")
    def get(self, request: Request) -> Response:
        qs = Plan.objects.prefetch_related("modules").order_by("max_active_students")
        return Response(s.PlanSerializer(qs, many=True).data)

    @extend_schema(
        tags=TAG, request=s.PlanSerializer, responses={201: s.PlanSerializer}, operation_id="platform_plans_create"
    )
    def post(self, request: Request) -> Response:
        data = s.PlanSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        plan = data.save()
        return Response(s.PlanSerializer(plan).data, status=status.HTTP_201_CREATED)


class PlanDetailView(ConsoleView):
    permission_map = {"GET": "platform.plan.view", "PATCH": "platform.plan.manage"}

    def _plan(self, plan_id: uuid.UUID) -> Plan:
        plan = Plan.objects.prefetch_related("modules").filter(id=plan_id).first()
        if plan is None:
            raise NotFoundError("Plano não encontrado.")
        return plan

    @extend_schema(tags=TAG, responses={200: s.PlanSerializer}, operation_id="platform_plans_retrieve")
    def get(self, request: Request, plan_id: uuid.UUID) -> Response:
        return Response(s.PlanSerializer(self._plan(plan_id)).data)

    @extend_schema(
        tags=TAG,
        request=s.PlanSerializer,
        responses={200: s.PlanSerializer},
        operation_id="platform_plans_partial_update",
    )
    def patch(self, request: Request, plan_id: uuid.UUID) -> Response:
        data = s.PlanSerializer(self._plan(plan_id), data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        plan = data.save()
        return Response(s.PlanSerializer(plan).data)


class PlanModulesView(ConsoleView):
    required_permission = "platform.plan.manage"

    @extend_schema(
        tags=TAG,
        request=s.PlanModulesSerializer,
        responses={200: s.PlanSerializer},
        operation_id="platform_plans_set_modules",
    )
    def put(self, request: Request, plan_id: uuid.UUID) -> Response:
        data = s.PlanModulesSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        plan = Plan.objects.filter(id=plan_id).first()
        if plan is None:
            raise NotFoundError("Plano não encontrado.")
        catalog.set_plan_modules(plan, data.validated_data["modules"])
        return Response(s.PlanSerializer(Plan.objects.prefetch_related("modules").get(id=plan_id)).data)


class InvoiceListView(ConsoleView):
    permission_map = {"GET": "platform.invoice.view", "POST": "platform.invoice.manage"}

    @extend_schema(
        tags=TAG,
        responses={200: paginated_schema("PaginatedInvoiceList", s.InvoiceSerializer)},
        operation_id="platform_invoices_list",
    )
    def get(self, request: Request, tenant_id: uuid.UUID) -> Response:
        qs = SubscriptionInvoice.objects.filter(tenant=_tenant(tenant_id)).order_by("-reference_month")
        return _paginate(self, request, qs, s.InvoiceSerializer)

    @extend_schema(
        tags=TAG,
        request=s.InvoiceSerializer,
        responses={201: s.InvoiceSerializer},
        operation_id="platform_invoices_create",
    )
    def post(self, request: Request, tenant_id: uuid.UUID) -> Response:
        data = s.InvoiceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        invoice = catalog.create_invoice(
            _tenant(tenant_id),
            reference_month=v["reference_month"],
            amount=v["amount"],
            active_students=v["active_students_snapshot"],
            due_date=v["due_date"],
            notes=v.get("notes", ""),
        )
        return Response(s.InvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED)


class InvoiceStatusView(ConsoleView):
    required_permission = "platform.invoice.manage"

    @extend_schema(
        tags=TAG,
        request=s.InvoiceStatusSerializer,
        responses={200: s.InvoiceSerializer},
        operation_id="platform_invoices_set_status",
    )
    def post(self, request: Request, tenant_id: uuid.UUID, invoice_id: uuid.UUID) -> Response:
        data = s.InvoiceStatusSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        if not SubscriptionInvoice.objects.filter(id=invoice_id, tenant_id=tenant_id).exists():
            raise NotFoundError("Fatura não encontrada.")
        invoice = catalog.set_invoice_status(invoice_id, data.validated_data["status"])
        return Response(s.InvoiceSerializer(invoice).data)
