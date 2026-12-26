"""Conta de acesso do titular na instituição (ADR-0044)."""

from __future__ import annotations

from apps.access.models import RoleAssignment
from apps.core.personal_data import DataSubject, PersonalDataSource, Section, pairs
from apps.core.tenancy import current_tenant_id
from apps.identity.interfaces import get_member


class AccessData(PersonalDataSource):
    """A conta não é apagada aqui: o ``privacy`` a encerra depois que o titular lê a resposta."""

    name = "access"
    order = 20

    def collect(self, subject: DataSubject) -> list[Section]:
        if subject.user_id is None:
            return []
        member = get_member(current_tenant_id(), subject.user_id)
        if member is None:
            return []
        roles = RoleAssignment.objects.filter(user_id=subject.user_id, role__is_hidden=False)
        return [
            pairs(
                "Conta de acesso",
                [
                    ("E-mail de acesso", member.email), ("Nome de exibição", member.display_name),
                    ("Perfis", ", ".join(sorted(set(roles.values_list("role__name", flat=True))))),
                    ("Convite", member.invited_at), ("Ativação", member.activated_at),
                    ("Último acesso", member.last_access_at),
                ],
            )
        ]  # fmt: skip
