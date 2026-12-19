<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `platform`

Schema: **public** · App: `apps.platform`

## `platform_domain` — Domain

Domínios e subdomínios dos tenants

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `domain` | `domain` | CharField(253) | não | sim | — | Não pessoal | não | — |
| `tenant` | `tenant_id` | FK → platform.Tenant | não | não | — | Não pessoal | não | — |
| `is_primary` | `is_primary` | BooleanField | não | não | `True` | Não pessoal | não | — |
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | — |
| `tls_status` | `tls_status` | CharField(20) | não | não | `'pending'` | Não pessoal | não | Estado do certificado (domínio próprio, R2) |

## `platform_module` — Module

Módulos do produto habilitáveis por tenant

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `code` | `code` | CharField(40) | não | sim | — | Não pessoal | não | Código estável, ex.: finance |
| `name` | `name` | CharField(80) | não | não | — | Não pessoal | não | — |
| `description` | `description` | TextField | não | não | — | Não pessoal | não | — |
| `is_core` | `is_core` | BooleanField | não | não | `False` | Não pessoal | não | Módulo sempre habilitado (núcleo, cadastros) |
| `depends_on` | `depends_on` | M2M → platform.Module | não | não | — | Não pessoal | não | — |

## `platform_plan` — Plan

Planos comerciais por faixa de alunos ativos

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `code` | `code` | SlugField | não | sim | — | Não pessoal | não | — |
| `name` | `name` | CharField(80) | não | não | — | Não pessoal | não | — |
| `max_active_students` | `max_active_students` | PositiveIntegerField | não | não | — | Não pessoal | não | Limite de alunos ativos (RN-PLT-001) |
| `max_storage_gb` | `max_storage_gb` | PositiveIntegerField | não | não | `50` | Não pessoal | não | — |
| `max_staff_users` | `max_staff_users` | PositiveIntegerField | sim | não | — | Não pessoal | não | Nulo = ilimitado |
| `monthly_price` | `monthly_price` | DecimalField | não | não | — | Não pessoal | não | — |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | — |
| `modules` | `modules` | M2M → platform.Module | não | não | — | Não pessoal | não | — |

## `platform_plan_module` — PlanModule

Módulos inclusos em cada plano

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | — |
| `plan` | `plan_id` | FK → platform.Plan | não | não | — | Não pessoal | não | — |
| `module` | `module_id` | FK → platform.Module | não | não | — | Não pessoal | não | — |

**Restrições e índices**

- Restrição `plan_module_uniq` (UniqueConstraint): plan, module

## `platform_subscription_invoice` — SubscriptionInvoice

Faturas da assinatura (registro manual no R1)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `tenant` | `tenant_id` | FK → platform.Tenant | não | não | — | Não pessoal | não | — |
| `reference_month` | `reference_month` | DateField | não | não | — | Não pessoal | não | Primeiro dia do mês de referência |
| `amount` | `amount` | DecimalField | não | não | — | Não pessoal | não | — |
| `active_students_snapshot` | `active_students_snapshot` | PositiveIntegerField | não | não | — | Não pessoal | não | — |
| `due_date` | `due_date` | DateField | não | não | — | Não pessoal | não | — |
| `status` | `status` | CharField(12) | não | não | `SubscriptionInvoice.Status.OPEN` | Não pessoal | não | — |
| `paid_at` | `paid_at` | DateTimeField | sim | não | — | Não pessoal | não | — |
| `notes` | `notes` | CharField(300) | não | não | — | Não pessoal | não | — |

**Restrições e índices**

- Restrição `invoice_tenant_month_uniq` (UniqueConstraint): tenant, reference_month
- Restrição `invoice_amount_non_negative` (CheckConstraint):  — condição: `(AND: ('amount__gte', 0))`
- Restrição `invoice_status_valid` (CheckConstraint):  — condição: `(AND: ('status__in', ['open', 'paid', 'cancelled']))`

## `platform_support_access_grant` — SupportAccessGrant

Acessos temporários do suporte autorizados pelo tenant

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `tenant` | `tenant_id` | FK → platform.Tenant | não | não | — | Não pessoal | não | — |
| `support_user` | `support_user_id` | FK → identity.User | não | não | — | Pessoal | não | — |
| `granted_by` | `granted_by_id` | FK → identity.User | não | não | — | Pessoal | não | — |
| `ticket_reference` | `ticket_reference` | CharField(60) | não | não | — | Não pessoal | não | Chamado que motivou o acesso |
| `starts_at` | `starts_at` | DateTimeField | não | não | — | Não pessoal | não | — |
| `expires_at` | `expires_at` | DateTimeField | não | não | — | Não pessoal | não | — |
| `revoked_at` | `revoked_at` | DateTimeField | sim | não | — | Não pessoal | não | — |

**Restrições e índices**

- Restrição `support_grant_interval` (CheckConstraint):  — condição: `(AND: ('expires_at__gt', F(starts_at)))`
- Índice `support_grant_lookup_idx`: tenant, support_user, expires_at

## `platform_tenant` — Tenant

Mantenedoras contratantes; cada uma com um schema PostgreSQL

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `schema_name` | `schema_name` | CharField(63) | não | sim | — | Não pessoal | não | — |
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `slug` | `slug` | CharField(40) | não | sim | — | Não pessoal | não | — |
| `display_name` | `display_name` | CharField(120) | não | não | — | Não pessoal | não | — |
| `legal_name` | `legal_name` | CharField(200) | não | não | — | Não pessoal | não | Razão social |
| `cnpj` | `cnpj` | CharField(14) | não | sim | — | Não pessoal | não | CNPJ sem máscara, numérico ou alfanumérico (IN RFB 2.229/2024) |
| `status` | `status` | CharField(20) | não | não | `Tenant.Status.PROVISIONING` | Não pessoal | não | — |
| `plan` | `plan_id` | FK → platform.Plan | não | não | — | Não pessoal | não | — |
| `student_limit_override` | `student_limit_override` | PositiveIntegerField | sim | não | — | Não pessoal | não | — |
| `contact_email` | `contact_email` | CharField(254) | não | não | — | Pessoal | não | E-mail institucional do contratante |
| `activated_at` | `activated_at` | DateTimeField | sim | não | — | Não pessoal | não | — |
| `suspended_at` | `suspended_at` | DateTimeField | sim | não | — | Não pessoal | não | — |
| `cancelled_at` | `cancelled_at` | DateTimeField | sim | não | — | Não pessoal | não | — |
| `data_retention_until` | `data_retention_until` | DateField | sim | não | — | Não pessoal | não | Prazo para eliminação após cancelamento (RN-LGPD-005) |

**Restrições e índices**

- Restrição `tenant_status_valid` (CheckConstraint):  — condição: `(AND: ('status__in', ['provisioning', 'failed', 'onboarding', 'active', 'suspended', 'cancelled']))`

## `platform_tenant_module` — TenantModule

Exceções de módulos por tenant em relação ao plano

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `tenant` | `tenant_id` | FK → platform.Tenant | não | não | — | Não pessoal | não | — |
| `module` | `module_id` | FK → platform.Module | não | não | — | Não pessoal | não | — |
| `enabled` | `enabled` | BooleanField | não | não | — | Não pessoal | não | — |
| `reason` | `reason` | CharField(200) | não | não | — | Não pessoal | não | — |

**Restrições e índices**

- Restrição `tenant_module_uniq` (UniqueConstraint): tenant, module
