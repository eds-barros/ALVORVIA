"""Cadastro e provisionamento de tenant (RF-PLT-001, RF-PLT-002) e ciclo de vida (RN-PLT-004)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any

import pytest
from django.core import mail
from django.db import connection
from django_tenants.utils import schema_context

from apps.core.exceptions import ConflictError, DomainError
from apps.platform.models import Domain, Plan, Tenant
from apps.platform.services.tenants import NewTenant, change_status, create_tenant, provision_tenant

pytestmark = pytest.mark.postgres

CNPJ_NUMERIC = "11222333000181"
CNPJ_ALNUM = "12ABC34501DE35"


def _new(slug: str, cnpj: str = CNPJ_NUMERIC) -> NewTenant:
    return NewTenant(
        slug=slug,
        display_name="Escola Gama",
        legal_name="Mantenedora Gama Ltda",
        cnpj=cnpj,
        plan_code="teste",
        contact_email="contato@gama.test",
        admin_email="diretora@gama.test",
        admin_name="Diretora Gama",
    )


def _schema_exists(name: str) -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM information_schema.schemata WHERE schema_name = %s", [name])
        return cursor.fetchone() is not None


def _drop(name: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute(f'DROP SCHEMA IF EXISTS "{name}" CASCADE')


def test_provisioning_creates_schema_roles_and_invites_admin(tenants: list[Any]) -> None:
    from apps.access.models import Role, RoleAssignment
    from apps.identity.models import TenantMembership, User

    try:
        tenant = create_tenant(_new("gama"), enqueue=False)
        assert tenant.status == Tenant.Status.PROVISIONING
        assert Domain.objects.filter(tenant=tenant, domain="gama.alvorvia.com.br").exists()
        tenant = provision_tenant(tenant.id, "diretora@gama.test", "Diretora Gama")
        assert tenant.status == Tenant.Status.ONBOARDING
        assert _schema_exists("t_gama")
        admin = User.objects.get(email="diretora@gama.test")
        assert TenantMembership.objects.get(user=admin, tenant=tenant).status == "invited"
        with schema_context("t_gama"):
            assert Role.objects.filter(code="admin", is_system=True).exists()
            assert RoleAssignment.objects.filter(user_id=admin.id, role__code="admin").exists()
        assert any("Escola Gama" in m.subject for m in mail.outbox)
        # Idempotente: um segundo processamento não refaz nada.
        assert provision_tenant(tenant.id, "diretora@gama.test", "Diretora Gama").status == Tenant.Status.ONBOARDING
    finally:
        _drop("t_gama")


def test_provisioning_failure_drops_schema_and_marks_failed(
    tenants: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    from apps.core import ports

    class Broken:
        def seed_tenant(self) -> None:
            raise RuntimeError("falha simulada")

    monkeypatch.setattr(ports, "_tenant_access", Broken())
    try:
        tenant = create_tenant(_new("delta", CNPJ_ALNUM), enqueue=False)
        with pytest.raises(RuntimeError):
            provision_tenant(tenant.id, "a@delta.test", "Admin")
        tenant.refresh_from_db()
        assert tenant.status == Tenant.Status.FAILED
        assert not _schema_exists("t_delta")
    finally:
        _drop("t_delta")


def test_conflicts_and_validation(tenants: list[Any]) -> None:
    alpha, _ = tenants
    with pytest.raises(ConflictError) as exc:
        create_tenant(_new(alpha.slug), enqueue=False)
    assert exc.value.code == "tenant_domain_conflict"
    with pytest.raises(DomainError) as exc:
        create_tenant(_new("omega", "11222333000180"), enqueue=False)
    assert exc.value.code == "invalid_cnpj"
    with pytest.raises(DomainError) as exc:
        create_tenant(replace(_new("omega"), plan_code="inexistente"), enqueue=False)
    assert exc.value.code == "plan_not_found"
    assert Plan.objects.filter(code="teste").exists()


def test_status_transitions(tenants: list[Any]) -> None:
    alpha, _ = tenants
    tenant = change_status(alpha.id, Tenant.Status.SUSPENDED, reason="inadimplência")
    assert tenant.suspended_at is not None
    with pytest.raises(DomainError) as exc:
        change_status(alpha.id, Tenant.Status.CANCELLED, reason="pedido do cliente")
    assert exc.value.code == "retention_required"
    tenant = change_status(alpha.id, Tenant.Status.CANCELLED, reason="pedido", data_retention_until=date(2031, 12, 31))
    assert tenant.status == Tenant.Status.CANCELLED
    with pytest.raises(DomainError) as exc:
        change_status(alpha.id, Tenant.Status.ACTIVE, reason="volta")
    assert exc.value.code == "invalid_status_transition"


def test_provision_command_and_task(tenants: list[Any]) -> None:
    import io

    from django.core.management import call_command
    from django.core.management.base import CommandError

    from apps.platform.tasks import provision_tenant_task

    out = io.StringIO()
    try:
        call_command(
            "provision_tenant",
            "--slug",
            "zeta",
            "--name",
            "Escola Zeta",
            "--legal-name",
            "Zeta Ltda",
            "--cnpj",
            CNPJ_NUMERIC,
            "--plan",
            "teste",
            "--contact-email",
            "c@zeta.test",
            "--admin-email",
            "a@zeta.test",
            "--admin-name",
            "Admin Zeta",
            stdout=out,
        )
        assert "onboarding" in out.getvalue()
        tenant = Tenant.objects.get(slug="zeta")
        # A tarefa é idempotente para tenants já provisionados.
        assert provision_tenant_task.delay(str(tenant.id), "a@zeta.test", "Admin").get() == "onboarding"
        with pytest.raises(CommandError):
            call_command("provision_tenant", "--slug", "zeta2", "--admin-email", "a@z.test", "--admin-name", "A")
    finally:
        _drop("t_zeta")


def test_create_demo_tenant(tenants: list[Any], settings: Any) -> None:
    from django.core.management import call_command
    from django.core.management.base import CommandError

    args = ("create_demo_tenant", "demo", "Escola Demo", "direcao@demo.test", "Direção Exemplo")
    settings.ENVIRONMENT = "prod"
    with pytest.raises(CommandError):
        call_command(*args)
    assert not Tenant.objects.filter(slug="demo").exists()

    settings.ENVIRONMENT = "homologation"
    try:
        call_command(*args)
        tenant = Tenant.objects.get(slug="demo")
        assert tenant.status == Tenant.Status.ONBOARDING
        assert tenant.legal_name == "Escola Demo"
        assert Plan.objects.get(code="demonstracao").modules.exists()
    finally:
        _drop("t_demo")
