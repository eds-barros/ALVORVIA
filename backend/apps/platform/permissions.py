"""Perfis da equipe da plataforma (docs/requisitos/perfis.md §1) e suas permissões.

Os perfis são ``django.contrib.auth.models.Group`` no schema public, atribuídos pelo
superusuário no Django admin. RN-IAM-003: toda sessão do Console exige MFA.
"""

from __future__ import annotations

from typing import Any

PLATFORM_PERMISSIONS = {
    "platform.tenant.view": "Consultar tenants",
    "platform.tenant.manage": "Cadastrar, provisionar e alterar a situação de tenants",
    "platform.plan.view": "Consultar planos e módulos",
    "platform.plan.manage": "Alterar planos e módulos por tenant",
    "platform.invoice.view": "Consultar faturas das assinaturas",
    "platform.invoice.manage": "Registrar, baixar e cancelar faturas",
    "platform.audit.view": "Consultar e exportar a trilha da plataforma",
}

PLATFORM_ROLES: dict[str, frozenset[str]] = {
    "platform_superadmin": frozenset(PLATFORM_PERMISSIONS),
    "platform_support": frozenset({"platform.tenant.view", "platform.plan.view"}),
    "platform_finance": frozenset(
        {"platform.tenant.view", "platform.plan.view", "platform.invoice.view", "platform.invoice.manage"}
    ),
}


def platform_permissions(user: Any) -> frozenset[str]:
    """Permissões da plataforma do usuário (superusuário: todas)."""
    if not getattr(user, "is_platform_staff", False) or not user.is_active:
        return frozenset()
    if user.is_superuser:
        return frozenset(PLATFORM_PERMISSIONS)
    codes: set[str] = set()
    for name in user.groups.values_list("name", flat=True):
        codes |= PLATFORM_ROLES.get(name, frozenset())
    return frozenset(codes)
