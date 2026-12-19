"""ABAC por unidade (RF-IAM-005, RF-IAM-007): escopos combinados de várias atribuições."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

from apps.access.policies import can_access_unit, required_permission_for
from apps.access.selectors import EffectiveAccess

UNIT_A, UNIT_B = uuid.uuid4(), uuid.uuid4()


def _request(access: EffectiveAccess, method: str = "GET") -> SimpleNamespace:
    return SimpleNamespace(_alv_access=access, method=method)


def test_unit_scopes() -> None:
    access = EffectiveAccess(
        roles=frozenset({"secretary"}),
        permissions=frozenset({"people.student.view", "access.user.view"}),
        scopes={"people.student.view": frozenset({UNIT_A}), "access.user.view": None},
        requires_mfa=True,
    )
    request = _request(access)
    assert can_access_unit(request, "people.student.view", UNIT_A)
    assert not can_access_unit(request, "people.student.view", UNIT_B)
    assert not can_access_unit(request, "people.student.view", None)  # exige escopo de todas as unidades
    assert can_access_unit(request, "access.user.view", UNIT_B)
    assert not can_access_unit(request, "finance.installment.view", UNIT_A)


def test_build_merges_global_and_unit_assignments() -> None:
    from apps.access import selectors

    original = selectors.Permission.objects
    role_a, role_b = uuid.uuid4(), uuid.uuid4()

    class FakeQS:
        def filter(self, **kwargs: object) -> FakeQS:
            return self

        def values_list(self, *fields: str) -> list[tuple[uuid.UUID, str]]:
            return [
                (role_a, "people.student.view"),
                (role_b, "people.student.view"),
                (role_b, "finance.installment.view"),
            ]

    selectors.Permission.objects = FakeQS()  # type: ignore[assignment]
    try:
        access = selectors._build([(role_a, "secretary", True, UNIT_A), (role_b, "director", False, None)])
    finally:
        selectors.Permission.objects = original  # type: ignore[assignment]
    assert access.units_for("people.student.view") is None  # global prevalece sobre unidade
    assert access.requires_mfa
    assert access.roles == frozenset({"secretary", "director"})


def test_permission_resolution_by_action_method_or_default() -> None:
    view = SimpleNamespace(
        action="list", permission_map={"list": "a.b.view", "POST": "a.b.manage"}, required_permission="a.b.c"
    )
    assert required_permission_for(SimpleNamespace(method="GET"), view) == "a.b.view"
    view.action = None
    assert required_permission_for(SimpleNamespace(method="POST"), view) == "a.b.manage"
    assert required_permission_for(SimpleNamespace(method="DELETE"), view) == "a.b.c"
