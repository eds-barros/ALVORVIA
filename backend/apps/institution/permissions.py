"""Permissões do módulo institution (matriz em docs/seguranca/matriz-permissoes.md).

Origem: matriz de perfis (docs/requisitos/perfis.md §4): "Parametrização da instituição" (T/L/L) e
"Calendário acadêmico" (T/E/E/L/L/L/L/L). A reabertura de período cabe à Direção (RN-NUC-004).
"""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef("institution.unit.view", "Consultar unidades", roles=("director", "secretary")),
    PermissionDef("institution.unit.manage", "Cadastrar e alterar unidades"),
    PermissionDef("institution.parameter.view", "Consultar parâmetros", roles=("director", "secretary")),
    PermissionDef("institution.parameter.manage", "Alterar parâmetros da instituição e das unidades"),
    PermissionDef(
        "institution.calendar.view",
        "Consultar períodos letivos, etapas e calendário",
        roles=("director", "supervisor", "secretary", "finance", "teacher", "counselor", "student", "guardian"),
    ),
    PermissionDef(
        "institution.calendar.manage",
        "Cadastrar períodos letivos, etapas e eventos do calendário",
        roles=("director", "secretary"),
    ),
    PermissionDef("institution.period.reopen", "Reabrir período letivo encerrado", roles=("director",)),
]
