"""Falhas achadas na revisão da C4.1: escopo do aluno, revalidação na efetivação e filtro inválido."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.enrollment.models import Enrollment
from apps.enrollment.tests.test_enrollment_api import BASE, _enroll, _member, _post, _session, world  # noqa: F401
from apps.people.models import GuardianshipLink, Student

pytestmark = pytest.mark.postgres


def test_nao_matricula_aluno_de_unidade_fora_do_escopo(api: Any, world: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    tenant = world["tenant"]
    with schema_context(tenant.schema_name):
        Student.objects.filter(id=world["child"]).update(unit_id=world["other"])
    host = _session(api, tenant, _member(tenant, make_member, "secretary", unit_id=world["unit"]))
    denied = _enroll(api, host, world, "child", "mother")
    assert denied.status_code == 422, denied.json()
    assert "student_id" in denied.json()["errors"]
    assert "Lia" not in str(denied.json())
    with schema_context(tenant.schema_name):
        assert not Enrollment.objects.exists()


def test_efetivacao_revalida_responsavel_e_cadastro(api: Any, world: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    tenant = world["tenant"]
    host = _session(api, tenant, _member(tenant, make_member, "secretary"))
    enrollment = _enroll(api, host, world, "child", "mother").json()
    path = f"/enrollments/{enrollment['id']}/confirm/"
    with schema_context(tenant.schema_name):
        GuardianshipLink.objects.update(
            valid_from=date(2020, 1, 1), valid_until=timezone.localdate() - timedelta(days=1)
        )
    expired = _post(api, host, path)
    assert expired.status_code == 422, expired.json()
    assert "financial_guardian_id" in expired.json()["errors"]
    with schema_context(tenant.schema_name):
        GuardianshipLink.objects.update(valid_until=None)
        Student.objects.filter(id=world["child"]).update(is_complete=False)
    incomplete = _post(api, host, path)
    assert (incomplete.status_code, incomplete.json()["code"]) == (422, "student_incomplete")


def test_filtro_de_situacao_invalido(api: Any, world: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    host = _session(api, world["tenant"], _member(world["tenant"], make_member, "secretary"))
    assert api.get(f"{BASE}/enrollments/?status=xyz", HTTP_HOST=host).status_code == 422
