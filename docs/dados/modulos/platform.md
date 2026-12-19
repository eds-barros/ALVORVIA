# Módulo `platform` — Plataforma SaaS

Schema: **public**. Requisitos: RF-PLT-001 a 010, RN-PLT-001 a 005.

## ER

```mermaid
erDiagram
    PLAN ||--o{ PLAN_MODULE : inclui
    MODULE ||--o{ PLAN_MODULE : ""
    PLAN ||--o{ TENANT : contrata
    TENANT ||--o{ DOMAIN : possui
    TENANT ||--o{ TENANT_MODULE : habilita
    MODULE ||--o{ TENANT_MODULE : ""
    TENANT ||--o| TENANT_BRANDING : personaliza
    TENANT ||--o{ SUPPORT_ACCESS_GRANT : autoriza
    TENANT ||--o{ SUBSCRIPTION_INVOICE : fatura

    TENANT {
        uuid id PK
        string schema_name UK
        string slug UK
        string legal_name
        string cnpj
        string status
        uuid plan_id FK
        int student_limit_override
    }
    DOMAIN { uuid id PK
        string domain UK
        uuid tenant_id FK
        bool is_primary }
    MODULE { string code PK
        string name
        bool is_core }
    PLAN { uuid id PK
        string code UK
        int max_active_students
        int max_storage_gb }
    TENANT_MODULE { uuid id PK
        uuid tenant_id FK
        string module_code FK
        bool enabled }
```

## Justificativas

- `Tenant` herda `TenantMixin` do django-tenants; `schema_name` é imutável (RN-PLT-005) e derivado do `slug` (`t_<slug>`), com validação de identificador PostgreSQL.
- `Module` usa o **código como PK** (`"finance"`, `"academic"`): é catálogo estável, referenciado por código nas views (`required_module`).
- Módulos efetivos = módulos do plano ∪ `TenantModule(enabled=True)` − `TenantModule(enabled=False)`. Permite cortesia ou bloqueio individual sem criar planos.
- `student_limit_override` permite negociação comercial sem novo plano.
- Faturas da assinatura (`SubscriptionInvoice`) começam com registro manual (RF-PLT-010); cobrança automatizada no R4.

## Código

```python
# apps/platform/models.py
"""Entidades da plataforma SaaS (schema public)."""
from __future__ import annotations

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django_tenants.models import DomainMixin, TenantMixin

from apps.core.models.base import BaseModel, new_uuid

slug_validator = RegexValidator(r"^[a-z][a-z0-9]{2,39}$", "Use 3 a 40 letras minúsculas ou dígitos, iniciando por letra.")


class Module(models.Model):
    """Módulo do produto que pode ser habilitado por tenant."""

    code = models.CharField(primary_key=True, max_length=40, db_comment="Código estável, ex.: finance")
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    is_core = models.BooleanField(default=False, db_comment="Módulo sempre habilitado (núcleo, cadastros)")
    depends_on = models.ManyToManyField("self", symmetrical=False, blank=True)

    class Meta:
        db_table = "platform_module"
        verbose_name = "módulo"


class Plan(BaseModel):
    """Plano comercial por faixa de alunos ativos."""

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    max_active_students = models.PositiveIntegerField(db_comment="Limite de alunos ativos (RN-PLT-001)")
    max_storage_gb = models.PositiveIntegerField(default=50)
    max_staff_users = models.PositiveIntegerField(null=True, blank=True, db_comment="Nulo = ilimitado")
    monthly_price = models.DecimalField(max_digits=12, decimal_places=2)
    modules = models.ManyToManyField(Module, through="PlanModule", related_name="plans")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "platform_plan"
        verbose_name = "plano"


class PlanModule(models.Model):
    """Módulo incluso em um plano."""

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False)
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE)
    module = models.ForeignKey(Module, on_delete=models.PROTECT)

    class Meta:
        db_table = "platform_plan_module"
        constraints = [models.UniqueConstraint(fields=["plan", "module"], name="plan_module_uniq")]


class Tenant(TenantMixin, BaseModel):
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
    cnpj = models.CharField(max_length=14, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROVISIONING)
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="tenants")
    student_limit_override = models.PositiveIntegerField(null=True, blank=True)
    contact_email = models.EmailField(db_comment="E-mail institucional do contratante")
    activated_at = models.DateTimeField(null=True, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    data_retention_until = models.DateField(null=True, blank=True, db_comment="Prazo para eliminação após cancelamento (RN-LGPD-005)")

    auto_create_schema = False  # o schema é criado pelo service de provisionamento (tarefa Celery)
    auto_drop_schema = False

    class Meta:
        db_table = "platform_tenant"
        verbose_name = "tenant (mantenedora)"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["provisioning", "failed", "onboarding", "active", "suspended", "cancelled"]),
                name="tenant_status_valid",
            ),
        ]

    @property
    def student_limit(self) -> int:
        """Limite efetivo de alunos ativos (override ou plano)."""
        return self.student_limit_override or self.plan.max_active_students


class Domain(DomainMixin):
    """Domínio ou subdomínio que resolve para um tenant."""

    id = models.UUIDField(primary_key=True, default=new_uuid, editable=False)
    tls_status = models.CharField(max_length=20, default="pending", db_comment="Estado do certificado (domínio próprio, R2)")

    class Meta:
        db_table = "platform_domain"


class TenantModule(BaseModel):
    """Habilitação ou bloqueio explícito de módulo para um tenant (RF-PLT-004)."""

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="module_overrides")
    module = models.ForeignKey(Module, on_delete=models.PROTECT)
    enabled = models.BooleanField()
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "platform_tenant_module"
        constraints = [models.UniqueConstraint(fields=["tenant", "module"], name="tenant_module_uniq")]


class TenantBranding(BaseModel):
    """Identidade visual do tenant (RF-PLT-005)."""

    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name="branding")
    logo_key = models.CharField(max_length=300, blank=True, db_comment="Chave do objeto no S3")
    primary_color = models.CharField(max_length=7, default="#1F4E79")
    secondary_color = models.CharField(max_length=7, default="#F2A900")
    text_on_primary_color = models.CharField(max_length=7, default="#FFFFFF")

    class Meta:
        db_table = "platform_tenant_branding"
        constraints = [
            models.CheckConstraint(condition=models.Q(primary_color__regex=r"^#[0-9A-Fa-f]{6}$"), name="branding_primary_hex"),
            models.CheckConstraint(condition=models.Q(secondary_color__regex=r"^#[0-9A-Fa-f]{6}$"), name="branding_secondary_hex"),
        ]


class SupportAccessGrant(BaseModel):
    """Autorização temporária para o suporte acessar o tenant (RF-PLT-008)."""

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="support_grants")
    support_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    ticket_reference = models.CharField(max_length=60)
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "platform_support_access_grant"
        constraints = [models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("starts_at")), name="support_grant_interval")]
        indexes = [models.Index(fields=["tenant", "support_user", "expires_at"], name="support_grant_lookup_idx")]


class SubscriptionInvoice(BaseModel):
    """Fatura da assinatura do tenant (registro manual no R1)."""

    class Status(models.TextChoices):
        OPEN = "open", "Em aberto"
        PAID = "paid", "Paga"
        CANCELLED = "cancelled", "Cancelada"

    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="invoices")
    reference_month = models.DateField(db_comment="Primeiro dia do mês de referência")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    active_students_snapshot = models.PositiveIntegerField()
    due_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "platform_subscription_invoice"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "reference_month"], name="invoice_tenant_month_uniq"),
            models.CheckConstraint(condition=models.Q(amount__gte=0), name="invoice_amount_non_negative"),
        ]
```

Contagem de alunos ativos (RN-PLT-001): não há tabela de uso no R1; o valor é obtido sob demanda via `enrollment.interfaces.count_active_students()` no schema do tenant e cacheado, atualizado pelos eventos `EnrollmentConfirmed`/`EnrollmentCancelled`.
