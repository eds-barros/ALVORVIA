"""Documentos e foto das pessoas: HU-CAD-006, ADR-0012 (tipo pelo conteúdo, versões, URL temporária)."""

from __future__ import annotations

from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.documents.models import DocumentVersion
from apps.documents.services import detect_content_type
from apps.people.tests.test_people_api import BASE, _create, _session

PDF = b"%PDF-1.7\n1 0 obj\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
EXE = b"MZ\x90\x00" + b"\x00" * 16


def _file(name: str, data: bytes) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, data, content_type="application/octet-stream")


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        (PDF, "application/pdf"),
        (b"\xff\xd8\xff\xe0", "image/jpeg"),
        (PNG, "image/png"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp"),
        (EXE, None),
        (b"<html>", None),
    ],
)
def test_detect_content_type(head: bytes, expected: str | None) -> None:
    assert detect_content_type(head) == expected


@pytest.mark.postgres
def test_upload_version_review_and_download(tenants: list[Any], make_member: Any, api: Any) -> None:
    host = _session(api, tenants[0], make_member(tenants[0], roles=("secretary",)))
    person = _create(api, host).json()
    url = f"{BASE}/{person['id']}/documents/"
    created = api.post(url, {"kind": "rg", "number": "12.345.678-9", "file": _file("rg.pdf", PDF)},
                       format="multipart", HTTP_HOST=host)  # fmt: skip
    assert created.status_code == 201, created.json()
    item = created.json()
    assert item["status"] == "pending" and item["current_version"]["version"] == 1
    assert item["current_version"]["content_type"] == "application/pdf"
    assert item["current_version"]["scan_status"] == "clean"

    verified = api.post(f"{BASE}/documents/{item['id']}/review/", {"approve": True}, format="json", HTTP_HOST=host)
    assert verified.json()["status"] == "verified"

    again = api.post(f"{BASE}/documents/{item['id']}/versions/", {"file": _file("rg2.pdf", PDF + b"v2")},
                     format="multipart", HTTP_HOST=host)  # fmt: skip
    assert again.status_code == 201
    assert again.json()["status"] == "pending" and again.json()["current_version"]["version"] == 2
    versions = api.get(f"{BASE}/documents/{item['id']}/versions/", HTTP_HOST=host).json()
    assert [v["version"] for v in versions] == [2, 1]

    download = api.post(f"{BASE}/documents/{item['id']}/download/", {"version_id": versions[1]["id"]},
                        format="json", HTTP_HOST=host)  # fmt: skip
    assert download.status_code == 200 and download.json()["expires_in"] == 300
    file_url = download.json()["url"]
    assert file_url.startswith("/api/v1/documents/files/")
    content = api.get(file_url, HTTP_HOST=host)
    assert content.status_code == 200 and content.content == PDF
    assert api.get(file_url[:-5] + "xxxx/", HTTP_HOST=host).status_code == 404
    with schema_context(tenants[0].schema_name):
        assert AuditEntry.objects.filter(action="view_sensitive", entity_type="documents.Document").count() == 1


@pytest.mark.postgres
def test_rejects_disallowed_and_oversized_files(tenants: list[Any], make_member: Any, api: Any, settings: Any) -> None:
    host = _session(api, tenants[0], make_member(tenants[0], roles=("secretary",)))
    person = _create(api, host).json()
    url = f"{BASE}/{person['id']}/documents/"
    exe = api.post(url, {"kind": "other", "file": _file("nota.pdf", EXE)}, format="multipart", HTTP_HOST=host)
    assert exe.status_code == 422 and exe.json()["code"] == "file_type_not_allowed"
    settings.DOCUMENTS_MAX_BYTES = 10
    big = api.post(url, {"kind": "other", "file": _file("a.pdf", PDF)}, format="multipart", HTTP_HOST=host)
    assert big.status_code == 422 and big.json()["code"] == "file_too_large"
    photo = api.put(
        f"{BASE}/{person['id']}/photo/", {"file": _file("foto.pdf", PDF)}, format="multipart", HTTP_HOST=host
    )
    assert photo.json()["code"] in {"file_type_not_allowed", "file_too_large"}


@pytest.mark.postgres
def test_photo_and_pending_scan(tenants: list[Any], make_member: Any, api: Any, settings: Any) -> None:
    host = _session(api, tenants[0], make_member(tenants[0], roles=("secretary",)))
    person = _create(api, host).json()
    assert api.get(f"{BASE}/{person['id']}/photo/", HTTP_HOST=host).status_code == 404
    response = api.put(
        f"{BASE}/{person['id']}/photo/", {"file": _file("f.png", PNG)}, format="multipart", HTTP_HOST=host
    )
    assert response.status_code == 200 and response.json()["has_photo"]
    api.put(f"{BASE}/{person['id']}/photo/", {"file": _file("g.png", PNG + b"2")}, format="multipart", HTTP_HOST=host)
    with schema_context(tenants[0].schema_name):
        assert DocumentVersion.objects.filter(document__category="photo").count() == 2
        DocumentVersion.objects.update(scan_status="infected")
    blocked = api.get(f"{BASE}/{person['id']}/photo/", HTTP_HOST=host)
    assert blocked.status_code == 409 and blocked.json()["code"] == "document_infected"


@pytest.mark.postgres
def test_medical_report_needs_health_permission(tenants: list[Any], make_member: Any, api: Any) -> None:
    secretary = _session(api, tenants[0], make_member(tenants[0], roles=("secretary",)))
    person = _create(api, secretary).json()
    url = f"{BASE}/{person['id']}/documents/"
    denied = api.post(
        url, {"kind": "medical_report", "file": _file("l.pdf", PDF)}, format="multipart", HTTP_HOST=secretary
    )
    assert denied.status_code == 403
    counselor = _session(api, tenants[0], make_member(tenants[0], roles=("counselor",)))
    report = api.post(
        url, {"kind": "medical_report", "file": _file("l.pdf", PDF)}, format="multipart", HTTP_HOST=counselor
    )
    assert report.status_code == 201
    need = {"category": "autism", "report_document_id": report.json()["document_id"], "has_medical_report": True}
    assert (
        api.post(f"{BASE}/{person['id']}/special-needs/", need, format="json", HTTP_HOST=counselor).status_code == 201
    )

    secretary = _session(api, tenants[0], make_member(tenants[0], roles=("secretary",)))
    assert api.get(url, HTTP_HOST=secretary).json() == []
    director = _session(api, tenants[0], make_member(tenants[0], roles=("director",)))
    listed = api.get(url, HTTP_HOST=director).json()
    assert [d["kind"] for d in listed] == ["medical_report"]
    no_reason = api.post(f"{BASE}/documents/{listed[0]['id']}/download/", {}, format="json", HTTP_HOST=director)
    assert no_reason.json()["code"] == "health_reason_required"
    ok = api.post(f"{BASE}/documents/{listed[0]['id']}/download/", {"reason": "Plano de atendimento educacional"},
                  format="json", HTTP_HOST=director)  # fmt: skip
    assert ok.status_code == 200
    counselor = _session(api, tenants[0], make_member(tenants[0], roles=("counselor",)))
    in_use = api.delete(f"{BASE}/documents/{listed[0]['id']}/", HTTP_HOST=counselor)
    assert in_use.status_code == 409 and in_use.json()["code"] == "document_in_use"
