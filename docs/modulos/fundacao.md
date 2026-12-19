# Fundação técnica (ciclo C1A.1)

| Campo | Valor |
|---|---|
| Ciclo | C1A.1, primeira entrega do ciclo C1A ([roadmap §5](../roadmap.md#5-ciclos-de-implementacao-etapa-7)) |
| Apps | `core`, `audit`; parte de `platform` e `identity` |
| Requisitos | RNF de segurança, observabilidade e desenvolvimento; RF-AUD-001 (base); ADR-0003, 0005, 0010, 0013, 0015, 0016 |
| Situação | Entregue e aprovado em 2026-12-18 |

## 1. O que a fundação oferece aos módulos

| Recurso | Onde | Uso |
|---|---|---|
| Base de models | `apps.core.models.BaseModel`, `SoftDeleteModel` | UUIDv7, `created_*`/`updated_*`, exclusão lógica |
| Classificação LGPD | `PERSONAL_DATA` no model + `apps.core.data_classification.DataClass` | Obrigatória para models com dados pessoais; verificada por `core.E001`/`core.E002` |
| Criptografia de campos | `apps.core.fields.EncryptedTextField`, `apps.core.crypto` | Dados de alto risco (ADR-0013); `pii_hmac` para busca exata |
| Contexto da operação | `apps.core.context` | `get_context()`, `bound_context(actor_id=..., actor_type=...)` |
| Eventos de domínio | `apps.core.events` | `publish()` dentro de `transaction.atomic`; `@on_event("Tipo")` em `apps/<modulo>/events/handlers.py` |
| Tarefas de tenant | `apps.core.tasks.TenantAtomicTask` | Base obrigatória das tarefas Celery que tocam dados de tenant |
| Erros de domínio | `apps.core.exceptions.DomainError` (422), `ConflictError` (409), `NotFoundError` (404) | Convertidos no formato padrão da API |
| Auditoria | `apps.audit.interfaces.record`, `compute_changes` | Síncrona, na mesma transação (ADR-0010) |
| Dicionário de dados | `manage.py generate_data_dictionary` | Gera [dados/dicionario](../dados/dicionario/README.md); `--check` no CI |
| Saúde | `/healthz` (processo), `/readyz` (banco) | Respondidas antes da resolução de tenant |

## 2. Exemplos de uso

### 2.1 Publicar e consumir um evento

```python
# apps/enrollment/events/definitions.py
@dataclass(frozen=True, kw_only=True)
class EnrollmentConfirmed(DomainEvent):
    event_type: ClassVar[str] = "EnrollmentConfirmed"
    aggregate_type: ClassVar[str] = "enrollment.Enrollment"
    student_id: uuid.UUID
    payment_plan_id: uuid.UUID

# apps/enrollment/services/confirm.py
with transaction.atomic():
    enrollment.status = Enrollment.Status.ACTIVE
    enrollment.save()
    publish(EnrollmentConfirmed(aggregate_id=enrollment.id, student_id=..., payment_plan_id=...))

# apps/finance/events/handlers.py
@on_event("EnrollmentConfirmed")
def generate_installments(event: OutboxEvent) -> None:
    ...
```

**Garantias:**

- o evento só existe se a transação confirmar;
- o despacho é disparado após o commit, e uma varredura a cada 30 s cobre falhas do broker;
- cada handler roda no máximo uma vez com sucesso por evento, porque o inbox grava o registro na mesma transação do handler;
- falha definitiva (8 tentativas com backoff exponencial) marca o evento como `failed`, com o erro.

### 2.2 Auditar uma consulta a dado sensível

```python
from apps.audit.interfaces import AuditAction, record

record(AuditAction.VIEW_SENSITIVE, entity_type="people.HealthRecord",
       entity_id=health.id, fields_viewed=["diagnosis"])
```

### 2.3 Classificar campos de um model

```python
class HealthRecord(BaseModel):
    diagnosis = EncryptedTextField()
    notes = models.TextField(blank=True)

    PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
        "diagnosis": DataClass.SENSITIVE,
        "notes": DataClass.SENSITIVE,
    }
```

Se um campo ficar sem classificação, `manage.py check` falha com `core.E001`.

## 3. Multi-tenancy e PgBouncer (R-A03)

| Medida | Implementação |
|---|---|
| `SET search_path` e consultas na mesma transação | `ATOMIC_REQUESTS=True`; tarefas com `TenantAtomicTask`; `on_failure` também usa `transaction.atomic` |
| `search_path` reaplicado a cada cursor | `TENANT_LIMIT_SET_CALLS=False` |
| Cursores no servidor desligados em modo transação | `DATABASE_POOL_MODE=transaction` ⇒ `DISABLE_SERVER_SIDE_CURSORS=True` |
| Cache sem vazamento entre tenants | `django_tenants.cache.make_key` como `KEY_FUNCTION` |
| Tarefas no schema de origem | `tenant-schemas-celery` (cabeçalho `_schema_name`) |
| **Prova** | `apps/core/tests/test_tenancy.py::test_search_path_isolation_under_concurrency`: 8 threads × 40 transações alternando tenants, verificando `current_schema()` e os dados lidos |

## 4. Auditoria append-only

- A tabela `audit_entry` é **particionada por mês** (`PARTITION BY RANGE (occurred_at)`).
- Uma partição padrão só recebe linhas se a manutenção falhar.
- Partições futuras: 3 meses à frente, garantidas na migração, pelo beat a cada 6 h e pelo comando `ensure_audit_partitions`.
- UPDATE e DELETE são bloqueados por gatilho no banco (`audit_entry_block_mutation`), com o erro "somente inserção".
- `changes` mascara campos `RESTRICTED` e `SENSITIVE` (`"***"`), registrando apenas que mudaram.

## 5. Decisões de implementação deste ciclo

| Decisão | Motivo |
|---|---|
| Gatilho append-only em SQL na migração, e não `django-pgtrigger` | Tabela particionada criada por SQL; menos uma dependência; comportamento testado diretamente |
| `User.email` com `unique=True`, além da unicidade sem diferenciar maiúsculas | Exigência do Django para `USERNAME_FIELD` (`auth.E003`); corrigido também em [identity.md](../dados/modulos/identity.md) |
| `AuditEntry.ActorType.ANONYMOUS` | Registrar falhas de login e acessos negados antes da autenticação |
| Schema OpenAPI exige autenticação (exceto no ambiente local) | O drf-spectacular serve o schema sem autenticação por padrão; detectado em teste |
| `/healthz` e `/readyz` em middleware antes do `TenantMainMiddleware` | O balanceador chama pelo IP, sem domínio de tenant |
| Apenas os models de `platform` e `identity` necessários (`Plan`, `Module`, `Tenant`, `Domain`, `User`) | `AUTH_USER_MODEL` e `TENANT_MODEL` precisam existir na primeira migração; o restante segue no C1B |

## 6. Execução

### Com Docker (recomendado)

```bash
cp .env.example .env          # preencha FIELD_ENCRYPTION_KEYS e PII_HMAC_KEY
docker compose -f infra/compose/docker-compose.yml up --build
docker compose -f infra/compose/docker-compose.yml exec api pytest
```

A API acessa o banco pelo PgBouncer em modo transação, como em produção.

### Sem Docker

```bash
cd backend
uv sync --extra dev                    # ou: python -m venv .venv && pip install -e ".[dev]"
export DJANGO_SETTINGS_MODULE=config.settings.test
pytest -m "not postgres"               # sem banco
DATABASE_URL=postgres://... pytest     # com PostgreSQL 16
```

### Verificações do CI

| Verificação | Comando |
|---|---|
| Lint e formatação | `ruff check . && ruff format --check .` |
| Tipos | `mypy .` (modo estrito) |
| Fronteiras | `lint-imports` |
| Checks (inclui LGPD) | `python manage.py check` |
| Migrações | `python manage.py makemigrations --check --dry-run` |
| Dicionário | `python manage.py generate_data_dictionary --check` |
| Testes | `pytest --cov --cov-fail-under=85` |
| PgBouncer | `pytest -m pgbouncer`, 5 vezes, com `DATABASE_URL` no PgBouncer |

### Variáveis de ambiente

| Variável | Obrigatória | Descrição |
|---|---|---|
| `DJANGO_SECRET_KEY` | sim | Chave do Django |
| `DATABASE_URL` | sim | PostgreSQL 16 (ou PgBouncer) |
| `DATABASE_POOL_MODE` | não | `session` (padrão) ou `transaction` (PgBouncer) |
| `REDIS_URL`, `CELERY_BROKER_URL` | não | Cache e broker |
| `FIELD_ENCRYPTION_KEYS` | sim | Chaves Fernet separadas por vírgula; a primeira cifra |
| `PII_HMAC_KEY` | sim | Chave do HMAC de identificadores |
| `AUDIT_PARTITION_MONTHS_AHEAD` | não | Padrão 3 |
| `OUTBOX_SWEEP_SECONDS` | não | Padrão 30 |
| `LOG_LEVEL` | não | Padrão `INFO` |

## 7. Checklist de verificação manual

- [ ] `docker compose up` sobe postgres, pgbouncer, redis, api, worker e beat.
- [ ] `curl localhost:8010/healthz` retorna `{"status": "ok"}`, e `/readyz` retorna `database: ok`.
- [ ] Logs da API em JSON, com `request_id`, sem e-mail ou CPF em claro.
- [ ] `UPDATE audit_entry ...` no psql de um tenant falha com "somente inserção".
