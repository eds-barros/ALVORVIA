"""Portas entre apps do schema public e apps de tenant (ADR-0024).

A regra 3 de dependências (estrutura-apps §4) proíbe que ``platform`` e ``identity`` importem
apps de tenant. Quando precisam de uma informação do tenant (ex.: se os perfis do usuário exigem
MFA), chamam uma porta declarada aqui; o app de tenant registra a implementação no ``ready()``.

A porta é resolvida em tempo de execução e falha de forma explícita se não houver implementação,
o que evita decisões de segurança silenciosamente permissivas.
"""

from __future__ import annotations

import uuid
from typing import Protocol

from django.core.exceptions import ImproperlyConfigured


class TenantAccessPort(Protocol):
    """Consultas e ações de autorização executadas no schema do tenant corrente."""

    def seed_tenant(self) -> None:
        """Sincroniza o catálogo de permissões e cria os perfis padrão no schema corrente."""

    def grant_admin_role(self, user_id: uuid.UUID) -> None:
        """Atribui o perfil Administrador (todas as unidades) ao usuário no schema corrente."""

    def requires_mfa(self, user_id: uuid.UUID) -> bool:
        """Indica se algum perfil ativo do usuário no tenant corrente exige MFA (RN-IAM-003)."""

    def has_active_role(self, user_id: uuid.UUID) -> bool:
        """Indica se o usuário possui ao menos um perfil vigente no tenant corrente (RN-IAM-005)."""

    def is_admin(self, user_id: uuid.UUID) -> bool:
        """Indica se o usuário possui o perfil Administrador vigente no tenant corrente."""

    def revoke_all_roles(self, user_id: uuid.UUID) -> None:
        """Remove todas as atribuições do usuário no tenant corrente (desativação do vínculo)."""


_tenant_access: TenantAccessPort | None = None


def register_tenant_access(implementation: TenantAccessPort) -> None:
    """Registra a implementação da porta (chamado pelo app ``access``)."""
    global _tenant_access  # noqa: PLW0603 (registro único na inicialização)
    _tenant_access = implementation


def tenant_access() -> TenantAccessPort:
    """Implementação registrada da porta de autorização do tenant."""
    if _tenant_access is None:
        raise ImproperlyConfigured("Porta TenantAccessPort sem implementação (app access não instalado?).")
    return _tenant_access
