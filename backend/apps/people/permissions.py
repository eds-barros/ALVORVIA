"""Permissões do módulo people (matriz em docs/seguranca/matriz-permissoes.md).

Origem: matriz de perfis (docs/requisitos/perfis.md §4):

- "Cadastro de pessoas" (T/L/E/L/L¹/L) e "Vínculos familiares" (T/L/E/L/—/L): ``person.view`` e
  ``person.manage``. A visão restrita do professor (nota 1) depende das turmas (C2).
- "Documentos de identificação" (T/L/E/L): ``identity.view``; sem ela, CPF e RG saem mascarados.
- "Dados de saúde/necessidades especiais" (L²/L²/—/—/L³/E): ``health.view`` com leitura auditada e
  justificativa obrigatória para quem não edita (nota 2); ``health.manage`` só da Orientação; o
  Administrador apenas lê (``admin=False`` na escrita),
  mas atribui o perfil (``admin_delegates``). Professor vê só as adaptações (nota 3).
- Anonimização (RN-LGPD-004): Administrador e Encarregado de dados, que também consulta o cadastro.
"""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef(
        "people.person.view",
        "Consultar pessoas, alunos, responsáveis, professores e funcionários",
        roles=("director", "secretary", "finance", "counselor", "dpo"),
    ),
    PermissionDef("people.person.manage", "Cadastrar e alterar pessoas e vínculos", roles=("secretary",)),
    PermissionDef(
        "people.identity.view",
        "Ver CPF e RG sem máscara",
        is_sensitive=True,
        roles=("director", "secretary", "finance"),
    ),
    PermissionDef(
        "people.health.view",
        "Consultar saúde e necessidades especiais (leitura auditada)",
        is_sensitive=True,
        roles=("director", "counselor"),
    ),
    PermissionDef(
        "people.health.manage",
        "Registrar saúde, necessidades especiais e adaptações",
        is_sensitive=True,
        roles=("counselor",),
        admin=False,
        admin_delegates=True,
    ),
    PermissionDef(
        "people.accommodation.view",
        "Consultar adaptações pedagógicas dos alunos",
        roles=("director", "counselor", "teacher"),
    ),
    PermissionDef("people.person.anonymize", "Anonimizar pessoa (RN-LGPD-004)", is_sensitive=True, roles=("dpo",)),
]
