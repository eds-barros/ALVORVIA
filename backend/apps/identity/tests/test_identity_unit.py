"""Testes unitários (sem banco): tokens assinados, claims e bloqueio."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from apps.core.exceptions import AuthenticationFailedError
from apps.identity.services import lockout
from apps.identity.tokens import (
    STAGE_MFA,
    STAGE_SELECT,
    PreAuth,
    claims_from_token,
    issued_before_cutoff,
    make_preauth,
    read_preauth,
)


def test_preauth_roundtrip_and_single_use() -> None:
    state = PreAuth(user_id=uuid.uuid4(), stage=STAGE_MFA, amr=("pwd",), origin="public")
    token = make_preauth(state)
    read = read_preauth(token, stage=STAGE_MFA, origin="public", consume=True)
    assert read.user_id == state.user_id and read.amr == ("pwd",)
    with pytest.raises(AuthenticationFailedError):
        read_preauth(token, stage=STAGE_MFA, origin="public", consume=False)


@pytest.mark.parametrize(("stage", "origin"), [(STAGE_SELECT, "public"), (STAGE_MFA, "outro-tenant")])
def test_preauth_rejects_wrong_stage_or_origin(stage: str, origin: str) -> None:
    token = make_preauth(PreAuth(user_id=uuid.uuid4(), stage=STAGE_MFA, amr=("pwd",), origin="public"))
    with pytest.raises(AuthenticationFailedError) as exc:
        read_preauth(token, stage=stage, origin=origin, consume=False)
    assert exc.value.code == "preauth_invalid"


def test_preauth_rejects_tampering() -> None:
    token = make_preauth(PreAuth(user_id=uuid.uuid4(), stage=STAGE_MFA, amr=("pwd",), origin="public"))
    with pytest.raises(AuthenticationFailedError):
        read_preauth(token[:-2] + "xx", stage=STAGE_MFA, origin="public", consume=False)


@pytest.mark.parametrize(
    "payload",
    [
        {"sub": str(uuid.uuid4()), "ctx": "tenant"},  # tenant sem tid
        {"sub": str(uuid.uuid4()), "ctx": "platform", "tid": str(uuid.uuid4())},  # platform com tid
        {"sub": str(uuid.uuid4()), "ctx": "root"},
        {"sub": "nao-uuid", "ctx": "platform"},
    ],
)
def test_invalid_claims_are_rejected(payload: dict[str, str]) -> None:
    with pytest.raises(AuthenticationFailedError):
        claims_from_token(payload)


def test_cutoff_uses_whole_seconds() -> None:
    user = SimpleNamespace(tokens_valid_after=datetime(2026, 12, 18, 12, 0, 1, tzinfo=UTC))
    cutoff = int(user.tokens_valid_after.timestamp())
    assert issued_before_cutoff(user, cutoff - 1)
    assert not issued_before_cutoff(user, cutoff)
    assert not issued_before_cutoff(SimpleNamespace(tokens_valid_after=None), 0)


def test_lockout_threshold_and_clear(settings: object) -> None:
    subject = lockout.subject_key(None, f"{uuid.uuid4()}@example.com")
    for _ in range(4):
        assert lockout.register_failure(subject) is False
    assert lockout.register_failure(subject) is True
    assert lockout.is_locked(subject)
    lockout.clear(subject)
    assert not lockout.is_locked(subject)
