"""Resolução de permissões efetivas com cache por schema (ADR-0007, multi-tenancy §3).

As chaves usam o cache padrão, prefixado pelo schema do tenant (R-A01). A chave inclui a versão
de perfis do usuário (``UserAccessState.roles_version``) e a época do catálogo do tenant (alterada
quando permissões de perfis mudam), de modo que qualquer alteração invalida o cache.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from django.core.cache import cache
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.access.models import Permission, Role, RoleAssignment, UserAccessState

CACHE_SECONDS = 300
EPOCH_KEY = "access:epoch"


@dataclass(frozen=True, slots=True)
class EffectiveAccess:
    """Permissões efetivas e escopos de unidade de um usuário no tenant.

    ``scopes[code]`` é ``None`` quando a permissão vale para todas as unidades; caso contrário,
    o conjunto de unidades em que vale (RF-IAM-005, ADR-0006).
    """

    roles: frozenset[str]
    permissions: frozenset[str]
    scopes: dict[str, frozenset[uuid.UUID] | None]
    requires_mfa: bool

    def has(self, code: str) -> bool:
        return code in self.permissions

    def units_for(self, code: str) -> frozenset[uuid.UUID] | None:
        """Unidades em que a permissão vale; ``None`` = todas. Levanta ``KeyError`` sem a permissão."""
        return self.scopes[code]


EMPTY = EffectiveAccess(frozenset(), frozenset(), {}, False)


def epoch() -> int:
    """Época do catálogo do tenant corrente."""
    value = cache.get(EPOCH_KEY)
    if value is None:
        cache.add(EPOCH_KEY, 1, None)
        value = cache.get(EPOCH_KEY) or 1
    return int(value)


def bump_epoch() -> None:
    """Invalida as permissões em cache de todos os usuários do tenant corrente."""
    try:
        cache.incr(EPOCH_KEY)
    except ValueError:
        cache.set(EPOCH_KEY, 2, None)


def roles_version(user_id: uuid.UUID) -> int:
    """Versão atual dos perfis do usuário."""
    return UserAccessState.objects.filter(user_id=user_id).values_list("roles_version", flat=True).first() or 0


def active_assignments(*user_ids: uuid.UUID) -> QuerySet[RoleAssignment]:
    """Atribuições vigentes hoje, dos usuários informados."""
    today = timezone.localdate()
    return RoleAssignment.objects.filter(user_id__in=user_ids).filter(
        Q(valid_from__isnull=True) | Q(valid_from__lte=today),
        Q(valid_until__isnull=True) | Q(valid_until__gte=today),
    )


def effective_access(user_id: uuid.UUID, *, use_cache: bool = True) -> EffectiveAccess:
    """Perfis, permissões e escopos vigentes do usuário no tenant corrente."""
    key = f"access:effective:{user_id}:{roles_version(user_id)}:{epoch()}:{timezone.localdate().isoformat()}"
    if use_cache:
        cached = cache.get(key)
        if cached is not None:
            return cached  # type: ignore[no-any-return]
    rows = list(
        active_assignments(user_id)
        .filter(role__is_hidden=False)
        .values_list("role_id", "role__code", "role__requires_mfa", "unit_id")
    )
    result = _build(rows)
    cache.set(key, result, CACHE_SECONDS)
    return result


def support_access() -> EffectiveAccess:
    """Permissões do perfil oculto ``support`` (acesso autorizado do suporte), em todas as unidades."""
    role = Role.objects.filter(code="support", is_system=True).first()
    if role is None:
        return EMPTY
    return _build([(role.id, role.code, True, None)])


def _build(rows: list[tuple[uuid.UUID, str, bool, uuid.UUID | None]]) -> EffectiveAccess:
    if not rows:
        return EMPTY
    role_ids = {r[0] for r in rows}
    perms_by_role: dict[uuid.UUID, set[str]] = {rid: set() for rid in role_ids}
    for role_id, code in Permission.objects.filter(roles__id__in=role_ids, is_active=True).values_list(
        "roles__id", "code"
    ):
        perms_by_role[role_id].add(code)
    scopes: dict[str, set[uuid.UUID] | None] = {}
    for role_id, _code, _mfa, unit_id in rows:
        for perm in perms_by_role[role_id]:
            if unit_id is None:
                scopes[perm] = None
            elif perm not in scopes:
                scopes[perm] = {unit_id}
            elif scopes[perm] is not None:
                scopes[perm].add(unit_id)  # type: ignore[union-attr]
    return EffectiveAccess(
        roles=frozenset(r[1] for r in rows),
        permissions=frozenset(scopes),
        scopes={k: (None if v is None else frozenset(v)) for k, v in scopes.items()},
        requires_mfa=any(r[2] for r in rows),
    )


def visible_roles() -> list[tuple[str, str]]:
    """Perfis exibíveis (código, nome) em ordem alfabética."""
    return list(Role.objects.filter(is_hidden=False).order_by("name").values_list("code", "name"))


def users_with_roles(role_codes: list[str], unit_ids: list[uuid.UUID], on: date) -> set[uuid.UUID]:
    """Usuários com atribuição vigente na data de algum dos perfis, nas unidades (público de comunicados).

    ``role_codes`` vazio = qualquer perfil; ``unit_ids`` vazio = qualquer unidade. Atribuição sem
    unidade (todas as unidades) alcança qualquer unidade pedida.
    """
    qs = RoleAssignment.objects.filter(
        Q(valid_from__isnull=True) | Q(valid_from__lte=on), Q(valid_until__isnull=True) | Q(valid_until__gte=on)
    ).exclude(role__code="support")
    if role_codes:
        qs = qs.filter(role__code__in=role_codes)
    if unit_ids:
        qs = qs.filter(Q(unit_id__isnull=True) | Q(unit_id__in=unit_ids))
    return set(qs.values_list("user_id", flat=True))
