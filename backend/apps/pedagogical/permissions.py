"""Permissões do módulo pedagogical (matriz em docs/seguranca/matriz-permissoes.md, ADR-0054)."""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "pedagogical.occurrence.register",
        "Registrar ocorrências; sem a permissão de análise, só dos próprios alunos e vendo só os próprios registros",
        roles=("director", "counselor", "teacher"),
    ),
    PermissionDef(
        "pedagogical.occurrence.manage",
        "Ler todas as ocorrências da unidade, definir a medida, comunicar a família e cadastrar os tipos",
        is_sensitive=True,
        roles=("director", "counselor"),
    ),
]
