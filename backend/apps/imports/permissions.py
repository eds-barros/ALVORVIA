"""Permissões do módulo imports (matriz em docs/seguranca/matriz-permissoes.md).

Proposta A VALIDAR: Administrador e Secretaria importam cadastros na implantação (T-180, T-181); saldos em
aberto, só o Administrador e o Financeiro (RF-IMP-003); matrículas em vigor, só o Administrador (RF-IMP-006).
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
    PermissionDef(
        # Sem perfil padrão além do Administrador: a matrícula entra ativa, sem documentos, contrato ou parcelas.
        "imports.enrollment.manage",
        "Importar matrículas em vigor de outro sistema",
        roles=(),
    ),
]
