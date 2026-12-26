"""Permissões do módulo enrollment (matriz em docs/seguranca/matriz-permissoes.md).

Proposta A VALIDAR: Secretaria efetiva matrículas e Direção acompanha e também efetiva; matricular
acima da capacidade da turma exige permissão própria e justificativa (RN-MAT-001), dada à Direção.
"""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "enrollment.enrollment.view",
        "Consultar matrículas e a ocupação das turmas",
        roles=("director", "secretary", "counselor"),
    ),
    PermissionDef(
        "enrollment.enrollment.manage",
        "Registrar, efetivar, movimentar e cancelar matrículas",
        roles=("director", "secretary"),
    ),
    PermissionDef(
        # Exige também a consulta às matrículas (RN-LGPD-006).
        "enrollment.report.export",
        "Exportar a lista de alunos (Excel e PDF)",
        is_sensitive=True,
        roles=("director", "secretary"),
    ),
    PermissionDef(
        "enrollment.capacity.override",
        "Matricular acima da capacidade da turma, com justificativa (RN-MAT-001)",
        roles=("director",),
    ),
    PermissionDef(
        "enrollment.document.waive",
        "Dispensar documento exigido na matrícula, com justificativa (RN-MAT-006)",
        roles=("director",),
    ),
    PermissionDef(
        "enrollment.settings.manage",
        "Definir os documentos exigidos e o modelo de contrato",
        roles=("director",),
    ),
]
