"""Busca geral do backoffice: grupos por permissão, escopo por unidade, CPF completo e auditoria."""

from __future__ import annotations

from typing import Any

import pytest
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.enrollment.models import Enrollment
from apps.enrollment.tests.test_enrollment_api import _enroll, _member, _post, _session, world  # noqa: F401
from apps.institution.models import AcademicPeriod
from apps.people.models import Person

pytestmark = pytest.mark.postgres

CPF = "52998224725"


def _search(api: Any, host: str, term: str) -> Any:
    return api.post("/api/v1/people/search/", {"q": term}, format="json", HTTP_HOST=host)


def test_busca_alunos_responsaveis_e_turmas(api: Any, world: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    tenant = world["tenant"]
    host = _session(api, tenant, _member(tenant, make_member, "secretary"))
    created = _enroll(api, host, world, "child", "mother").json()
    assert _post(api, host, f"/enrollments/{created['id']}/confirm/").status_code == 200

    # Palavras em qualquer ordem; a mãe aparece como responsável, não como aluna.
    body = _search(api, host, "souza lia").json()
    assert [(x["name"], x["class_group_name"], x["unit_name"]) for x in body["students"]] == [("Lia Souza", "", "Sede")]
    assert body["people"] == []
    with schema_context(tenant.schema_name):
        AcademicPeriod.objects.filter(id=world["period"]).update(status="in_progress")
    body = _search(api, host, "Souza").json()
    assert body["students"][0]["class_group_name"] == "1º A"
    assert [(x["name"], x["roles"]) for x in body["people"]] == [("Rita Souza", ["guardian"])]
    assert [x["name"] for x in _search(api, host, "1º a").json()["class_groups"]] == ["1º A"]

    number = body["students"][0]["registration_number"]
    assert [x["name"] for x in _search(api, host, number).json()["students"]] == ["Lia Souza"]
    assert _search(api, host, "a").status_code == 400
    summary = api.get("/api/v1/enrollment/enrollments/summary/", HTTP_HOST=host).json()
    assert (summary["active_students"], summary["active_class_groups"]) == (1, 1)
    with schema_context(tenant.schema_name):
        Enrollment.objects.update(status="cancelled")
    assert _search(api, host, "lia").json()["students"][0]["class_group_name"] == ""


def test_cpf_so_completo_e_auditado(api: Any, world: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    tenant = world["tenant"]
    host = _session(api, tenant, _member(tenant, make_member, "secretary"))
    with schema_context(tenant.schema_name):
        Person.objects.filter(id=world["mother"]).update(cpf=CPF)
        audited = AuditEntry.objects.filter(entity_type="people.Person", action="view_sensitive")
        assert _search(api, host, CPF[:10]).json()["people"] == []
        assert not audited.exists()
        assert [x["name"] for x in _search(api, host, "529.982.247-25").json()["people"]] == ["Rita Souza"]
        entry = audited.get()
        assert entry.fields_viewed == ["cpf"] and CPF not in f"{entry.reason}{entry.changes}"
    assert CPF not in _search(api, host, "Rita").content.decode()


def test_escopo_e_permissao(api: Any, world: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    tenant = world["tenant"]
    other = _session(api, tenant, _member(tenant, make_member, "secretary", unit_id=world["other"]))
    body = _search(api, other, "Souza").json()
    assert body["students"] == [] and _search(api, other, "1º A").json()["class_groups"] == []
    teacher = _session(api, tenant, _member(tenant, make_member, "teacher"))
    assert _search(api, teacher, "Souza").json() == {"students": [], "people": [], "class_groups": []}
