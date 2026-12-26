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
        # Exige também a permissão da consulta: inadimplência ou parcelas (RN-LGPD-006).
        "finance.report.export",
        "Exportar a inadimplência e as parcelas (Excel e PDF)",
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
]
