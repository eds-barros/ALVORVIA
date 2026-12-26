"""Coleta e sincronização do catálogo de permissões e dos perfis padrão (RF-IAM-005, HU-IAM-006).

Executado no schema do tenant corrente: no provisionamento e após cada ``migrate_schemas``
(sinal ``post_migrate``), de modo que novas permissões de um release cheguem a todos os tenants.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module

from django.apps import apps as django_apps
from django.db import transaction

from apps.access.models import Permission, Role, RolePermission
from apps.access.selectors import bump_epoch
from apps.core.permissions_catalog import SYSTEM_ROLES, PermissionDef


@dataclass(frozen=True, slots=True)
class SystemRole:
    """Definição de um perfil padrão."""

    code: str
    name: str
    description: str
    requires_mfa: bool = False
    is_hidden: bool = False


# RN-IAM-003: MFA obrigatório para Administrador, Secretaria, Financeiro, Orientação e Encarregado.
DEFAULT_ROLES: tuple[SystemRole, ...] = (
    SystemRole("admin", "Administrador", "Gestão integral da instituição, usuários e perfis.", requires_mfa=True),
    SystemRole("director", "Direção/Coordenação", "Gestão pedagógica e aprovação de exceções acadêmicas."),
    SystemRole("supervisor", "Supervisão escolar", "Calendário de provas e consulta de turmas e diários."),
    SystemRole("secretary", "Secretaria", "Cadastros, matrícula, documentos e histórico.", requires_mfa=True),
    SystemRole("finance", "Financeiro", "Planos de pagamento, cobrança, baixas e negociação.", requires_mfa=True),
    SystemRole("teacher", "Professor", "Diário de classe, notas, frequência e planos de aula."),
    SystemRole("counselor", "Orientação/Psicopedagogia", "Ocorrências, atendimentos e PEI.", requires_mfa=True),
    SystemRole("dpo", "Encarregado de dados", "Pedidos de titulares, consentimentos e LGPD.", requires_mfa=True),
    SystemRole("student", "Aluno", "Consulta da própria vida acadêmica e financeira."),
    SystemRole("guardian", "Responsável", "Consulta e ações sobre alunos vinculados."),
    SystemRole("staff", "Funcionário", "Funcionalidades operacionais conforme permissões adicionais."),
    SystemRole(
        "support",
        "Suporte da plataforma",
        "Acesso temporário autorizado pelo Administrador (somente leitura — A VALIDAR).",
        requires_mfa=True,
        is_hidden=True,
    ),
)
if tuple(r.code for r in DEFAULT_ROLES) != SYSTEM_ROLES:  # pragma: no cover (proteção de manutenção)
    raise RuntimeError("DEFAULT_ROLES e SYSTEM_ROLES divergem.")


def collect_permissions() -> dict[str, PermissionDef]:
    """Permissões declaradas em ``<app>/permissions.py`` dos apps instalados."""
    catalog: dict[str, PermissionDef] = {}
    for config in django_apps.get_app_configs():
        if not config.name.startswith("apps."):
            continue
        try:
            module = import_module(f"{config.name}.permissions")
        except ModuleNotFoundError as exc:
            if exc.name != f"{config.name}.permissions":
                raise
            continue
        for definition in getattr(module, "PERMISSIONS", []):
            if definition.code in catalog:
                raise ValueError(f"Permissão duplicada no catálogo: {definition.code}")
            catalog[definition.code] = definition
    return catalog


def delegated_to_admin() -> set[str]:
    """Permissões que o Administrador não tem, mas pode conceder pelos perfis padrão (RN-IAM-006)."""
    return {code for code, d in collect_permissions().items() if d.admin_delegates}


@transaction.atomic
def sync_catalog() -> None:
    """Sincroniza permissões e perfis padrão no schema corrente (idempotente).

    - Permissões novas são criadas; removidas do código ficam inativas (preserva o histórico).
    - As permissões dos perfis padrão são definidas pelo código e não são editáveis no tenant;
      a instituição personaliza criando perfis próprios (RF-IAM-006).
    """
    catalog = collect_permissions()
    existing = {p.code: p for p in Permission.objects.all()}
    for code, definition in catalog.items():
        current = existing.get(code)
        values = {
            "module": definition.module,
            "description": definition.description,
            "is_sensitive": definition.is_sensitive,
            "is_active": True,
        }
        if current is None:
            Permission.objects.create(code=code, **values)
        elif any(getattr(current, k) != v for k, v in values.items()):
            Permission.objects.filter(code=code).update(**values)
    Permission.objects.exclude(code__in=list(catalog)).update(is_active=False)

    for spec in DEFAULT_ROLES:
        role, created = Role.objects.get_or_create(
            code=spec.code,
            defaults={
                "name": spec.name,
                "description": spec.description,
                "is_system": True,
                "is_hidden": spec.is_hidden,
                "requires_mfa": spec.requires_mfa,
            },
        )
        if not created and (
            not role.is_system or role.is_hidden != spec.is_hidden or role.requires_mfa != spec.requires_mfa
        ):
            # O código é a fonte da verdade para os atributos de segurança dos perfis padrão.
            role.is_system, role.is_hidden, role.requires_mfa = True, spec.is_hidden, spec.requires_mfa
            role.save(update_fields=["is_system", "is_hidden", "requires_mfa", "updated_at"])
        wanted = {code for code, d in catalog.items() if spec.code in d.roles or (spec.code == "admin" and d.admin)}
        have = set(RolePermission.objects.filter(role=role).values_list("permission_id", flat=True))
        RolePermission.objects.filter(role=role).exclude(permission_id__in=wanted).delete()
        RolePermission.objects.bulk_create(
            [RolePermission(role=role, permission_id=code) for code in sorted(wanted - have)]
        )
    bump_epoch()
