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
    PermissionDef(
        "finance.payment.manage",
        "Registrar e estornar pagamentos",
        roles=("finance",),
    ),
    PermissionDef(
        "finance.discount.grant",
        "Conceder e encerrar bolsas e descontos",
        roles=("finance",),
    ),
    PermissionDef(
        "finance.discount.approve",
        "Aprovar descontos acima da alçada",
        roles=("director",),
    ),
]
