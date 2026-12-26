"""Perfis, permissões e regras RN-IAM-005 a 007, acesso do suporte (RF-PLT-008) e isolamento."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.core import mail
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.access.models import Permission, Role, RoleAssignment
from apps.access.services import RoleInput, assign_role, create_role
from apps.core.exceptions import PermissionDeniedError
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres


def _session(api: Any, tenant: Any, user: Any, secret: str | None = None) -> str:
    host = tenant_host(tenant)
    body = api.post(
        "/api/v1/auth/login/", {"login": user.email, "password": DEFAULT_PASSWORD}, format="json", HTTP_HOST=host
    ).json()
    if body["status"] == "mfa_required":
        assert secret is not None
        body = api.post(
            "/api/v1/auth/mfa/verify/",
            {"preauth_token": body["preauth_token"], "code": next_totp(secret)},
            format="json",
            HTTP_HOST=host,
        ).json()
    assert body["status"] == "authenticated", body
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    return host


@pytest.fixture
def admin(tenants: list[Any], make_member: Any) -> tuple[Any, str]:
    user = make_member(tenants[0], roles=("admin",))
    return user, enable_mfa(user)


def test_catalog_and_default_roles_are_seeded(tenants: list[Any], make_member: Any) -> None:
    with schema_context(tenants[0].schema_name):
        codes = set(Permission.objects.values_list("code", flat=True))
        assert {"access.user.manage", "audit.entry.view"} <= codes
        roles = {r.code: r for r in Role.objects.all()}
        assert {"admin", "secretary", "teacher", "support"} <= set(roles)
        assert roles["admin"].requires_mfa and roles["secretary"].requires_mfa and not roles["teacher"].requires_mfa
        assert roles["support"].is_hidden
        # O admin recebe tudo, exceto o que o catálogo marca com admin=False (ex.: editar saúde).
        from apps.access.catalog import collect_permissions

        not_admin = {p.code for p in collect_permissions().values() if not p.admin}
        assert "people.health.manage" in not_admin
        assert set(roles["admin"].permissions.values_list("code", flat=True)) == codes - not_admin


def test_me_lists_permissions_and_modules(tenants: list[Any], admin: tuple[Any, str], api: Any) -> None:
    user, secret = admin
    host = _session(api, tenants[0], user, secret)
    body = api.get("/api/v1/access/me/", HTTP_HOST=host).json()
    assert "admin" in body["roles"]
    assert "access.user.manage" in body["permissions"]
    assert "core" in body["modules"]
    assert body["unit_scopes"]["access.user.manage"] is None


def test_teacher_cannot_list_users_and_denial_is_audited(tenants: list[Any], make_member: Any, api: Any) -> None:
    from apps.audit.models import AuditEntry

    alpha = tenants[0]
    teacher = make_member(alpha, roles=("teacher",))
    host = _session(api, alpha, teacher)
    response = api.get("/api/v1/access/users/", HTTP_HOST=host)
    assert response.status_code == 403
    assert response.json()["code"] == "permission_denied"
    with schema_context(alpha.schema_name):
        assert AuditEntry.objects.filter(action="permission_denied", actor_id=teacher.id).exists()


def test_admin_invites_user_with_role(tenants: list[Any], admin: tuple[Any, str], api: Any) -> None:
    user, secret = admin
    host = _session(api, tenants[0], user, secret)
    response = api.post(
        "/api/v1/access/users/",
        {"email": "nova@example.com", "display_name": "Nova Pessoa", "roles": [{"role": "teacher"}]},
        format="json",
        HTTP_HOST=host,
    )
    assert response.status_code == 201, response.content
    assert response.json()["status"] == "invited"
    assert [r["role"] for r in response.json()["roles"]] == ["teacher"]
    assert len(mail.outbox) == 1
    listing = api.get("/api/v1/access/users/", HTTP_HOST=host).json()["results"]
    assert {m["email"] for m in listing} >= {"nova@example.com", user.email}


def test_invite_is_all_or_nothing(tenants: list[Any], admin: tuple[Any, str], api: Any) -> None:
    from apps.identity.models import User

    user, secret = admin
    host = _session(api, tenants[0], user, secret)
    response = api.post(
        "/api/v1/access/users/",
        {"email": "falha@example.com", "display_name": "Falha", "roles": [{"role": "inexistente"}]},
        format="json",
        HTTP_HOST=host,
    )
    assert response.status_code == 404
    assert not User.objects.filter(email="falha@example.com").exists()
    assert len(mail.outbox) == 0


def test_cannot_change_own_roles(tenants: list[Any], admin: tuple[Any, str], api: Any) -> None:
    user, secret = admin
    host = _session(api, tenants[0], user, secret)
    response = api.post(f"/api/v1/access/users/{user.id}/roles/", {"role": "teacher"}, format="json", HTTP_HOST=host)
    assert response.status_code == 403
    assert response.json()["code"] == "cannot_change_own_roles"  # RN-IAM-006


def test_cannot_grant_permissions_not_owned(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha = tenants[0]
    with schema_context(alpha.schema_name):
        admin_user = make_member(alpha, roles=("admin",))
        create_role(
            RoleInput("gestor_usuarios", "Gestor de usuários", "", ["access.user.view", "access.user.manage"]),
            actor_id=admin_user.id,
        )
    manager = make_member(alpha, roles=("gestor_usuarios",))
    target = make_member(alpha, roles=("teacher",))
    host = _session(api, alpha, manager)
    response = api.post(f"/api/v1/access/users/{target.id}/roles/", {"role": "admin"}, format="json", HTTP_HOST=host)
    assert response.status_code == 403
    assert response.json()["code"] == "cannot_grant_permission"
    # Também não pode desativar quem tem mais permissões (o administrador).
    response = api.post(
        f"/api/v1/access/users/{admin_user.id}/status/", {"status": "suspended"}, format="json", HTTP_HOST=host
    )
    assert response.status_code == 403


def test_admin_assigns_counselor_without_holding_health_write(
    tenants: list[Any], admin: tuple[Any, str], make_member: Any, api: Any
) -> None:
    from apps.access.selectors import effective_access

    alpha = tenants[0]
    user, secret = admin
    host = _session(api, alpha, user, secret)
    target = make_member(alpha, roles=("teacher",))
    url = f"/api/v1/access/users/{target.id}"
    granted = api.post(f"{url}/roles/", {"role": "counselor"}, format="json", HTTP_HOST=host)
    assert granted.status_code == 201, granted.content
    with schema_context(alpha.schema_name):
        assert not effective_access(user.id).has("people.health.manage")
        assignment = RoleAssignment.objects.get(user_id=target.id, role__code="counselor")
    for status in ("suspended", "active"):  # quem atribui também administra o usuário
        response = api.post(f"{url}/status/", {"status": status}, format="json", HTTP_HOST=host)
        assert response.status_code == 204, response.content
    assert api.delete(f"{url}/roles/{assignment.id}/", HTTP_HOST=host).status_code == 204

    # A exceção não vale para perfil personalizado, para o próprio usuário, nem para quem não é administrador.
    body = {"code": "saude", "name": "Saúde", "permissions": ["people.health.manage"]}
    custom = api.post("/api/v1/access/roles/", body, format="json", HTTP_HOST=host)
    assert custom.json()["code"] == "cannot_grant_permission"
    own = api.post(f"/api/v1/access/users/{user.id}/roles/", {"role": "counselor"}, format="json", HTTP_HOST=host)
    assert own.json()["code"] == "cannot_change_own_roles"
    with schema_context(alpha.schema_name):
        everything = sorted(effective_access(user.id).permissions)
        create_role(RoleInput("quase_admin", "Quase admin", "", everything), actor_id=user.id)
    manager = make_member(alpha, roles=("quase_admin",))
    with schema_context(alpha.schema_name), pytest.raises(PermissionDeniedError):
        assign_role(user_id=target.id, role_code="counselor", unit_id=None, actor_id=manager.id)


def test_system_roles_are_immutable(tenants: list[Any], admin: tuple[Any, str], api: Any) -> None:
    user, secret = admin
    host = _session(api, tenants[0], user, secret)
    with schema_context(tenants[0].schema_name):
        teacher_id = Role.objects.get(code="teacher").id
    response = api.delete(f"/api/v1/access/roles/{teacher_id}/", HTTP_HOST=host)
    assert response.status_code == 422
    assert response.json()["code"] == "system_role_immutable"


def test_custom_role_crud(tenants: list[Any], admin: tuple[Any, str], api: Any) -> None:
    user, secret = admin
    host = _session(api, tenants[0], user, secret)
    created = api.post(
        "/api/v1/access/roles/",
        {"code": "auditor", "name": "Auditor", "permissions": ["audit.entry.view"]},
        format="json",
        HTTP_HOST=host,
    )
    assert created.status_code == 201, created.content
    role_id = created.json()["id"]
    updated = api.put(
        f"/api/v1/access/roles/{role_id}/",
        {"code": "auditor", "name": "Auditoria", "permissions": ["audit.entry.view", "audit.entry.export"]},
        format="json",
        HTTP_HOST=host,
    )
    assert updated.status_code == 200
    assert updated.json()["permissions"] == ["audit.entry.export", "audit.entry.view"]
    assert api.delete(f"/api/v1/access/roles/{role_id}/", HTTP_HOST=host).status_code == 204


def test_revoked_membership_loses_roles_and_session(
    tenants: list[Any], admin: tuple[Any, str], make_member: Any, api: Any
) -> None:
    from rest_framework.test import APIClient

    alpha = tenants[0]
    user, secret = admin
    target = make_member(alpha, roles=("teacher",))
    target_client = APIClient()
    target_host = _session(target_client, alpha, target)
    host = _session(api, alpha, user, secret)
    response = api.post(
        f"/api/v1/access/users/{target.id}/status/", {"status": "revoked"}, format="json", HTTP_HOST=host
    )
    assert response.status_code == 204
    assert target_client.get("/api/v1/auth/session/", HTTP_HOST=target_host).status_code == 401  # RN-IAM-007
    with schema_context(alpha.schema_name):
        assert not RoleAssignment.objects.filter(user_id=target.id).exists()


def test_role_data_is_isolated_between_tenants(tenants: list[Any], make_member: Any) -> None:
    alpha, beta = tenants
    user = make_member(alpha, roles=("admin",))
    with schema_context(beta.schema_name):
        assert not RoleAssignment.objects.filter(user_id=user.id).exists()
    with schema_context(alpha.schema_name):
        assert RoleAssignment.objects.filter(user_id=user.id).count() == 1


def test_support_access_requires_grant_and_is_read_only(tenants: list[Any], admin: tuple[Any, str], api: Any) -> None:
    from rest_framework.test import APIClient

    from apps.identity.models import User

    alpha = tenants[0]
    staff = User.objects.create_user(
        "suporte@alvorvia.test", DEFAULT_PASSWORD, display_name="Suporte", is_platform_staff=True
    )
    staff_secret = enable_mfa(staff)
    support_client = APIClient()
    host = tenant_host(alpha)
    denied = support_client.post(
        "/api/v1/auth/login/", {"login": staff.email, "password": DEFAULT_PASSWORD}, format="json", HTTP_HOST=host
    ).json()
    denied = support_client.post(
        "/api/v1/auth/mfa/verify/",
        {"preauth_token": denied["preauth_token"], "code": next_totp(staff_secret)},
        format="json",
        HTTP_HOST=host,
    )
    assert denied.status_code == 403 and denied.json()["code"] == "no_tenant_access"

    user, secret = admin
    _session(api, alpha, user, secret)
    grant = api.post(
        "/api/v1/access/support-grants/",
        {
            "support_email": staff.email,
            "ticket_reference": "CH-123",
            "expires_at": (timezone.now() + timedelta(hours=4)).isoformat(),
        },
        format="json",
        HTTP_HOST=host,
    )
    assert grant.status_code == 201, grant.content
    grant_id = grant.json()["id"]

    # Só há um passo TOTP livre na janela; para o segundo login, libera o antirreplay.
    import pyotp

    from apps.identity.models import TotpDevice

    TotpDevice.objects.filter(user=staff).update(last_used_step=None)
    body = support_client.post(
        "/api/v1/auth/login/", {"login": staff.email, "password": DEFAULT_PASSWORD}, format="json", HTTP_HOST=host
    ).json()
    body = support_client.post(
        "/api/v1/auth/mfa/verify/",
        {"preauth_token": body["preauth_token"], "code": pyotp.TOTP(staff_secret).now()},
        format="json",
        HTTP_HOST=host,
    ).json()
    assert body["status"] == "authenticated" and body["session"]["context"] == "support"
    support_client.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
    assert support_client.get("/api/v1/access/users/", HTTP_HOST=host).status_code == 200
    write = support_client.post(
        "/api/v1/access/roles/", {"code": "x", "name": "x", "permissions": []}, format="json", HTTP_HOST=host
    )
    assert write.status_code == 403 and write.json()["code"] == "support_read_only"

    assert api.post(f"/api/v1/access/support-grants/{grant_id}/revoke/", HTTP_HOST=host).status_code == 204
    assert support_client.get("/api/v1/access/users/", HTTP_HOST=host).status_code == 401


def test_support_grant_duration_is_limited(tenants: list[Any], admin: tuple[Any, str], api: Any) -> None:
    from apps.identity.models import User

    User.objects.create_user("suporte2@alvorvia.test", DEFAULT_PASSWORD, display_name="Suporte", is_platform_staff=True)
    user, secret = admin
    host = _session(api, tenants[0], user, secret)
    response = api.post(
        "/api/v1/access/support-grants/",
        {
            "support_email": "suporte2@alvorvia.test",
            "ticket_reference": "CH-9",
            "expires_at": (timezone.now() + timedelta(days=30)).isoformat(),
        },
        format="json",
        HTTP_HOST=host,
    )
    assert response.status_code == 422 and response.json()["code"] == "grant_too_long"
