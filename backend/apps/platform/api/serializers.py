"""Serializers do Console da Plataforma."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.platform.models import Module, Plan, SubscriptionInvoice, Tenant, TenantModule


class ModuleSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    depends_on: serializers.SlugRelatedField[Any] = serializers.SlugRelatedField(
        slug_field="code", many=True, read_only=True
    )

    class Meta:
        model = Module
        fields = ["code", "name", "description", "is_core", "depends_on"]


class PlanSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    modules: serializers.SlugRelatedField[Any] = serializers.SlugRelatedField(
        slug_field="code", many=True, read_only=True
    )

    class Meta:
        model = Plan
        fields = [
            "id",
            "code",
            "name",
            "max_active_students",
            "max_storage_gb",
            "max_staff_users",
            "monthly_price",
            "is_active",
            "modules",
        ]
        read_only_fields = ["id", "modules"]


class PlanModulesSerializer(serializers.Serializer):  # type: ignore[type-arg]
    modules = serializers.ListField(child=serializers.CharField(max_length=40))


class TenantSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    plan: serializers.SlugRelatedField[Any] = serializers.SlugRelatedField(slug_field="code", read_only=True)
    domains: serializers.SlugRelatedField[Any] = serializers.SlugRelatedField(
        slug_field="domain", many=True, read_only=True
    )

    class Meta:
        model = Tenant
        fields = [
            "id",
            "slug",
            "schema_name",
            "display_name",
            "legal_name",
            "cnpj",
            "status",
            "plan",
            "student_limit_override",
            "contact_email",
            "activated_at",
            "suspended_at",
            "cancelled_at",
            "data_retention_until",
            "domains",
            "created_at",
        ]


class TenantCreateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    slug = serializers.RegexField(r"^[a-z][a-z0-9]{2,39}$")
    display_name = serializers.CharField(max_length=120)
    legal_name = serializers.CharField(max_length=200)
    cnpj = serializers.CharField(max_length=20)
    plan = serializers.SlugField(max_length=40)
    contact_email = serializers.EmailField()
    admin_email = serializers.EmailField()
    admin_name = serializers.CharField(max_length=120)


class TenantStatusSerializer(serializers.Serializer):  # type: ignore[type-arg]
    status = serializers.ChoiceField(choices=["active", "suspended", "cancelled"])
    reason = serializers.CharField(max_length=500)
    data_retention_until = serializers.DateField(required=False, allow_null=True, default=None)


class TenantRetrySerializer(serializers.Serializer):  # type: ignore[type-arg]
    admin_email = serializers.EmailField()
    admin_name = serializers.CharField(max_length=120)


class TenantModuleSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    module: serializers.SlugRelatedField[Any] = serializers.SlugRelatedField(slug_field="code", read_only=True)

    class Meta:
        model = TenantModule
        fields = ["module", "enabled", "reason"]


class TenantModuleWriteSerializer(serializers.Serializer):  # type: ignore[type-arg]
    enabled = serializers.BooleanField(allow_null=True, help_text="Nulo remove a exceção (segue o plano)")
    reason = serializers.CharField(max_length=200, allow_blank=True, required=False, default="")


class TenantModulesSerializer(serializers.Serializer):  # type: ignore[type-arg]
    effective = serializers.ListField(child=serializers.CharField())
    overrides = TenantModuleSerializer(many=True)


class InvoiceSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    tenant: serializers.PrimaryKeyRelatedField[Any] = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = SubscriptionInvoice
        fields = [
            "id",
            "tenant",
            "reference_month",
            "amount",
            "active_students_snapshot",
            "due_date",
            "status",
            "paid_at",
            "notes",
        ]
        read_only_fields = ["id", "tenant", "status", "paid_at"]


class InvoiceStatusSerializer(serializers.Serializer):  # type: ignore[type-arg]
    status = serializers.ChoiceField(choices=["paid", "cancelled"])


class PlatformMeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    user_id = serializers.UUIDField()
    display_name = serializers.CharField()
    roles = serializers.ListField(child=serializers.CharField())
    permissions = serializers.ListField(child=serializers.CharField())
