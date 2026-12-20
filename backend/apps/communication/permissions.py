"""Permissões do módulo communication (matriz em docs/seguranca/matriz-permissoes.md).

Proposta A VALIDAR: Direção/Coordenação e Secretaria redigem e publicam comunicados (escopo por
unidade); Administrador mantém os modelos de mensagem. Ler a própria caixa de entrada e ajustar as
próprias preferências não exige permissão: basta ser membro ativo do tenant.
"""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "communication.announcement.view",
        "Consultar comunicados enviados e o acompanhamento de leitura",
        roles=("director", "secretary"),
    ),
    PermissionDef(
        "communication.announcement.manage",
        "Redigir, publicar e arquivar comunicados",
        roles=("director", "secretary"),
    ),
    PermissionDef(
        "communication.template.manage",
        "Manter modelos de mensagem de e-mail e push",
        roles=("director",),
    ),
]
