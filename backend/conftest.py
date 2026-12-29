"""Configuração global do pytest.

Testes que usam banco devem ser marcados com ``@pytest.mark.postgres``. Localmente, sem
PostgreSQL, rode ``pytest -m "not postgres"``; no Docker Compose e no CI rodam todos.
"""

from __future__ import annotations

from typing import Any

import pytest


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Garante que todo teste que pede banco esteja marcado como ``postgres``."""
    for item in items:
        if item.get_closest_marker("django_db") and not item.get_closest_marker("postgres"):
            item.add_marker(pytest.mark.postgres)


@pytest.fixture(autouse=True, scope="session")
def _flush_with_cascade() -> Any:
    """O ``flush`` dos testes transacionais precisa de ``TRUNCATE ... CASCADE``.

    Tabelas dos schemas de tenant (ex.: ``access_role_assignment``) referenciam
    ``identity_user`` no public; sem CASCADE, o PostgreSQL recusa truncar o public.
    """
    from django.db.backends.postgresql.operations import DatabaseOperations

    original = DatabaseOperations.sql_flush

    def sql_flush(
        self: Any, style: Any, tables: Any, *, reset_sequences: bool = False, allow_cascade: bool = False
    ) -> Any:
        return original(self, style, tables, reset_sequences=reset_sequences, allow_cascade=True)

    DatabaseOperations.sql_flush = sql_flush  # type: ignore[method-assign]
    yield
    DatabaseOperations.sql_flush = original  # type: ignore[method-assign]


# ------------------------------------------------------------------ tenants de teste (exigem PostgreSQL)

TEST_SCHEMAS = ("t_alpha", "t_beta")


@pytest.fixture
def tenants(transactional_db: None) -> list[Any]:
    """Dois tenants com schemas migrados.

    Os schemas são criados uma vez e reaproveitados; as linhas do schema public são recriadas
    a cada teste, pois o ``flush`` dos testes transacionais limpa o public.
    """
    from decimal import Decimal
    from importlib import import_module

    from apps.platform.models import Domain, Module, Plan, Tenant

    # O flush dos testes transacionais apaga os dados semeados por migração no public.
    seeds = ("0003_seed_module_catalog", "0004_supplies_module")
    modules = [m for seed in seeds for m in import_module(f"apps.platform.migrations.{seed}").MODULES]
    for code, name, description, is_core in modules:
        Module.objects.update_or_create(
            code=code, defaults={"name": name, "description": description, "is_core": is_core}
        )

    plan, _ = Plan.objects.get_or_create(
        code="teste", defaults={"name": "Teste", "max_active_students": 100, "monthly_price": Decimal("0")}
    )
    result = []
    for index, schema in enumerate(TEST_SCHEMAS):
        tenant, _ = Tenant.objects.get_or_create(
            schema_name=schema,
            defaults={
                "slug": schema.replace("_", ""),
                "display_name": schema,
                "legal_name": schema,
                "cnpj": f"{index:014d}",
                "plan": plan,
                "contact_email": f"{schema}@example.com",
                "status": Tenant.Status.ACTIVE,
            },
        )
        tenant.create_schema(check_if_exists=True, verbosity=0)
        _reset_tenant_schema(schema)
        Domain.objects.get_or_create(
            domain=f"{tenant.slug}.alvorvia.test", defaults={"tenant": tenant, "is_primary": True}
        )
        result.append(tenant)
    return result


def _reset_tenant_schema(schema: str) -> None:
    """Esvazia as tabelas do schema do tenant e ressincroniza o catálogo de permissões.

    O ``flush`` dos testes transacionais só alcança o ``search_path`` corrente; sem isto, dados de
    um teste vazariam para o seguinte no mesmo schema de tenant.
    """
    from django.db import connection
    from django_tenants.utils import schema_context

    from apps.access.catalog import sync_catalog

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = %s AND tablename <> 'django_migrations'", [schema]
        )
        tables = [row[0] for row in cursor.fetchall()]
        if tables:
            names = ", ".join(f'"{schema}"."{name}"' for name in tables)
            cursor.execute(f"TRUNCATE {names} RESTART IDENTITY CASCADE")
    with schema_context(schema):
        sync_catalog()


@pytest.fixture(autouse=True)
def _clear_caches() -> Any:
    """Isola os testes: caches em memória (ids de tenant mudam a cada ``flush``) e schema da conexão."""
    from django.conf import settings
    from django.core.cache import caches
    from django.db import connection

    for alias in settings.CACHES:
        caches[alias].clear()
    yield
    # Requisições de teste deixam a conexão no schema do último tenant resolvido.
    connection.set_schema_to_public()  # type: ignore[attr-defined]


@pytest.fixture(autouse=True)
def _keep_event_handlers() -> Any:
    """Devolve os handlers de eventos ao fim do teste: os do outbox esvaziam o registro, que é global."""
    from apps.core.events import registry

    saved = {event: dict(handlers) for event, handlers in registry._registry.items()}
    yield
    registry.clear_registry()
    for event, handlers in saved.items():
        registry._registry[event].update(handlers)


def tenant_host(tenant: Any) -> str:
    """Host do tenant criado pela fixture ``tenants``."""
    return f"{tenant.slug}.alvorvia.test"


DEFAULT_PASSWORD = "Senha-Forte-2026!"


@pytest.fixture
def make_member(tenants: list[Any]) -> Any:
    """Fábrica de usuários vinculados a um tenant, com perfis atribuídos pelo sistema."""
    import uuid as _uuid

    from django.utils import timezone
    from django_tenants.utils import schema_context

    from apps.access.catalog import sync_catalog
    from apps.access.services import assign_role
    from apps.identity.models import TenantMembership, User

    for tenant in tenants:
        with schema_context(tenant.schema_name):
            sync_catalog()

    def _make(
        tenant: Any,
        *,
        roles: tuple[str, ...] = ("teacher",),
        email: str | None = None,
        password: str = DEFAULT_PASSWORD,
        status: str = "active",
        user: Any = None,
        platform_staff: bool = False,
    ) -> Any:
        if user is None:
            user = User.objects.create_user(
                email or f"u{_uuid.uuid4().hex[:10]}@example.com",
                password,
                display_name="Pessoa de Teste",
                is_platform_staff=platform_staff,
            )
        TenantMembership.objects.create(user=user, tenant=tenant, status=status, activated_at=timezone.now())
        with schema_context(tenant.schema_name):
            for role in roles:
                assign_role(user_id=user.id, role_code=role, unit_id=None, actor_id=None)
        return user

    return _make


def enable_mfa(user: Any) -> str:
    """Ativa o TOTP do usuário e devolve o segredo (o passo corrente já fica consumido)."""
    import pyotp

    from apps.identity.services import mfa

    setup = mfa.start_setup(user)
    mfa.confirm_setup(user, pyotp.TOTP(setup.secret).now())
    return setup.secret


def next_totp(secret: str) -> str:
    """Código do próximo passo (o corrente foi consumido pela ativação: antirreplay)."""
    import time

    import pyotp

    return pyotp.TOTP(secret).at(int(time.time()) + 30)


@pytest.fixture
def api() -> Any:
    """Cliente DRF."""
    from rest_framework.test import APIClient

    return APIClient()


@pytest.fixture
def count_queries() -> Any:
    """Consultas ao banco de uma chamada: prova que a lista não faz uma consulta por linha."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    def count(call: Any) -> int:
        with CaptureQueriesContext(connection) as captured:
            response = call()
        assert response.status_code == 200, response.content
        return len(captured)

    return count
