"""Permissões do módulo imports (matriz em docs/seguranca/matriz-permissoes.md).

Proposta A VALIDAR: Administrador e Secretaria importam cadastros na implantação (T-180, T-181); saldos em
aberto, só o Administrador e o Financeiro (RF-IMP-003).
"""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "imports.job.manage",
        "Importar cadastros de sistemas legados (enviar, validar, confirmar e cancelar lotes)",
        roles=("secretary",),
    ),
    PermissionDef(
        "imports.balance.manage",
        "Importar saldos financeiros em aberto",
        roles=("finance",),
    ),
]
