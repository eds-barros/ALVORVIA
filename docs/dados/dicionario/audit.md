<!-- Arquivo gerado por `manage.py generate_data_dictionary`. Não edite manualmente (ADR-0016). -->

# Dicionário de dados — `audit`

Schema: **public e tenant** · App: `apps.audit`

## `audit_entry` — AuditEntry

Trilha de auditoria append-only, particionada por mês (ADR-0010)

| Campo | Coluna | Tipo | Nulo | Único | Padrão | Classe LGPD | Cifrado | Descrição |
|---|---|---|---|---|---|---|---|---|
| `id` | `id` | UUIDField | não | não | `new_uuid()` | Não pessoal | não | — |
| `occurred_at` | `occurred_at` | DateTimeField | não | não | — | Não pessoal | não | Instante do evento (UTC); chave de partição |
| `actor_id` | `actor_id` | UUIDField | sim | não | — | Pessoal | não | identity.User; nulo para sistema |
| `actor_type` | `actor_type` | CharField(10) | não | não | — | Não pessoal | não | — |
| `active_role` | `active_role` | CharField(60) | não | não | — | Pessoal | não | — |
| `action` | `action` | CharField(30) | não | não | — | Não pessoal | não | — |
| `outcome` | `outcome` | CharField(10) | não | não | `AuditEntry.Outcome.SUCCESS` | Não pessoal | não | — |
| `entity_type` | `entity_type` | CharField(120) | não | não | — | Não pessoal | não | app_label.Model |
| `entity_id` | `entity_id` | UUIDField | sim | não | — | Pessoal | não | — |
| `unit_id` | `unit_id` | UUIDField | sim | não | — | Não pessoal | não | Unidade relacionada, para escopo de consulta |
| `changes` | `changes` | JSONField | sim | não | — | Pessoal | não | Diferença de campos, mascarada por classe de dado |
| `fields_viewed` | `fields_viewed` | ArrayField | sim | não | — | Não pessoal | não | — |
| `reason` | `reason` | TextField | não | não | — | Pessoal | não | Justificativa informada pelo usuário |
| `ip_address` | `ip_address` | GenericIPAddressField | sim | não | — | Pessoal | não | — |
| `user_agent` | `user_agent` | CharField(300) | não | não | — | Pessoal | não | — |
| `request_id` | `request_id` | CharField(64) | não | não | — | Não pessoal | não | — |
| `correlation_id` | `correlation_id` | CharField(64) | não | não | — | Não pessoal | não | — |

**Restrições e índices**

- Índice `audit_entity_idx`: entity_type, entity_id, occurred_at
- Índice `audit_actor_idx`: actor_id, occurred_at
- Índice `audit_action_idx`: action, occurred_at
