"""Entidades da plataforma SaaS (schema public).

C1A: Module, Plan, PlanModule, Tenant e Domain. C1B: TenantModule, SupportAccessGrant e
SubscriptionInvoice. TenantBranding entra no ciclo C1C com HU-PLT-004 (DT-10).
Ver docs/dados/modulos/platform.md.
"""

from __future__ import annotations

import uuid
from typing import ClassVar

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django_tenants.models import DomainMixin, TenantMixin

from apps.core.data_classification import DataClass
from apps.core.models import BaseModel, new_uuid
from apps.core.validators import validate_cnpj

slug_validator = RegexValidator(
    r"^[a-z][a-z0-9]{2,39}$", "Use 3 a 40 letras minúsculas ou dígitos, iniciando por letra."
)


class Module(models.Model):
    """Módulo do produto que pode ser habilitado por tenant."""

    code = models.CharField(primary_key=True, max_length=40, db_comment="Código estável, ex.: finance")
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    is_core = models.BooleanField(default=False, db_comment="Módulo sempre habilitado (núcleo, cadastros)")
    depends_on = models.ManyToManyField("self", symmetrical=False, blank=True)

    class Meta:
        db_table = "platform_module"
        db_table_comment = "Módulos do produto habilitáveis por tenant"
        verbose_name = "módulo"

    def __str__(self) -> str:
        return self.name


class Plan(BaseModel):
    """Plano comercial por faixa de alunos ativos."""

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    max_active_students = models.PositiveIntegerField(db_comment="Limite de alunos ativos (RN-PLT-001)")
    max_storage_gb = models.PositiveIntegerField(default=50)
    max_staff_users = models.PositiveIntegerField(null=True, blank=True, db_comment="Nulo = ilimitado")
    monthly_price = models.DecimalField(max_digits=12, decimal_places=2)
    modules: models.ManyToManyField[Module, PlanModule] = models.ManyToManyField(
        Module, through="PlanModule", related_name="plans"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "platform_plan"
        db_table_comment = "Planos comerciais por faixa de alunos ativos"
        verbose_name = "plano"

    def __str__(self) -> str:
        return self.name


class PlanModule(models.Model):
    """Módulo incluso em um plano."""

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False)
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE)
    module = models.ForeignKey(Module, on_delete=models.PROTECT)

    class Meta:
        db_table = "platform_plan_module"
        db_table_comment = "Módulos inclusos em cada plano"
        constraints = [models.UniqueConstraint(fields=["plan", "module"], name="plan_module_uniq")]

    def __str__(self) -> str:
        return f"{self.plan_id}:{self.module_id}"


class Tenant(TenantMixin, BaseModel):  # type: ignore[misc,django-manager-missing]
    """Mantenedora contratante (ADR-0006). Cada tenant possui um schema próprio."""

    class Status(models.TextChoices):
        PROVISIONING = "provisioning", "Em provisionamento"
        FAILED = "failed", "Falha no provisionamento"
        ONBOARDING = "onboarding", "Em implantação"
        ACTIVE = "active", "Ativo"
        SUSPENDED = "suspended", "Suspenso"
        CANCELLED = "cancelled", "Cancelado"

    slug = models.CharField(max_length=40, unique=True, validators=[slug_validator])
    display_name = models.CharField(max_length=120)
    legal_name = models.CharField(max_length=200, db_comment="Razão social")
    cnpj = models.CharField(
        max_length=14,
        unique=True,
        validators=[validate_cnpj],
        db_comment="CNPJ sem máscara, numérico ou alfanumérico (IN RFB 2.229/2024)",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROVISIONING)
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="tenants")
    student_limit_override = models.PositiveIntegerField(null=True, blank=True)
    contact_email = models.EmailField(db_comment="E-mail institucional do contratante")
    activated_at = models.DateTimeField(null=True, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    data_retention_until = models.DateField(
        null=True, blank=True, db_comment="Prazo para eliminação após cancelamento (RN-LGPD-005)"
    )

    auto_create_schema = False  # o schema é criado pelo provisionamento (apps.platform.services.provisioning)
    auto_drop_schema = False

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "schema_name": DataClass.NON_PERSONAL,
        "slug": DataClass.NON_PERSONAL,
        "display_name": DataClass.NON_PERSONAL,
        "legal_name": DataClass.NON_PERSONAL,
        "cnpj": DataClass.NON_PERSONAL,
        "status": DataClass.NON_PERSONAL,
        "plan": DataClass.NON_PERSONAL,
        "student_limit_override": DataClass.NON_PERSONAL,
        # Pode ser o e-mail de uma pessoa (ex.: diretor), por isso PERSONAL.
        "contact_email": DataClass.PERSONAL,
        "activated_at": DataClass.NON_PERSONAL,
        "suspended_at": DataClass.NON_PERSONAL,
        "cancelled_at": DataClass.NON_PERSONAL,
        "data_retention_until": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "platform_tenant"
        db_table_comment = "Mantenedoras contratantes; cada uma com um schema PostgreSQL"
        verbose_name = "tenant (mantenedora)"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["provisioning", "failed", "onboarding", "active", "suspended", "cancelled"]
                ),
                name="tenant_status_valid",
            ),
        ]

    def __str__(self) -> str:
        return self.display_name

    @property
    def student_limit(self) -> int:
        """Limite efetivo de alunos ativos (override ou plano)."""
        return self.student_limit_override or self.plan.max_active_students


class Domain(DomainMixin):  # type: ignore[misc]
    """Domínio ou subdomínio que resolve para um tenant."""

    id: models.UUIDField[uuid.UUID, uuid.UUID] = models.UUIDField(primary_key=True, default=new_uuid, editable=False)
    tls_status: models.CharField[str, str] = models.CharField(
        max_length=20, default="pending", db_comment="Estado do certificado (domínio próprio, R2)"
    )

    class Meta:
        db_table = "platform_domain"
        db_table_comment = "Domínios e subdomínios dos tenants"

    def __str__(self) -> str:
        return str(self.domain)


class TenantModule(BaseModel):
    """Habilitação ou bloqueio explícito de módulo para um tenant (RF-PLT-004).

    Módulos efetivos = núcleo ∪ módulos do plano ∪ habilitados aqui − bloqueados aqui.
    """

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="module_overrides")
    module = models.ForeignKey(Module, on_delete=models.PROTECT, related_name="+")
    enabled = models.BooleanField()
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "platform_tenant_module"
        db_table_comment = "Exceções de módulos por tenant em relação ao plano"
        constraints = [models.UniqueConstraint(fields=["tenant", "module"], name="tenant_module_uniq")]

    def __str__(self) -> str:
        return f"{self.tenant_id}:{self.module_id}={self.enabled}"


class SupportAccessGrant(BaseModel):
    """Autorização temporária do Administrador para o suporte acessar o tenant (RF-PLT-008)."""

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="support_grants")
    support_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    ticket_reference = models.CharField(max_length=60, db_comment="Chamado que motivou o acesso")
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "tenant": DataClass.NON_PERSONAL,
        "support_user": DataClass.PERSONAL,
        "granted_by": DataClass.PERSONAL,
        "ticket_reference": DataClass.NON_PERSONAL,
        "starts_at": DataClass.NON_PERSONAL,
        "expires_at": DataClass.NON_PERSONAL,
        "revoked_at": DataClass.NON_PERSONAL,
    }

    class Meta:
        db_table = "platform_support_access_grant"
        db_table_comment = "Acessos temporários do suporte autorizados pelo tenant"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(expires_at__gt=models.F("starts_at")), name="support_grant_interval"
            )
        ]
        indexes = [models.Index(fields=["tenant", "support_user", "expires_at"], name="support_grant_lookup_idx")]

    def __str__(self) -> str:
        return f"{self.tenant_id}:{self.support_user_id}"


class SubscriptionInvoice(BaseModel):
    """Fatura da assinatura do tenant, registrada manualmente no R1 (RF-PLT-010)."""

    class Status(models.TextChoices):
        OPEN = "open", "Em aberto"
        PAID = "paid", "Paga"
        CANCELLED = "cancelled", "Cancelada"

    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="invoices")
    reference_month = models.DateField(db_comment="Primeiro dia do mês de referência")
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    active_students_snapshot = models.PositiveIntegerField()
    due_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    paid_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "platform_subscription_invoice"
        db_table_comment = "Faturas da assinatura (registro manual no R1)"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "reference_month"], name="invoice_tenant_month_uniq"),
            models.CheckConstraint(condition=models.Q(amount__gte=0), name="invoice_amount_non_negative"),
            models.CheckConstraint(
                condition=models.Q(status__in=["open", "paid", "cancelled"]), name="invoice_status_valid"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tenant_id}:{self.reference_month:%Y-%m}"
