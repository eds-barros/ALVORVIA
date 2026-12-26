"""Permissões do módulo academic (matriz em docs/seguranca/matriz-permissoes.md).

O Professor só alcança as turmas-disciplina em que está alocado (RN-ACA-006); a permissão sozinha não
basta. O Administrador tem todas porque só pode convidar professores e diretores quem
possui as permissões deles (RN-IAM-006): sem alocação ele não lança, e corrigir exige justificativa auditada.
"""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "academic.diary.view",
        "Consultar diários e a frequência das unidades",
        roles=("director", "supervisor", "secretary", "counselor"),
    ),
    PermissionDef(
        "academic.diary.edit",
        "Registrar aulas e frequência nas próprias turmas",
        roles=("teacher",),
    ),
    PermissionDef(
        "academic.diary.override",
        "Corrigir o diário em exceção, com justificativa",
        roles=("director",),
    ),
    PermissionDef(
        "academic.grading.manage",
        "Configurar os sistemas de avaliação",
        roles=("director",),
    ),
    PermissionDef(
        "academic.result.manage",
        "Apurar e publicar resultados e emitir boletins e históricos",
        roles=("director", "secretary"),
    ),
    PermissionDef(
        "academic.council.manage",
        "Registrar o conselho de classe",
        roles=("director", "counselor"),
    ),
    PermissionDef(
        # Exige também a consulta aos diários (RN-LGPD-006).
        "academic.report.export",
        "Exportar frequência e notas das turmas (Excel e PDF)",
        is_sensitive=True,
        roles=("director", "supervisor", "secretary"),
    ),
    PermissionDef(
        "academic.exam.manage",
        "Montar e publicar o calendário de provas",
        roles=("director", "supervisor", "secretary"),
    ),
]
