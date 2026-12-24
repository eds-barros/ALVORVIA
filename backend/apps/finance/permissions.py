"""Permissões do módulo finance (matriz em docs/seguranca/matriz-permissoes.md)."""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "finance.plan.manage",
        "Configurar os planos de pagamento",
        roles=("finance",),
    ),
    PermissionDef(
        "finance.installment.view",
        "Consultar as parcelas dos alunos",
        roles=("secretary", "finance"),
    ),
    PermissionDef(
        "finance.installment.manage",
        "Gerar, cancelar e mudar o vencimento de parcelas",
        roles=("finance",),
    ),
]
