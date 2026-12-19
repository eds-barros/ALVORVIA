"""Permissões do módulo access (matriz em docs/seguranca/matriz-permissoes.md)."""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef("access.user.view", "Consultar usuários e perfis atribuídos", roles=("secretary", "support")),
    PermissionDef("access.user.manage", "Convidar, desativar usuários e atribuir perfis"),
    PermissionDef("access.role.view", "Consultar perfis e permissões", roles=("secretary", "support")),
    PermissionDef("access.role.manage", "Criar e alterar perfis personalizados"),
    PermissionDef("access.support_grant.manage", "Autorizar e revogar o acesso temporário do suporte"),
]
