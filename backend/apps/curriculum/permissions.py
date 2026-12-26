"""Permissões do módulo curriculum (matriz em docs/seguranca/matriz-permissoes.md).

A matriz de perfis (docs/requisitos/perfis.md §4) não tem linha para a estrutura acadêmica.
Proposta A VALIDAR: a Secretaria cadastra (HU-CAD-007) e a Direção/Coordenação também, por ser
gestão pedagógica; Supervisão, Professor e Orientação consultam.
"""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "curriculum.structure.view",
        "Consultar cursos, matrizes curriculares e disciplinas",
        roles=("director", "supervisor", "secretary", "teacher", "counselor"),
    ),
    PermissionDef(
        "curriculum.structure.manage",
        "Cadastrar cursos, matrizes curriculares e disciplinas",
        roles=("director", "secretary"),
    ),
    PermissionDef(
        "curriculum.class.view",
        "Consultar turmas, turmas-disciplina e professores alocados",
        roles=("director", "supervisor", "secretary", "counselor"),
    ),
    PermissionDef(
        "curriculum.class.manage",
        "Cadastrar turmas e ofertas e alocar professores",
        roles=("director", "secretary"),
    ),
    PermissionDef("curriculum.room.view", "Consultar salas e espaços", roles=("director", "secretary", "teacher")),
    PermissionDef("curriculum.room.manage", "Cadastrar salas e espaços", roles=("director", "secretary")),
]
