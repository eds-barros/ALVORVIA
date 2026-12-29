"""Permissões do módulo supplies (matriz em docs/seguranca/matriz-permissoes.md, ADR-0057)."""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "supplies.stock.view",
        "Consultar o estoque, os movimentos e as requisições das unidades",
        roles=("director", "secretary", "finance"),
    ),
    PermissionDef(
        "supplies.stock.manage",
        "Cadastrar itens e locais, movimentar o estoque e atender requisições",
        roles=("secretary",),
    ),
    PermissionDef(
        "supplies.request.create",
        "Pedir material ao almoxarifado e acompanhar os próprios pedidos",
        roles=("director", "supervisor", "secretary", "finance", "teacher", "counselor", "staff"),
    ),
]
