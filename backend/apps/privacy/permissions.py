"""Permissões do módulo privacy (matriz em docs/seguranca/matriz-permissoes.md).

Valem só com escopo de todas as unidades: o cadastro de pessoas é único na instituição (RN-CAD-008) e o
relatório do titular reúne dados de todas elas.
"""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "privacy.request.manage",
        "Atender pedidos de titulares, inclusive ler e entregar o relatório completo dos dados",
        is_sensitive=True,
        roles=("dpo",),
    ),
    PermissionDef(
        "privacy.consent.manage",
        "Publicar termos de consentimento e consultar quem aceitou",
        is_sensitive=True,
        roles=("dpo",),
    ),
]
