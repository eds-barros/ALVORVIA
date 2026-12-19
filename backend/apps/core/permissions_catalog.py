"""Tipos do catálogo de permissões atômicas (ADR-0007).

Cada app declara ``PERMISSIONS: list[PermissionDef]`` no próprio ``permissions.py``; o app
``access`` coleta e sincroniza o catálogo em cada schema de tenant após as migrações.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

CODE_PATTERN = re.compile(r"^[a-z_]+\.[a-z_]+\.[a-z_]+$")

#: Perfis padrão (``Role.is_system``). ``support`` é oculto: usado só no acesso autorizado do suporte.
SYSTEM_ROLES = (
    "admin",
    "director",
    "secretary",
    "finance",
    "teacher",
    "counselor",
    "student",
    "guardian",
    "staff",
    "support",
)


@dataclass(frozen=True, slots=True)
class PermissionDef:
    """Permissão ``<módulo>.<recurso>.<ação>`` e os perfis padrão que a recebem.

    O perfil ``admin`` recebe todas as permissões, exceto se ``admin=False``.
    """

    code: str
    description: str
    is_sensitive: bool = False
    roles: tuple[str, ...] = ()
    admin: bool = True

    def __post_init__(self) -> None:
        if not CODE_PATTERN.match(self.code):
            raise ValueError(f"Código de permissão inválido: {self.code}")
        unknown = set(self.roles) - set(SYSTEM_ROLES)
        if unknown:
            raise ValueError(f"Perfis desconhecidos em {self.code}: {sorted(unknown)}")

    @property
    def module(self) -> str:
        return self.code.split(".", 1)[0]
