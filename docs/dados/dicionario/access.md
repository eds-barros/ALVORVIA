<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `access`

Schema: **tenant** · App: `apps.access`

## `access_permission` — Permission

Catálogo de permissões atômicas (sincronizado do código)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `code` | `code` | CharField(120) | não | sim | — | Não pessoal | não | — |
| `module` | `module` | CharField(40) | não | não | — | Não pessoal | não | — |
| `description` | `description` | CharField(200) | não | não | — | Não pessoal | não | — |
| `is_sensitive` | `is_sensitive` | BooleanField | não | não | `False` | Não pessoal | não | Concede acesso a dados SENSITIVE/RESTRICTED completos |
| `is_active` | `is_active` | BooleanField | não | não | `True` | Não pessoal | não | Falso quando removida do catálogo do código |

**Restrições e índices**

- Restrição `permission_code_format` (CheckConstraint):  — condição: `(AND: ('code__regex', '^[a-z_]+\\.[a-z_]+\\.[a-z_]+$'))`

## `access_role` — Role

Perfis (padrão e personalizados)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `code` | `code` | SlugField | não | sim | — | Não pessoal | não | — |
| `name` | `name` | CharField(80) | não | não | — | Não pessoal | não | — |
| `description` | `description` | TextField | não | não | — | Não pessoal | não | — |
| `is_system` | `is_system` | BooleanField | não | não | `False` | Não pessoal | não | Perfil padrão, não excluível (HU-IAM-006) |
| `is_hidden` | `is_hidden` | BooleanField | não | não | `False` | Não pessoal | não | Não exibido nem atribuível (ex.: suporte) |
| `requires_mfa` | `requires_mfa` | BooleanField | não | não | `False` | Não pessoal | não | RN-IAM-003 |
| `permissions` | `permissions` | M2M → access.Permission | não | não | — | Não pessoal | não | — |

## `access_role_assignment` — RoleAssignment

Perfis atribuídos aos usuários, com escopo de unidade

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | Identificador (UUIDv7) |
| `created_at` | `created_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora de criação (UTC) |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | Data/hora da última alteração (UTC) |
| `created_by` | `created_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que criou |
| `updated_by` | `updated_by` | UUIDField | sim | não | — | Não pessoal | não | identity.User que alterou por último |
| `user` | `user_id` | FK → identity.User | não | não | — | Pessoal | não | — |
| `role` | `role_id` | FK → access.Role | não | não | — | Pessoal | não | — |
| `unit_id` | `unit_id` | UUIDField | sim | não | — | Pessoal | não | institution.Unit; nulo = todas as unidades |
| `valid_from` | `valid_from` | DateField | sim | não | — | Pessoal | não | — |
| `valid_until` | `valid_until` | DateField | sim | não | — | Pessoal | não | — |
| `granted_by` | `granted_by` | UUIDField | sim | não | — | Pessoal | não | identity.User que atribuiu |

**Restrições e índices**

- Restrição `role_assignment_uniq` (UniqueConstraint): user, role, unit_id
- Restrição `role_assignment_interval` (CheckConstraint):  — condição: `(OR: ('valid_until__isnull', True), ('valid_from__isnull', True), ('valid_until__gte', F(valid_from)))`
- Índice `role_assignment_user_idx`: user

## `access_role_permission` — RolePermission

Permissões de cada perfil

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | sim | `new_uuid()` | Não pessoal | não | — |
| `role` | `role_id` | FK → access.Role | não | não | — | Não pessoal | não | — |
| `permission` | `permission_id` | FK → access.Permission | não | não | — | Não pessoal | não | — |

**Restrições e índices**

- Restrição `role_permission_uniq` (UniqueConstraint): role, permission

## `access_user_access_state` — UserAccessState

Versão das permissões por usuário (invalidação de cache)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `user` | `user_id` | FK → identity.User | não | sim | — | Não pessoal | não | — |
| `roles_version` | `roles_version` | PositiveIntegerField | não | não | `1` | Não pessoal | não | — |
| `updated_at` | `updated_at` | DateTimeField | não | não | — | Não pessoal | não | — |
