<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `identity`

Schema: **public** · App: `apps.identity`

## `identity_recovery_code` — RecoveryCode

Códigos de recuperação de MFA (uso único)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `user` | `user_id` | FK → identity.User | não | não | — | Pessoal | não | — |
| `code_hash` | `code_hash` | CharField(128) | não | não | — | Pessoal restrito | não | HMAC-SHA256 do código normalizado |
| `used_at` | `used_at` | DateTimeField | sim | não | — | Pessoal | não | — |

**Restrições e índices**

- Índice `recovery_unused_idx`: user — parcial: `(AND: ('used_at__isnull', True))`

## `identity_tenant_membership` — TenantMembership

Vínculos usuário ↔ tenant (seleção de instituição)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `user` | `user_id` | FK → identity.User | não | não | — | Pessoal | não | — |
| `tenant` | `tenant_id` | FK → platform.Tenant | não | não | — | Pessoal | não | — |
| `status` | `status` | CharField(12) | não | não | `TenantMembership.Status.INVITED` | Pessoal | não | — |
| `invited_at` | `invited_at` | DateTimeField | sim | não | — | Pessoal | não | — |
| `activated_at` | `activated_at` | DateTimeField | sim | não | — | Pessoal | não | — |
| `last_access_at` | `last_access_at` | DateTimeField | sim | não | — | Pessoal | não | — |

**Restrições e índices**

- Restrição `membership_user_tenant_uniq` (UniqueConstraint): user, tenant
- Restrição `membership_status_valid` (CheckConstraint):  — condição: `(AND: ('status__in', ['invited', 'active', 'suspended', 'revoked']))`
- Índice `membership_user_status_idx`: user, status

## `identity_totp_device` — TotpDevice

Dispositivos TOTP (segundo fator)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `user` | `user_id` | FK → identity.User | não | sim | — | Pessoal | não | — |
| `encrypted_secret` | `encrypted_secret` | EncryptedTextField | não | não | — | Pessoal restrito | sim | Segredo TOTP (base32) criptografado (ADR-0013) |
| `confirmed_at` | `confirmed_at` | DateTimeField | sim | não | — | Pessoal | não | Nulo enquanto a ativação não for confirmada |
| `last_used_step` | `last_used_step` | BigIntegerField | sim | não | — | Não pessoal | não | Último passo TOTP aceito (antirreplay) |

## `identity_user` — User

Identidade global dos usuários (credenciais)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `password` | `password` | CharField(128) | não | não | — | Pessoal restrito | não | — |
| `last_login` | `last_login` | DateTimeField | sim | não | — | Pessoal | não | — |
| `is_superuser` | `is_superuser` | BooleanField | não | não | `False` | Não pessoal | não | Indica que este usuário tem todas as permissões sem atribuí-las explicitamente. |
| `email` | `email` | CharField(254) | não | sim | — | Pessoal | não | E-mail de login, sempre minúsculo |
| `cpf_hmac` | `cpf_hmac` | CharField(64) | sim | sim | — | Pessoal restrito | não | HMAC-SHA256 do CPF para login por CPF |
| `display_name` | `display_name` | CharField(120) | não | não | — | Pessoal | não | — |
| `locale` | `locale` | CharField(10) | não | não | `'pt-BR'` | Não pessoal | não | — |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | — |
| `is_staff` | `is_staff` | BooleanField | não | não | `False` | Não pessoal | não | Acesso ao Django admin do public |
| `is_platform_staff` | `is_platform_staff` | BooleanField | não | não | `False` | Não pessoal | não | Equipe ALVORVIA |
| `email_verified_at` | `email_verified_at` | DateTimeField | sim | não | — | Pessoal | não | — |
| `password_changed_at` | `password_changed_at` | DateTimeField | sim | não | — | Pessoal | não | — |
| `tokens_valid_after` | `tokens_valid_after` | DateTimeField | sim | não | — | Não pessoal | não | Tokens emitidos antes deste instante são rejeitados (logout global) |
| `groups` | `groups` | M2M → auth.Group | não | não | — | Não pessoal | não | Os grupos que este usuário pertence. Um usuário terá todas as permissões concedidas a cada um dos seus grupos. |
| `user_permissions` | `user_permissions` | M2M → auth.Permission | não | não | — | Não pessoal | não | Permissões específicas para este usuário. |

**Restrições e índices**

- Restrição `user_email_ci_uniq` (UniqueConstraint): Lower(F(email))
