"""Fluxo de autenticação pela API (RF-IAM-001 a 004, 008, 010; RN-IAM-002 a 004, 007)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pyotp
import pytest
from django.core import mail
from django.test import override_settings
from django.utils import timezone

from apps.audit.models import AuditEntry
from apps.identity.models import TenantMembership
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres

LOGIN = "/api/v1/auth/login/"


# Senhas fictícias de teste; o gitleaks as confunde com segredos (falso positivo marcado na linha).
NEW_PASSWORD = "Senha-Nova-Forte-1"  # gitleaks:allow (senha fictícia de teste)
OTHER_PASSWORD = "Outra-Senha-Forte-77"  # gitleaks:allow (senha fictícia de teste)


def _login(api: Any, host: str, login: str, password: str = DEFAULT_PASSWORD) -> Any:
    return api.post(LOGIN, {"login": login, "password": password}, format="json", HTTP_HOST=host)


def _bearer(api: Any, path: str, host: str, access: str, method: str = "get", **kwargs: Any) -> Any:
    return getattr(api, method)(path, HTTP_HOST=host, HTTP_AUTHORIZATION=f"Bearer {access}", format="json", **kwargs)


def test_login_without_mfa_role_issues_tenant_tokens(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha, roles=("teacher",))
    response = _login(api, tenant_host(alpha), user.email)
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["status"] == "authenticated"
    assert body["session"]["context"] == "tenant"
    assert body["session"]["tenant"]["slug"] == alpha.slug
    session = _bearer(api, "/api/v1/auth/session/", tenant_host(alpha), body["access"])
    assert session.status_code == 200
    assert session.json()["user"]["email"] == user.email


def test_invalid_password_is_generic_and_audited(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha)
    wrong = _login(api, tenant_host(alpha), user.email, "senha-errada")
    unknown = _login(api, tenant_host(alpha), "ninguem@example.com", "senha-errada")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["code"] == unknown.json()["code"] == "invalid_credentials"
    from django_tenants.utils import schema_context

    with schema_context(alpha.schema_name):
        assert AuditEntry.objects.filter(action="login_failed", entity_id=user.id).exists()


def test_lockout_after_five_failures_notifies_owner(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha)
    for _ in range(5):
        assert _login(api, tenant_host(alpha), user.email, "errada").status_code == 401
    locked = _login(api, tenant_host(alpha), user.email)  # senha correta, mas bloqueado
    assert locked.status_code == 429
    assert locked.json()["code"] == "login_locked"
    assert any("bloqueado" in m.subject for m in mail.outbox)


def test_login_by_cpf(tenants: list[Any], make_member: Any, api: Any) -> None:
    from apps.core.crypto import pii_hmac

    alpha, _ = tenants
    user = make_member(alpha)
    user.cpf_hmac = pii_hmac("52998224725")
    user.save(update_fields=["cpf_hmac"])
    response = _login(api, tenant_host(alpha), "529.982.247-25")
    assert response.status_code == 200
    assert response.json()["status"] == "authenticated"


def test_mfa_required_role_forces_setup_then_verify(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha, roles=("admin",))
    host = tenant_host(alpha)

    first = _login(api, host, user.email).json()
    assert first["status"] == "mfa_setup_required"  # RN-IAM-003
    setup = api.post(
        "/api/v1/auth/mfa/setup/", {"preauth_token": first["preauth_token"]}, format="json", HTTP_HOST=host
    )
    assert setup.status_code == 200
    assert setup.json()["qr_svg"].startswith("<svg")
    secret = setup.json()["secret"]
    confirm = api.post(
        "/api/v1/auth/mfa/confirm/",
        {"preauth_token": first["preauth_token"], "code": pyotp.TOTP(secret).now()},
        format="json",
        HTTP_HOST=host,
    ).json()
    assert confirm["status"] == "authenticated"
    assert len(confirm["recovery_codes"]) == 10
    assert confirm["session"]["amr"] == ["pwd", "otp"]

    # Novo login: agora pede o código; o mesmo código (mesmo passo) não é aceito de novo.
    second = _login(api, host, user.email).json()
    assert second["status"] == "mfa_required"
    replay = api.post(
        "/api/v1/auth/mfa/verify/",
        {"preauth_token": second["preauth_token"], "code": pyotp.TOTP(secret).now()},
        format="json",
        HTTP_HOST=host,
    )
    assert replay.status_code == 401
    assert replay.json()["code"] == "mfa_invalid_code"
    ok = api.post(
        "/api/v1/auth/mfa/verify/",
        {"preauth_token": second["preauth_token"], "code": next_totp(secret)},
        format="json",
        HTTP_HOST=host,
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "authenticated"
    # O token de pré-autenticação é de uso único.
    again = api.post(
        "/api/v1/auth/mfa/verify/",
        {"preauth_token": second["preauth_token"], "code": confirm["recovery_codes"][0]},
        format="json",
        HTTP_HOST=host,
    )
    assert again.json()["code"] == "preauth_invalid"


def test_recovery_code_is_single_use(tenants: list[Any], make_member: Any, api: Any) -> None:
    from apps.identity.services import mfa

    alpha, _ = tenants
    user = make_member(alpha, roles=("teacher",))
    setup = mfa.start_setup(user)
    codes = mfa.confirm_setup(user, pyotp.TOTP(setup.secret).now())
    host = tenant_host(alpha)
    for expected in (200, 401):
        token = _login(api, host, user.email).json()["preauth_token"]
        response = api.post(
            "/api/v1/auth/mfa/verify/", {"preauth_token": token, "code": codes[0]}, format="json", HTTP_HOST=host
        )
        assert response.status_code == expected
    assert mfa.remaining_recovery_codes(user) == 9


def test_token_from_other_tenant_is_rejected(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, beta = tenants
    user = make_member(alpha)
    make_member(beta, user=user)
    access = _login(api, tenant_host(alpha), user.email).json()["access"]
    response = _bearer(api, "/api/v1/auth/session/", tenant_host(beta), access)
    assert response.status_code == 401
    assert response.json()["code"] == "token_tenant_mismatch"


def test_x_tenant_header_on_internal_host_is_bound_to_token(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, beta = tenants
    user = make_member(alpha)
    body = api.post(
        LOGIN,
        {"login": user.email, "password": DEFAULT_PASSWORD},
        format="json",
        HTTP_HOST="api",
        HTTP_X_TENANT=alpha.slug,
    ).json()
    assert body["status"] == "authenticated"
    ok = api.get(
        "/api/v1/auth/session/",
        HTTP_HOST="api",
        HTTP_X_TENANT=alpha.slug,
        HTTP_AUTHORIZATION=f"Bearer {body['access']}",
    )
    assert ok.status_code == 200
    forged = api.get(
        "/api/v1/auth/session/", HTTP_HOST="api", HTTP_X_TENANT=beta.slug, HTTP_AUTHORIZATION=f"Bearer {body['access']}"
    )
    assert forged.status_code == 401


def test_refresh_rotates_and_old_refresh_is_revoked(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha)
    host = tenant_host(alpha)
    tokens = _login(api, host, user.email).json()
    rotated = api.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json", HTTP_HOST=host)
    assert rotated.status_code == 200
    assert rotated.json()["refresh"] != tokens["refresh"]
    reused = api.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json", HTTP_HOST=host)
    assert reused.status_code == 401


def test_membership_suspension_revokes_sessions_immediately(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha)
    host = tenant_host(alpha)
    tokens = _login(api, host, user.email).json()
    assert _bearer(api, "/api/v1/auth/session/", host, tokens["access"]).status_code == 200
    TenantMembership.objects.filter(user=user, tenant=alpha).update(status="suspended")
    from django.core.cache import caches

    caches["global"].clear()  # update() não dispara sinais; o service usa save() (ver test_rbac)
    response = _bearer(api, "/api/v1/auth/session/", host, tokens["access"])
    assert response.status_code == 401
    assert response.json()["code"] == "session_revoked"
    refresh = api.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json", HTTP_HOST=host)
    assert refresh.status_code == 401


def test_logout_all_invalidates_access_tokens(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha)
    host = tenant_host(alpha)
    tokens = _login(api, host, user.email).json()
    assert _bearer(api, "/api/v1/auth/logout-all/", host, tokens["access"], method="post").status_code == 204
    assert _bearer(api, "/api/v1/auth/session/", host, tokens["access"]).status_code == 401
    refresh = api.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json", HTTP_HOST=host)
    assert refresh.status_code == 401


def test_logout_revokes_refresh(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha)
    host = tenant_host(alpha)
    tokens = _login(api, host, user.email).json()
    out = _bearer(
        api, "/api/v1/auth/logout/", host, tokens["access"], method="post", data={"refresh": tokens["refresh"]}
    )
    assert out.status_code == 204
    assert (
        api.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json", HTTP_HOST=host).status_code
        == 401
    )


def test_logout_ends_every_token_of_that_session_only(tenants: list[Any], make_member: Any, api: Any) -> None:
    """Quem copiou o token não continua dentro até ele vencer (ASVS 7.4.1); a outra sessão da pessoa segue."""
    alpha, _ = tenants
    user = make_member(alpha)
    host = tenant_host(alpha)
    session = "/api/v1/auth/session/"
    first, phone = (_login(api, host, user.email).json() for _ in range(2))
    renewed = api.post("/api/v1/auth/refresh/", {"refresh": first["refresh"]}, format="json", HTTP_HOST=host).json()
    out = _bearer(
        api, "/api/v1/auth/logout/", host, renewed["access"], method="post", data={"refresh": renewed["refresh"]}
    )
    assert out.status_code == 204
    for old in (first["access"], renewed["access"]):
        assert _bearer(api, session, host, old).json()["code"] == "session_revoked"
    assert _bearer(api, session, host, phone["access"]).status_code == 200


def test_user_without_active_role_cannot_enter(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha, roles=())
    response = _login(api, tenant_host(alpha), user.email)
    assert response.status_code == 403
    assert response.json()["code"] == "no_active_role"  # RN-IAM-005


def test_public_login_offers_tenant_selection(tenants: list[Any], make_member: Any, api: Any) -> None:
    from django.conf import settings

    alpha, beta = tenants
    user = make_member(alpha)
    make_member(beta, user=user)
    console = settings.ALVORVIA_CONSOLE_HOST
    body = _login(api, console, user.email).json()
    assert body["status"] == "select_tenant"
    targets = {o["target"] for o in body["options"]}
    assert targets == {f"tenant:{alpha.id}", f"tenant:{beta.id}"}
    chosen = api.post(
        "/api/v1/auth/select-tenant/",
        {"preauth_token": body["preauth_token"], "target": f"tenant:{beta.id}"},
        format="json",
        HTTP_HOST=console,
    ).json()
    assert chosen["status"] == "authenticated"
    assert chosen["session"]["tenant"]["id"] == str(beta.id)
    # O token é do tenant escolhido: vale no host dele e não no Console.
    assert _bearer(api, "/api/v1/auth/session/", tenant_host(beta), chosen["access"]).status_code == 200
    assert _bearer(api, "/api/v1/auth/session/", console, chosen["access"]).status_code == 401


def test_password_reset_flow(tenants: list[Any], make_member: Any, api: Any) -> None:
    import re

    alpha, _ = tenants
    user = make_member(alpha)
    host = tenant_host(alpha)
    tokens = _login(api, host, user.email).json()
    assert (
        api.post("/api/v1/auth/password/forgot/", {"login": user.email}, format="json", HTTP_HOST=host).status_code
        == 202
    )
    assert (
        api.post("/api/v1/auth/password/forgot/", {"login": "x@example.com"}, format="json", HTTP_HOST=host).status_code
        == 202
    )
    assert len(mail.outbox) == 1
    match = re.search(r"uid=([^&\s]+)&token=([^\s]+)", mail.outbox[0].body)
    assert match is not None and f"{alpha.slug}.alvorvia" in mail.outbox[0].body
    uid, token = match.groups()
    payload = {"uid": uid, "token": token, "new_password": OTHER_PASSWORD}
    assert api.post("/api/v1/auth/password/reset/", payload, format="json", HTTP_HOST=host).status_code == 204
    reused = api.post("/api/v1/auth/password/reset/", payload, format="json", HTTP_HOST=host)
    assert reused.status_code == 422 and reused.json()["code"] == "token_invalid"
    # Sessões anteriores foram encerradas (RN-IAM-004) e a nova senha funciona.
    assert _bearer(api, "/api/v1/auth/session/", host, tokens["access"]).status_code == 401
    assert _login(api, host, user.email, OTHER_PASSWORD).status_code == 200


def test_password_reset_expired_token_is_distinguished(tenants: list[Any], make_member: Any) -> None:
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    from apps.core.exceptions import DomainError
    from apps.identity.services.accounts import reset_password, reset_tokens

    alpha, _ = tenants
    user = make_member(alpha)
    token = reset_tokens.make_token(user)
    with override_settings(PASSWORD_RESET_TIMEOUT=-1), pytest.raises(DomainError) as exc:
        reset_password(urlsafe_base64_encode(force_bytes(user.pk)), token, OTHER_PASSWORD)
    assert exc.value.code == "token_expired"


def test_weak_password_is_rejected_on_change(tenants: list[Any], make_member: Any, api: Any) -> None:
    alpha, _ = tenants
    user = make_member(alpha)
    host = tenant_host(alpha)
    access = _login(api, host, user.email).json()["access"]
    weak = _bearer(
        api,
        "/api/v1/auth/password/change/",
        host,
        access,
        method="post",
        data={"current_password": DEFAULT_PASSWORD, "new_password": "123456"},
    )
    assert weak.status_code == 422
    assert "new_password" in weak.json()["errors"]


def test_invitation_acceptance_activates_membership(tenants: list[Any], api: Any) -> None:
    import re

    from apps.identity.interfaces import invite_user

    alpha, _ = tenants
    user_id = invite_user(alpha.id, "Convidada@Example.com", "Convidada", invited_by=None)
    assert len(mail.outbox) == 1
    token = re.search(r"token=([^\s]+)", mail.outbox[0].body).group(1)  # type: ignore[union-attr]
    response = api.post(
        "/api/v1/auth/invitations/accept/",
        {"token": token, "password": NEW_PASSWORD},
        format="json",
        HTTP_HOST=tenant_host(alpha),
    )
    assert response.status_code == 204
    membership = TenantMembership.objects.get(user_id=user_id, tenant=alpha)
    assert membership.status == "active" and membership.activated_at <= timezone.now()
    again = api.post(
        "/api/v1/auth/invitations/accept/",
        {"token": token, "password": "x"},
        format="json",
        HTTP_HOST=tenant_host(alpha),
    )
    assert again.status_code == 401


def test_platform_staff_needs_mfa_for_console(tenants: list[Any], api: Any) -> None:
    from django.conf import settings

    from apps.identity.models import User

    staff = User.objects.create_user(
        "equipe@alvorvia.test", DEFAULT_PASSWORD, display_name="Equipe", is_platform_staff=True
    )
    console = settings.ALVORVIA_CONSOLE_HOST
    assert _login(api, console, staff.email).json()["status"] == "mfa_setup_required"
    secret = enable_mfa(staff)
    token = _login(api, console, staff.email).json()["preauth_token"]
    body = api.post(
        "/api/v1/auth/mfa/verify/",
        {"preauth_token": token, "code": next_totp(secret)},
        format="json",
        HTTP_HOST=console,
    ).json()
    assert body["status"] == "authenticated"
    assert body["session"]["context"] == "platform"


def test_mfa_can_be_disabled_only_by_setting(tenants: list[Any], make_member: Any, api: Any, settings: Any) -> None:
    """``MFA_ENFORCED=False`` (só no ambiente local) dispensa a ativação obrigatória do MFA."""
    from apps.identity.models import User

    settings.MFA_ENFORCED = False
    alpha, _ = tenants
    admin = make_member(alpha, roles=("admin",))
    body = _login(api, tenant_host(alpha), admin.email).json()
    assert body["status"] == "authenticated"
    assert body["session"]["amr"] == ["pwd"]

    staff = User.objects.create_user(
        "equipe-sem-mfa@alvorvia.test", DEFAULT_PASSWORD, display_name="Equipe", is_platform_staff=True
    )
    console = settings.ALVORVIA_CONSOLE_HOST
    session = _login(api, console, staff.email).json()
    assert session["status"] == "authenticated"
    me = _bearer(api, "/api/v1/platform/me/", console, session["access"])
    assert me.status_code == 200


def test_production_settings_always_enforce_mfa() -> None:
    source = (Path(__file__).resolve().parents[3] / "config" / "settings" / "production.py").read_text(encoding="utf-8")
    assert "MFA_ENFORCED = True" in source
