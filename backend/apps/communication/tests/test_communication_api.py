"""Comunicados, confirmação de leitura, e-mail e preferências: RF-COM-001 a 003, escopo por unidade."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from django.conf import settings
from django.core import mail
from django.db import transaction
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.access.services import assign_role
from apps.communication import services as comm
from apps.communication.models import Announcement, EmailDelivery
from apps.communication.tasks import send_batch
from apps.curriculum import class_services as cs
from apps.curriculum import services as curriculum
from apps.institution import services as institution
from apps.people import services as people
from apps.people.models import Person
from conftest import DEFAULT_PASSWORD, enable_mfa, next_totp, tenant_host

pytestmark = pytest.mark.postgres

BASE = "/api/v1/communication"
ACTOR = uuid.uuid4()
YEAR = timezone.localdate().year


def _session(api: Any, tenant: Any, user: Any) -> str:
    """Autentica uma vez por usuário e reaproveita o token (o TOTP não pode ser repetido)."""
    host = tenant_host(tenant)
    token = getattr(user, "_access_token", None)
    if token is None:
        api.credentials()
        secret = enable_mfa(user)
        body = api.post(
            "/api/v1/auth/login/", {"login": user.email, "password": DEFAULT_PASSWORD}, format="json", HTTP_HOST=host
        ).json()
        if body["status"] == "mfa_required":
            body = api.post(
                "/api/v1/auth/mfa/verify/",
                {"preauth_token": body["preauth_token"], "code": next_totp(secret)},
                format="json",
                HTTP_HOST=host,
            ).json()
        assert body["status"] == "authenticated", body
        token = user._access_token = body["access"]
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return host


def _member(tenant: Any, make_member: Any, role: str, unit_id: uuid.UUID | None = None) -> Any:
    user = make_member(tenant, roles=())
    with schema_context(tenant.schema_name):
        assign_role(user_id=user.id, role_code=role, unit_id=unit_id, actor_id=None)
    return user


@dataclass
class World:
    unit_id: uuid.UUID
    other_unit_id: uuid.UUID
    group_id: uuid.UUID
    section_id: uuid.UUID


def _teacher_for(user: Any, name: str) -> uuid.UUID:
    person = people.create_person(people.PersonInput(full_name=name), confirm_duplicate=True)
    Person.objects.filter(id=person.id).update(user_id=user.id)
    return people.create_teacher(person.id, people.TeacherInput(highest_degree="master", regime="full_time")).id


@pytest.fixture
def world(tenants: list[Any]) -> World:
    from apps.platform.services.catalog import set_tenant_module

    set_tenant_module(tenants[0], "communication", enabled=True, reason="teste")
    with schema_context(tenants[0].schema_name):
        unit = institution.create_unit(
            institution.UnitInput(code="SEDE", name="Sede", kind="school", offers_basic=True), actor_id=ACTOR
        )
        other = institution.create_unit(
            institution.UnitInput(code="FIL", name="Filial", kind="school", offers_basic=True), actor_id=ACTOR
        )
        period = institution.create_period(
            institution.PeriodInput(
                unit_id=unit.id, education_level="basic", kind="annual", name=f"Ano letivo {YEAR}",
                year=YEAR, start_date=date(YEAR, 1, 1), end_date=date(YEAR, 12, 31),
            ),
            actor_id=ACTOR,
        )  # fmt: skip
        math = curriculum.create_subject(curriculum.SubjectInput(code="MAT", name="Matemática"), actor_id=ACTOR)
        program = curriculum.create_program(
            curriculum.ProgramInput(code="EF1", name="Fundamental", education_level="basic", stage="elementary_early"),
            actor_id=ACTOR,
        )
        curriculum.set_program_units(program.id, [unit.id], actor_id=ACTOR)
        matrix = curriculum.create_curriculum(
            program.id, curriculum.CurriculumInput(code="M1", valid_from_year=YEAR), actor_id=ACTOR
        )
        level = curriculum.add_level(matrix.id, curriculum.LevelInput(sequence=1, name="1º"), actor_id=ACTOR)
        curriculum.add_component(
            matrix.id,
            curriculum.ComponentInput(subject_id=math.id, level_id=level.id, workload_hours=Decimal("80")),
            actor_id=ACTOR,
        )
        curriculum.activate_curriculum(matrix.id, actor_id=ACTOR)
        group = cs.create_class_group(
            cs.ClassGroupInput(
                unit_id=unit.id, academic_period_id=period.id, level_id=level.id, name="1º A", shift="morning",
                capacity=25,
            ),
            actor_id=ACTOR,
        )  # fmt: skip
        section = group.sections.get()
        return World(unit_id=unit.id, other_unit_id=other.id, group_id=group.id, section_id=section.id)


@dataclass
class Cast:
    director: Any
    teacher_in_group: Any
    teacher_other: Any
    secretary_other_unit: Any


@pytest.fixture
def cast(tenants: list[Any], make_member: Any, world: World) -> Cast:
    tenant = tenants[0]
    director = _member(tenant, make_member, "director")
    in_group = _member(tenant, make_member, "teacher", world.unit_id)
    other = _member(tenant, make_member, "teacher", world.unit_id)
    secretary = _member(tenant, make_member, "secretary", world.other_unit_id)
    with schema_context(tenant.schema_name):
        teacher_id = _teacher_for(in_group, "Ana Professora")
        _teacher_for(other, "Bruno Professor")
        cs.assign_teacher(
            world.section_id, cs.AssignmentInput(teacher_id=teacher_id, valid_from=date(YEAR, 1, 1)), actor_id=ACTOR
        )
    return Cast(director, in_group, other, secretary)


def _post(api: Any, host: str, path: str, body: dict[str, Any] | None = None) -> Any:
    return api.post(f"{BASE}{path}", body or {}, format="json", HTTP_HOST=host)


def _draft(api: Any, host: str, **extra: Any) -> dict[str, Any]:
    body = {"title": "Reunião pedagógica", "body": "Sexta, às 14h.", **extra}
    response = _post(api, host, "/announcements/", body)
    assert response.status_code == 201, response.json()
    data: dict[str, Any] = response.json()
    return data


# ------------------------------------------------------------------ publicação e caixa de entrada


def test_publish_segments_by_role_and_unit_and_sends_email(
    api: Any, tenants: list[Any], cast: Cast, world: World
) -> None:
    host = _session(api, tenants[0], cast.director)
    draft = _draft(api, host, unit_ids=[str(world.unit_id)], role_codes=["teacher"], requires_ack=True)
    assert draft["status"] == "draft"
    assert draft["unit_names"] == ["Sede"]

    preview = _post(api, host, "/audience-preview/", {"unit_ids": [str(world.unit_id)], "role_codes": ["teacher"]})
    assert preview.json() == {"recipients": 2}
    assert _post(api, host, "/audience-preview/", ["lista"]).status_code == 400

    mail.outbox.clear()
    published = _post(api, host, f"/announcements/{draft['id']}/publish/")
    assert published.status_code == 200, published.json()
    assert published.json()["status"] == "published"
    assert published.json()["recipients_total"] == 2
    assert sorted(m.to[0] for m in mail.outbox) == sorted([cast.teacher_in_group.email, cast.teacher_other.email])
    assert mail.outbox[0].subject == "Novo comunicado: Reunião pedagógica"
    assert "Sexta, às 14h." in mail.outbox[0].body

    # Publicado não muda nem é excluído; arquiva-se.
    again = _post(api, host, f"/announcements/{draft['id']}/publish/")
    assert again.status_code == 422
    assert again.json()["code"] == "announcement_not_draft"
    blocked = api.put(
        f"{BASE}/announcements/{draft['id']}/", {"title": "x", "body": "y"}, format="json", HTTP_HOST=host
    )
    assert blocked.status_code == 422

    # Destinatário: caixa de entrada, leitura e confirmação.
    host = _session(api, tenants[0], cast.teacher_in_group)
    summary = api.get(f"{BASE}/inbox/summary/", HTTP_HOST=host).json()
    assert summary == {"unread": 1, "pending_ack": 1}
    inbox = api.get(f"{BASE}/inbox/", HTTP_HOST=host).json()
    assert [i["title"] for i in inbox] == ["Reunião pedagógica"]
    assert _post(api, host, f"/inbox/{draft['id']}/read/").json()["read_at"]
    ack = _post(api, host, f"/inbox/{draft['id']}/acknowledge/")
    assert ack.status_code == 200
    assert ack.json()["acknowledged_at"]
    assert api.get(f"{BASE}/inbox/summary/", HTTP_HOST=host).json() == {"unread": 0, "pending_ack": 0}

    # Acompanhamento pela direção.
    host = _session(api, tenants[0], cast.director)
    detail = api.get(f"{BASE}/announcements/{draft['id']}/", HTTP_HOST=host).json()
    assert (detail["read_total"], detail["ack_total"]) == (1, 1)
    recipients = api.get(f"{BASE}/announcements/{draft['id']}/recipients/", HTTP_HOST=host).json()["results"]
    assert len(recipients) == 2
    assert sum(1 for r in recipients if r["acknowledged_at"]) == 1

    archived = _post(api, host, f"/announcements/{draft['id']}/archive/")
    assert archived.json()["status"] == "archived"
    host = _session(api, tenants[0], cast.teacher_in_group)
    assert api.get(f"{BASE}/inbox/", HTTP_HOST=host).json() == []


def test_class_group_audience_reaches_only_allocated_teachers(
    api: Any, tenants: list[Any], cast: Cast, world: World
) -> None:
    host = _session(api, tenants[0], cast.director)
    draft = _draft(api, host, class_group_ids=[str(world.group_id)], send_email=False)
    assert draft["unit_ids"] == [str(world.unit_id)]
    mail.outbox.clear()
    published = _post(api, host, f"/announcements/{draft['id']}/publish/").json()
    assert published["recipients_total"] == 1
    assert mail.outbox == []
    host = _session(api, tenants[0], cast.teacher_other)
    assert api.get(f"{BASE}/inbox/", HTTP_HOST=host).json() == []
    # Comunicado de quem não é destinatário: 404; confirmação de comunicado que não a exige: 422.
    assert _post(api, host, f"/inbox/{draft['id']}/read/").status_code == 404
    host = _session(api, tenants[0], cast.teacher_in_group)
    no_ack = _post(api, host, f"/inbox/{draft['id']}/acknowledge/")
    assert no_ack.status_code == 422
    assert no_ack.json()["code"] == "ack_not_required"


def test_email_preference_is_respected(api: Any, tenants: list[Any], cast: Cast, world: World) -> None:
    host = _session(api, tenants[0], cast.teacher_other)
    prefs = api.get(f"{BASE}/preferences/", HTTP_HOST=host).json()
    assert {"category": "announcement", "channel": "email", "enabled": True} in prefs
    updated = api.put(
        f"{BASE}/preferences/",
        {"category": "announcement", "channel": "email", "enabled": False},
        format="json",
        HTTP_HOST=host,
    )
    assert {"category": "announcement", "channel": "email", "enabled": False} in updated.json()

    host = _session(api, tenants[0], cast.director)
    draft = _draft(api, host, unit_ids=[str(world.unit_id)], role_codes=["teacher"])
    mail.outbox.clear()
    _post(api, host, f"/announcements/{draft['id']}/publish/")
    assert [m.to[0] for m in mail.outbox] == [cast.teacher_in_group.email]


def test_unit_scope_and_validation(api: Any, tenants: list[Any], cast: Cast, world: World) -> None:
    host = _session(api, tenants[0], cast.director)
    sede = _draft(api, host, unit_ids=[str(world.unit_id)])
    nobody = _draft(api, host, unit_ids=[str(world.other_unit_id)], role_codes=["counselor"])
    empty = _post(api, host, f"/announcements/{nobody['id']}/publish/")
    assert empty.status_code == 422
    assert empty.json()["code"] == "audience_empty"
    bad = _post(api, host, "/announcements/", {"title": "x", "body": "y", "role_codes": ["support"]})
    assert bad.status_code == 422

    # Secretaria só da filial: não vê o comunicado da sede nem publica para todas as unidades.
    host = _session(api, tenants[0], cast.secretary_other_unit)
    titles = [a["id"] for a in api.get(f"{BASE}/announcements/", HTTP_HOST=host).json()]
    assert titles == [nobody["id"]]
    assert api.get(f"{BASE}/announcements/{sede['id']}/", HTTP_HOST=host).status_code == 404
    everyone = _post(api, host, "/announcements/", {"title": "x", "body": "y"})
    assert everyone.status_code == 403
    options = api.get(f"{BASE}/audience-options/", HTTP_HOST=host).json()
    assert [u["name"] for u in options["units"]] == ["Filial"]
    assert options["class_groups"] == []
    assert "support" not in [r["id"] for r in options["roles"]]
    deleted = api.delete(f"{BASE}/announcements/{nobody['id']}/", HTTP_HOST=host)
    assert deleted.status_code == 204

    # Professor não administra comunicados.
    host = _session(api, tenants[0], cast.teacher_in_group)
    assert api.get(f"{BASE}/announcements/", HTTP_HOST=host).status_code == 403


def test_templates_drive_the_email(api: Any, tenants: list[Any], cast: Cast, world: World) -> None:
    host = _session(api, tenants[0], cast.director)
    # O flush dos testes transacionais apaga o modelo semeado pela migração 0002: recria-o.
    seed = {"code": "announcement.published", "name": "Comunicado", "channel": "email"}
    seeded = _post(api, host, "/templates/", {**seed, "subject": "${title}", "body": "${body}"}).json()
    assert seeded["code"] == "announcement.published"
    body = {**seeded, "subject": "[Escola] ${title}", "body": "Prezado(a) ${name}: ${body}"}
    assert api.put(f"{BASE}/templates/{seeded['id']}/", body, format="json", HTTP_HOST=host).status_code == 200
    renamed = api.put(f"{BASE}/templates/{seeded['id']}/", {**body, "code": "outro"}, format="json", HTTP_HOST=host)
    assert renamed.json()["code"] == "code_immutable"
    created = _post(api, host, "/templates/", {"code": "aviso", "name": "Aviso", "channel": "push", "body": "Oi"})
    assert created.status_code == 201
    duplicate = _post(api, host, "/templates/", {"code": "aviso", "name": "Aviso", "channel": "push", "body": "Oi"})
    assert duplicate.json()["errors"]["code"]
    no_subject = _post(api, host, "/templates/", {"code": "x", "name": "X", "channel": "email", "body": "Oi"})
    assert no_subject.status_code == 422

    draft = _draft(api, host, class_group_ids=[str(world.group_id)])
    mail.outbox.clear()
    _post(api, host, f"/announcements/{draft['id']}/publish/")
    assert mail.outbox[0].subject == "[Escola] Reunião pedagógica"
    assert mail.outbox[0].body == "Prezado(a) Pessoa de Teste: Sexta, às 14h."


def test_email_batch_skips_inactive_members_and_retries_failures(
    tenants: list[Any], cast: Cast, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    from apps.identity.models import TenantMembership

    with schema_context(tenants[0].schema_name):
        announcement = comm.create_announcement(
            comm.AnnouncementInput(title="T", body="B", unit_ids=[world.unit_id], role_codes=["teacher"]),
            actor_id=ACTOR,
        )
        monkeypatch.setattr("apps.communication.services.transaction.on_commit", lambda fn: None)
        comm.publish_announcement(announcement.id, actor_id=ACTOR)
        assert EmailDelivery.objects.filter(status="pending").count() == 2
        TenantMembership.objects.filter(user=cast.teacher_other).update(status="suspended")

        def boom(self: Any, to: str, subject: str, body: str) -> str:
            raise OSError("smtp indisponível")

        monkeypatch.setattr("apps.communication.email.DjangoEmailProvider.send", boom)
        with transaction.atomic():
            assert send_batch() == 0
        rows = {r.user_id: r for r in EmailDelivery.objects.all()}
        assert rows[cast.teacher_other.id].status == "skipped"
        failing = rows[cast.teacher_in_group.id]
        assert (failing.status, failing.attempts, failing.last_error) == ("pending", 1, "OSError")
        EmailDelivery.objects.filter(id=failing.id).update(attempts=4)
        with transaction.atomic():
            send_batch()
        assert EmailDelivery.objects.get(id=failing.id).status == "failed"
        assert Announcement.objects.get(id=announcement.id).recipients_total == 2


def test_module_must_be_enabled(api: Any, tenants: list[Any], cast: Cast) -> None:
    from apps.platform.services.catalog import set_tenant_module

    set_tenant_module(tenants[0], "communication", enabled=False, reason="teste")
    host = _session(api, tenants[0], cast.teacher_in_group)
    blocked = api.get(f"{BASE}/inbox/", HTTP_HOST=host)
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "module_not_enabled"


def test_push_subscription_and_delivery(
    api: Any, tenants: list[Any], cast: Cast, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    from django.test import override_settings

    from apps.communication.models import PushDelivery, PushSubscription
    from apps.communication.tasks import send_push_batch

    monkeypatch.setattr(settings, "VAPID_PRIVATE_KEY", "")  # independe do .env local
    from apps.communication.tests.test_webpush import PRIVATE, _browser
    from apps.communication.webpush import PushGoneError

    _, p256dh, _, auth = _browser()
    endpoint = "https://fcm.googleapis.com/fcm/send/abc"
    host = _session(api, tenants[0], cast.teacher_in_group)
    assert api.get(f"{BASE}/push/config/", HTTP_HOST=host).json() == {"enabled": False, "public_key": ""}
    bad = _post(
        api,
        host,
        "/push/subscriptions/",
        {"endpoint": "https://evil.example.com/x", "keys": {"p256dh": p256dh, "auth": auth}},
    )
    assert bad.json()["code"] == "push_endpoint_not_allowed"
    weak = _post(api, host, "/push/subscriptions/", {"endpoint": endpoint, "keys": {"p256dh": "x", "auth": auth}})
    assert weak.json()["code"] == "push_keys_invalid"
    ok = _post(api, host, "/push/subscriptions/", {"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}})
    assert ok.status_code == 204

    host = _session(api, tenants[0], cast.director)
    draft = _draft(api, host, class_group_ids=[str(world.group_id)], send_email=False, body="x " * 100)
    sent: list[tuple[str, bytes]] = []

    class FakeProvider:
        def send(self, endpoint: str, p256dh: str, auth: str, payload: bytes) -> None:
            sent.append((endpoint, payload))

    with override_settings(VAPID_PRIVATE_KEY=PRIVATE):
        monkeypatch.setattr("apps.communication.tasks.push_provider", lambda: FakeProvider())
        _post(api, host, f"/announcements/{draft['id']}/publish/")
    assert len(sent) == 1
    assert sent[0][0] == endpoint
    assert b'"url": "/portal/avisos"' in sent[0][1]

    with schema_context(tenants[0].schema_name):
        row = PushDelivery.objects.get()
        assert (row.status, len(row.body)) == ("sent", 140)

        # Serviço responde 410: a assinatura some e a entrega é descartada.
        PushDelivery.objects.filter(id=row.id).update(status="pending")

        class GoneProvider:
            def send(self, *args: Any) -> None:
                raise PushGoneError("410")

        monkeypatch.setattr("apps.communication.tasks.push_provider", lambda: GoneProvider())
        with transaction.atomic():
            assert send_push_batch() == 0
        assert PushSubscription.objects.count() == 0
        assert PushDelivery.objects.get().status == "skipped"

        # Push desligado (sem chaves): descarta.
        PushDelivery.objects.update(status="pending")
        monkeypatch.setattr("apps.communication.tasks.push_provider", lambda: None)
        with transaction.atomic():
            send_push_batch()
        assert PushDelivery.objects.get().last_error == "Push desligado."

    host = _session(api, tenants[0], cast.teacher_in_group)
    gone = api.delete(f"{BASE}/push/subscriptions/", {"endpoint": endpoint}, format="json", HTTP_HOST=host)
    assert gone.status_code == 204


def test_push_failures_retry_and_respect_preference(
    tenants: list[Any], cast: Cast, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    from apps.communication.models import PushDelivery, PushSubscription
    from apps.communication.tasks import send_push_batch
    from apps.communication.tests.test_webpush import _browser

    _, p256dh, _, auth = _browser()
    with schema_context(tenants[0].schema_name):
        for user, suffix in ((cast.teacher_in_group, "a"), (cast.teacher_other, "b")):
            comm.subscribe_push(user.id, f"https://fcm.googleapis.com/fcm/send/{suffix}", p256dh, auth)
        comm.set_preference(cast.teacher_other.id, "announcement", "push", enabled=False)
        announcement = comm.create_announcement(
            comm.AnnouncementInput(
                title="T", body="B", unit_ids=[world.unit_id], role_codes=["teacher"], send_email=False
            ),
            actor_id=ACTOR,
        )
        monkeypatch.setattr("apps.communication.services.transaction.on_commit", lambda fn: None)
        comm.publish_announcement(announcement.id, actor_id=ACTOR)
        assert list(PushDelivery.objects.values_list("user_id", flat=True)) == [cast.teacher_in_group.id]

        class Boom:
            def send(self, *args: Any) -> None:
                raise OSError("rede")

        monkeypatch.setattr("apps.communication.tasks.push_provider", lambda: Boom())
        with transaction.atomic():
            send_push_batch()
        row = PushDelivery.objects.get()
        assert (row.status, row.attempts, row.last_error) == ("pending", 1, "OSError")
        PushDelivery.objects.update(attempts=4)
        with transaction.atomic():
            send_push_batch()
        assert PushDelivery.objects.get().status == "failed"
        # Sem navegador inscrito: descartado.
        PushSubscription.objects.all().delete()
        PushDelivery.objects.update(status="pending", attempts=0)
        with transaction.atomic():
            send_push_batch()
        assert PushDelivery.objects.get().last_error == "Sem navegador inscrito."
