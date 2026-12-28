"""Documentos pendentes de todas as matrículas em vigor (C10.3, ADR-0055)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.documents.interfaces import UploadedFile
from apps.enrollment.models import Enrollment, EnrollmentDocumentCheck
from apps.enrollment.tests.test_contracts_api import PDF, ready  # noqa: F401
from apps.enrollment.tests.test_enrollment_api import (  # noqa: F401
    ACTOR,
    BASE,
    _enroll,
    _member,
    _post,
    _session,
    world,
)
from apps.institution import services as institution
from apps.institution.models import AcademicPeriod
from apps.people import services as people
from apps.people.models import PersonDocument, Student

pytestmark = pytest.mark.postgres

PATH = f"{BASE}/pending-documents/"


@pytest.fixture
def listed(api: Any, ready: dict[str, Any]) -> dict[str, Any]:  # noqa: F811
    """Certidão do aluno e CPF do responsável exigidos; matrícula de Lia pendente e de Caio (adulto) ativa."""
    host = ready["host"]
    for kind, holder in (("birth_certificate", "student"), ("cpf", "financial_guardian")):
        assert _post(api, host, "/document-requirements/", {"kind": kind, "holder": holder}).status_code == 201
    adult = _enroll(api, host, ready, "adult", "adult_person", over_capacity_reason="Teste").json()["id"]
    with schema_context(ready["tenant"].schema_name):
        Enrollment.objects.filter(id=adult).update(status="active", confirmed_at=timezone.now())
    return {**ready, "adult_enrollment": adult}


def _list(api: Any, w: dict[str, Any], **params: Any) -> dict[str, Any]:
    response = api.get(PATH, params, HTTP_HOST=w["host"])
    assert response.status_code == 200, response.json()
    body: dict[str, Any] = response.json()
    return body


def _view(body: dict[str, Any]) -> list[tuple[str, list[tuple[str, str]]]]:
    return [(r["student_name"], [(d["kind"], d["status"]) for d in r["documents"]]) for r in body["results"]]


def _document(person_id: Any, kind: str, *, approve: bool | None = None, **changes: Any) -> None:
    item = people.add_person_document(person_id, people.PersonDocumentInput(kind=kind), UploadedFile("c.pdf", PDF))
    if approve is not None:
        people.review_document(item.id, approve=approve, reason="" if approve else "Foto ilegível", actor_id=ACTOR)
    if changes:
        PersonDocument.objects.filter(id=item.id).update(**changes)


def test_lista_pendentes_e_ativas_com_a_situacao_de_hoje(api: Any, listed: dict[str, Any]) -> None:
    body = _list(api, listed)
    # A pendente de efetivação vem primeiro, mesmo depois na ordem alfabética.
    assert _view(body) == [
        ("Lia Souza", [("birth_certificate", "missing"), ("cpf", "missing")]),
        ("Caio Adulto", [("birth_certificate", "missing"), ("cpf", "missing")]),
    ]
    assert [r["blocks_confirmation"] for r in body["results"]] == [True, False]
    assert body["results"][0]["documents"][1]["person_name"] == "Rita Souza"
    assert body["totals"] == {"missing": 4, "pending": 0, "rejected": 0, "expired": 0}

    yesterday = timezone.localdate() - timedelta(days=1)
    with schema_context(listed["tenant"].schema_name):
        _document(listed["child_person"], "birth_certificate")
        _document(listed["mother"], "cpf", approve=False)
        _document(listed["adult_person"], "birth_certificate", approve=True)
        _document(listed["adult_person"], "cpf", approve=True, expires_on=yesterday)
    body = _list(api, listed)
    assert _view(body) == [
        ("Lia Souza", [("birth_certificate", "pending"), ("cpf", "rejected")]),
        ("Caio Adulto", [("cpf", "expired")]),
    ]
    assert body["totals"] == {"missing": 0, "pending": 1, "rejected": 1, "expired": 1}


def test_filtros_mantem_os_totais_e_recusam_opcao_invalida(api: Any, listed: dict[str, Any]) -> None:
    with schema_context(listed["tenant"].schema_name):
        _document(listed["child_person"], "birth_certificate")
    review = _list(api, listed, situation="pending")
    assert _view(review) == [("Lia Souza", [("birth_certificate", "pending")])]
    assert review["totals"]["missing"] == 3
    assert [r["student_name"] for r in _list(api, listed, status="active")["results"]] == ["Caio Adulto"]
    assert [r["student_name"] for r in _list(api, listed, q="lia")["results"]] == ["Lia Souza"]
    assert _list(api, listed, unit_id=listed["other"])["count"] == 0
    assert _view(_list(api, listed, kind="cpf", q="caio")) == [("Caio Adulto", [("cpf", "missing")])]
    assert _list(api, listed, kind="rg") | {"kinds": []} == {
        "count": 0, "next": None, "previous": None, "results": [], "kinds": [],
        "totals": {"missing": 0, "pending": 0, "rejected": 0, "expired": 0},
    }  # fmt: skip
    page = _list(api, listed, page_size=1, page=2)
    assert (page["count"], [r["student_name"] for r in page["results"]]) == (2, ["Caio Adulto"])
    for name, value in (("kind", "medical_report"), ("situation", "verified"), ("status", "locked")):
        assert api.get(PATH, {name: value}, HTTP_HOST=listed["host"]).status_code == 422


def test_dispensa_encerramento_e_parametro(api: Any, listed: dict[str, Any]) -> None:
    host = listed["host"]
    requirements = api.get(f"{BASE}/document-requirements/", HTTP_HOST=host).json()["requirements"]
    cpf = next(r for r in requirements if r["kind"] == "cpf")["id"]
    waiver = f"/enrollments/{listed['enrollment']}/requirements/{cpf}/waiver/"
    assert _post(api, host, waiver, {"reason": "Entrega em mãos"}).status_code == 200
    # A dispensa segue valendo se a exigência for removida e criada de novo.
    assert api.delete(f"{BASE}/document-requirements/{cpf}/", HTTP_HOST=host).status_code == 204
    _post(api, host, "/document-requirements/", {"kind": "cpf", "holder": "financial_guardian"})
    assert _view(_list(api, listed))[0] == ("Lia Souza", [("birth_certificate", "missing")])

    with schema_context(listed["tenant"].schema_name):
        institution.set_parameter("enrollment.require_documents", False, unit_id=None, actor_id=ACTOR)
    assert _list(api, listed)["results"][0]["blocks_confirmation"] is False

    with schema_context(listed["tenant"].schema_name):
        checks = EnrollmentDocumentCheck.objects.count()
        Enrollment.objects.filter(id=listed["adult_enrollment"]).update(status="locked")
    assert [r["student_name"] for r in _list(api, listed)["results"]] == ["Lia Souza"]
    with schema_context(listed["tenant"].schema_name):
        assert EnrollmentDocumentCheck.objects.count() == checks  # só leitura
        AcademicPeriod.objects.update(status="closed")
    assert _list(api, listed)["count"] == 0


def test_documento_em_duas_matriculas_conta_uma_vez(api: Any, listed: dict[str, Any]) -> None:
    with schema_context(listed["tenant"].schema_name):
        second = Enrollment.objects.get(id=listed["enrollment"])
        second.id, second.level_id, second._state.adding = uuid.uuid4(), uuid.uuid4(), True
        second.save()
    body = _list(api, listed)
    assert [r["student_name"] for r in body["results"]] == ["Lia Souza", "Lia Souza", "Caio Adulto"]
    assert body["totals"]["missing"] == 4


def test_aluno_excluido_sai_da_lista(api: Any, listed: dict[str, Any]) -> None:
    with schema_context(listed["tenant"].schema_name):
        Student.objects.filter(id=listed["child"]).update(deleted_at=timezone.now())
    assert [r["student_name"] for r in _list(api, listed)["results"]] == ["Caio Adulto"]


def test_escopo_por_unidade_e_permissao(api: Any, listed: dict[str, Any], make_member: Any) -> None:
    tenant = listed["tenant"]
    host = _session(api, tenant, _member(tenant, make_member, "secretary", unit_id=listed["other"]))
    assert api.get(PATH, HTTP_HOST=host).json()["count"] == 0
    host = _session(api, tenant, _member(tenant, make_member, "secretary", unit_id=listed["unit"]))
    assert api.get(PATH, HTTP_HOST=host).json()["count"] == 2
    host = _session(api, tenant, _member(tenant, make_member, "teacher"))
    assert api.get(PATH, HTTP_HOST=host).status_code == 403


def test_consultas_nao_crescem_com_a_lista(api: Any, listed: dict[str, Any], count_queries: Any) -> None:
    def get(**params: Any) -> Any:
        return count_queries(lambda: api.get(PATH, params, HTTP_HOST=listed["host"]))

    get()  # aquece os caches da sessão
    assert get() <= get(status="active")
