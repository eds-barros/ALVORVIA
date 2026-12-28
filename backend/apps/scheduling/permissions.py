"""Permissões do módulo scheduling (matriz em docs/seguranca/matriz-permissoes.md, ADR-0056).

O professor vê o próprio horário e a família vê o do aluno pelo vínculo, sem permissão própria.
"""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "scheduling.timetable.view",
        "Consultar o quadro de horários das turmas, dos professores e das salas",
        roles=("director", "supervisor", "secretary", "counselor"),
    ),
    PermissionDef(
        "scheduling.timetable.manage",
        "Montar e publicar o quadro de horários",
        roles=("director", "secretary"),
    ),
]
