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
        "finance.delinquency.view",
        "Consultar a inadimplência",
        roles=("director", "finance"),
    ),
    PermissionDef(
        # Exige também a permissão da consulta: inadimplência, parcelas ou contas a pagar (RN-LGPD-006).
        "finance.report.export",
        "Exportar a inadimplência, as parcelas e as contas a pagar (Excel e PDF)",
        is_sensitive=True,
        roles=("director", "finance"),
    ),
    PermissionDef(
        "finance.dunning.manage",
        "Configurar a régua de cobrança e enviar lembretes",
        roles=("finance",),
    ),
    PermissionDef(
        # Sem perfil padrão além do Administrador: quem troca a chave decide a conta que recebe.
        "finance.gateway.manage",
        "Configurar o gateway de pagamento",
        roles=(),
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
    PermissionDef(
        "finance.payable.view",
        "Consultar as contas a pagar e os fornecedores",
        roles=("director", "finance"),
    ),
    PermissionDef(
        "finance.payable.manage",
        "Lançar, alterar, cancelar e registrar o pagamento de contas; cadastrar fornecedores e categorias",
        roles=("finance",),
    ),
    PermissionDef(
        "finance.payable.approve",
        "Aprovar contas a pagar acima da alçada",
        roles=("director",),
    ),
    PermissionDef(
        "finance.cashflow.view",
        "Consultar o fluxo de caixa",
        roles=("director", "finance"),
    ),
]
