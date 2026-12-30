"""Rematrícula: HU-MAT-004 (RF-MAT-007, RN-MAT-003), campanha da unidade e pedido pelo portal."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django_tenants.utils import schema_context, tenant_context

from apps.academic.models import ClassResult, EnrollmentResult
from apps.core.exceptions import ConflictError, DomainError
from apps.core.ports import financial_standing, register_financial_standing
from apps.curriculum import class_services
from apps.curriculum import services as curriculum
from apps.curriculum.models import ClassGroup, CurriculumLevel
from apps.enrollment import requirements, services
from apps.enrollment.models import Contract, Enrollment
from apps.enrollment.tests.test_enrollment_api import (  # noqa: F401
    ACTOR,
    BASE,
    YEAR,
    _member,
    _session,
    _student,
    world,
)
from apps.finance import installments, plans
from apps.finance.models import EnrollmentAccount, PaymentPlan
from apps.institution import services as institution
from apps.people.models import GuardianshipLink, Person, PersonDocument
from apps.platform.services.catalog import set_tenant_module

pytestmark = pytest.mark.postgres

PORTAL = f"{BASE}/portal/re-enrollments/"
CAMPAIGNS = f"{BASE}/re-enrollment-campaigns/"


class Overdue:
    """Financeiro de teste: todos os alunos informados estão com parcela vencida."""

    def overdue_students(self, student_ids: set[uuid.UUID]) -> set[uuid.UUID]:
        return student_ids


@pytest.fixture
def finance() -> Iterator[None]:
    previous = financial_standing()
    register_financial_standing(Overdue())
    yield
    register_financial_standing(previous)


@pytest.fixture
def campaign(world: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    """Lia ativa no 1º ano; turma de 2º ano no período seguinte; mãe com acesso ao portal."""
    tenant = world["tenant"]
    user = _member(tenant, make_member, "guardian")
    with schema_context(tenant.schema_name):
        Person.objects.filter(id=world["mother"]).update(user_id=user.id)
        enrollment = services.create_enrollment(
            services.EnrollmentInput(world["child"], world["group"], world["mother"]), can_override_capacity=False
        )
        services.confirm_enrollment(enrollment.id, ACTOR)
        matrix = CurriculumLevel.objects.get(id=enrollment.level_id).curriculum
        level = CurriculumLevel.objects.create(curriculum=matrix, sequence=2, name="2º ano")
        following = institution.create_period(
            institution.PeriodInput(
                unit_id=world["unit"], education_level="basic", kind="annual", name=f"Ano letivo {YEAR + 1}",
                year=YEAR + 1, start_date=date(YEAR + 1, 1, 1), end_date=date(YEAR + 1, 12, 31),
            ),
            actor_id=ACTOR,
        )  # fmt: skip
        group = class_services.create_class_group(
            class_services.ClassGroupInput(
                unit_id=world["unit"], academic_period_id=following.id, level_id=level.id, name="2º A",
                shift="afternoon", capacity=1,
            ),
            actor_id=ACTOR,
        )  # fmt: skip
    return {**world, "user": user, "next": following.id, "next_group": group.id, "level": level.id}


def _payload(c: dict[str, Any], **extra: Any) -> dict[str, Any]:
    today = timezone.localdate()
    return {
        "unit_id": str(c["unit"]), "from_period_id": str(c["period"]), "to_period_id": str(c["next"]),
        "opens_on": today.isoformat(), "closes_on": (today + timedelta(days=10)).isoformat(), **extra,
    }  # fmt: skip


def _open(api: Any, c: dict[str, Any], make_member: Any, **extra: Any) -> tuple[str, dict[str, Any]]:
    host = _session(api, c["tenant"], _member(c["tenant"], make_member, "secretary"))
    created = api.post(CAMPAIGNS, _payload(c, **extra), format="json", HTTP_HOST=host)
    assert created.status_code == 201, created.json()
    return host, created.json()


def _request(api: Any, host: str, c: dict[str, Any], group: Any = None) -> Any:
    body = {"student_id": str(c["child"]), "class_group_id": str(group or c["next_group"])}
    return api.post(PORTAL, body, format="json", HTTP_HOST=host)


def test_campanha_valida_periodos_prazo_e_unicidade(api: Any, campaign: dict[str, Any], make_member: Any) -> None:
    host, created = _open(api, campaign, make_member)
    assert (created["state"], created["summary"]["eligible"], created["summary"]["not_started"]) == ("open", 1, 1)
    past = (timezone.localdate() - timedelta(days=1)).isoformat()
    for extra, field in (
        ({"to_period_id": str(campaign["period"])}, "to_period_id"),
        ({"from_period_id": str(uuid.uuid4())}, "from_period_id"),
        ({"opens_on": past, "closes_on": past}, "closes_on"),
    ):
        refused = api.post(CAMPAIGNS, _payload(campaign, **extra), format="json", HTTP_HOST=host)
        assert (refused.status_code, list(refused.json()["errors"])) == (422, [field])
    twice = api.post(CAMPAIGNS, _payload(campaign), format="json", HTTP_HOST=host)
    assert (twice.status_code, twice.json()["code"]) == (409, "campaign_exists")
    other = _session(
        api, campaign["tenant"], _member(campaign["tenant"], make_member, "secretary", unit_id=campaign["other"])
    )
    assert api.get(CAMPAIGNS, HTTP_HOST=other).json() == []
    assert api.get(f"{CAMPAIGNS}{created['id']}/", HTTP_HOST=other).status_code == 404
    assert api.post(CAMPAIGNS, _payload(campaign), format="json", HTTP_HOST=other).status_code == 403


def test_reprovado_repete_a_serie(api: Any, campaign: dict[str, Any], make_member: Any) -> None:
    """Com reprovação publicada (RF-ACA-007), a oferta é a mesma série; antes disso, a seguinte."""
    _open(api, campaign, make_member)
    with schema_context(campaign["tenant"].schema_name):
        origin = Enrollment.objects.get(academic_period_id=campaign["period"])
        class_services.create_class_group(
            class_services.ClassGroupInput(
                unit_id=campaign["unit"], academic_period_id=campaign["next"], level_id=origin.level_id, name="1º A",
                shift="morning", capacity=5,
            ),
            actor_id=ACTOR,
        )  # fmt: skip
        found = ClassResult.objects.create(
            class_group_id=campaign["group"], unit_id=campaign["unit"], academic_period_id=campaign["period"],
            status="computed",
        )  # fmt: skip
        EnrollmentResult.objects.create(
            class_result=found, enrollment_id=origin.id, student_id=campaign["child"], base_status="failed_grade",
            status="failed_grade", given_hours=10, absent_hours=0, min_attendance_pct=75,
        )  # fmt: skip
    host = _session(api, campaign["tenant"], campaign["user"])
    assert [g["name"] for g in api.get(PORTAL, HTTP_HOST=host).json()[0]["class_groups"]] == ["2º A"]
    with schema_context(campaign["tenant"].schema_name):
        ClassResult.objects.update(status="published")
    assert [g["name"] for g in api.get(PORTAL, HTTP_HOST=host).json()[0]["class_groups"]] == ["1º A"]


def test_responsavel_rematricula_e_reserva_a_vaga(api: Any, campaign: dict[str, Any], make_member: Any) -> None:
    _open(api, campaign, make_member)
    host = _session(api, campaign["tenant"], campaign["user"])
    offer = api.get(PORTAL, HTTP_HOST=host).json()[0]
    assert (offer["current_level_name"], offer["situation"]) == ("1º ano", "not_started")
    assert [(g["name"], g["shift_label"], g["has_seats"]) for g in offer["class_groups"]] == [("2º A", "Tarde", True)]
    assert _request(api, host, campaign, campaign["group"]).status_code == 422  # turma do ano atual
    done = _request(api, host, campaign)
    assert done.status_code == 201, done.json()
    assert (done.json()[0]["situation"], done.json()[0]["enrollment"]["status"]) == ("requested", "pending")
    with schema_context(campaign["tenant"].schema_name):
        renewal = Enrollment.objects.get(academic_period_id=campaign["next"])
        assert (renewal.kind, renewal.financial_guardian_id) == ("re_enrollment", campaign["mother"])
        assert Enrollment.objects.get(academic_period_id=campaign["period"]).status == "active"
    assert _request(api, host, campaign).json()["code"] == "enrollment_duplicate"
    staff = _session(api, campaign["tenant"], _member(campaign["tenant"], make_member, "secretary"))
    row = api.get(CAMPAIGNS, HTTP_HOST=staff).json()[0]
    assert (row["summary"]["requested"], row["summary"]["not_started"]) == (1, 0)
    students = api.get(f"{CAMPAIGNS}{row['id']}/", HTTP_HOST=staff).json()["students"]
    assert students[0]["enrollment_id"] == str(renewal.id)


def test_so_o_responsavel_financeiro_ve_e_pede(api: Any, campaign: dict[str, Any], make_member: Any) -> None:
    _open(api, campaign, make_member)
    with schema_context(campaign["tenant"].schema_name):
        GuardianshipLink.objects.update(is_financial=False)
    host = _session(api, campaign["tenant"], campaign["user"])
    assert api.get(PORTAL, HTTP_HOST=host).json() == []
    assert _request(api, host, campaign).status_code == 404
    api.credentials()
    assert api.get(PORTAL, HTTP_HOST=host).status_code == 401


def test_debito_bloqueia_so_com_parametro(api: Any, campaign: dict[str, Any], make_member: Any, finance: None) -> None:
    _open(api, campaign, make_member)
    host = _session(api, campaign["tenant"], campaign["user"])
    assert api.get(PORTAL, HTTP_HOST=host).json()[0]["situation"] == "not_started"
    with schema_context(campaign["tenant"].schema_name):
        institution.set_parameter("enrollment.block_re_enrollment_with_debt", True, unit_id=None, actor_id=ACTOR)
    assert api.get(PORTAL, HTTP_HOST=host).json()[0]["situation"] == "blocked_debt"
    blocked = _request(api, host, campaign)
    assert (blocked.status_code, blocked.json()["code"]) == (409, "re_enrollment_blocked_debt")


def test_campanha_encerrada_ou_futura_nao_recebe_pedido(api: Any, campaign: dict[str, Any], make_member: Any) -> None:
    tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
    staff, created = _open(api, campaign, make_member, opens_on=tomorrow)
    assert created["state"] == "scheduled"
    guardian = _session(api, campaign["tenant"], campaign["user"])
    guardian_credentials = dict(api._credentials)
    assert api.get(PORTAL, HTTP_HOST=guardian).json() == []
    staff = _session(api, campaign["tenant"], _member(campaign["tenant"], make_member, "secretary"))
    window = {k: _payload(campaign)[k] for k in ("opens_on", "closes_on")}
    path = f"{CAMPAIGNS}{created['id']}/"
    assert api.put(path, window, format="json", HTTP_HOST=staff).json()["state"] == "open"
    assert api.post(f"{path}close/", HTTP_HOST=staff).json()["state"] == "closed"
    assert api.put(path, window, format="json", HTTP_HOST=staff).json()["code"] == "campaign_closed"
    api.credentials(**guardian_credentials)
    assert _request(api, guardian, campaign).status_code == 404


def test_ultima_serie_e_turma_lotada(api: Any, campaign: dict[str, Any], make_member: Any) -> None:
    _open(api, campaign, make_member)
    with schema_context(campaign["tenant"].schema_name):
        rival, parent = _student("Rui Rival", date(YEAR - 8, 1, 1), campaign["unit"], guardian="Eva Rival")
        services.create_enrollment(
            services.EnrollmentInput(rival.id, campaign["next_group"], parent.id), can_override_capacity=False
        )
    host = _session(api, campaign["tenant"], campaign["user"])
    assert api.get(PORTAL, HTTP_HOST=host).json()[0]["class_groups"][0]["has_seats"] is False
    assert _request(api, host, campaign).json()["code"] == "class_group_full"
    with schema_context(campaign["tenant"].schema_name):
        ClassGroup.objects.filter(id=campaign["next_group"]).update(status="closed")
    assert api.get(PORTAL, HTTP_HOST=host).json()[0]["situation"] == "no_class"


def test_documento_pendente_enviado_pelo_portal(api: Any, campaign: dict[str, Any], make_member: Any) -> None:
    with schema_context(campaign["tenant"].schema_name):
        institution.set_parameter("enrollment.require_documents", True, unit_id=None, actor_id=ACTOR)
        requirements.add_requirement("proof_of_address", "financial_guardian", None)
    _open(api, campaign, make_member)
    host = _session(api, campaign["tenant"], campaign["user"])
    renewal = _request(api, host, campaign).json()[0]["enrollment"]
    document = renewal["documents"][0]
    assert (document["status"], document["can_send"]) == ("missing", True)
    path = f"{PORTAL}{renewal['id']}/documents/{document['requirement_id']}/"

    def send() -> Any:
        file = SimpleUploadedFile("conta.pdf", b"%PDF-1.7\n1 0 obj\n", content_type="application/pdf")
        return api.post(path, {"file": file}, format="multipart", HTTP_HOST=host)

    assert send().json()[0]["enrollment"]["documents"][0]["status"] == "pending"
    assert send().json()["code"] == "requirement_already_sent"
    with schema_context(campaign["tenant"].schema_name):
        assert PersonDocument.objects.get().person_id == campaign["mother"]
        stranger = _member(campaign["tenant"], make_member, "guardian")
    host = _session(api, campaign["tenant"], stranger)
    assert send().status_code == 404
    assert api.post(f"{PORTAL}{renewal['id']}/contract/", HTTP_HOST=host).status_code == 404


def test_contrato_gerado_com_o_pedido(api: Any, campaign: dict[str, Any], make_member: Any) -> None:
    from apps.core.models import IntegrationConfig
    from apps.documents.interfaces import publish_template
    from apps.enrollment import contracts
    from apps.people import services as people

    with schema_context(campaign["tenant"].schema_name):
        institution.set_parameter("enrollment.require_contract", True, unit_id=None, actor_id=ACTOR)
        IntegrationConfig.objects.create(
            kind="signature", provider="fake", webhook_token=uuid.uuid4().hex, is_active=True, is_sandbox=True
        )
        publish_template(contracts.TEMPLATE_CODE, title="Contrato", body="Aluno: {{aluno_nome}}", actor_id=ACTOR)
        people.set_contacts(campaign["mother"], [people.ContactInput("email", "rita@example.com", True)])
    _open(api, campaign, make_member)
    host = _session(api, campaign["tenant"], campaign["user"])
    renewal = _request(api, host, campaign).json()[0]["enrollment"]
    assert renewal["contract_status"] in ("queued", "sent")
    if renewal["contract_status"] == "queued":
        with schema_context(campaign["tenant"].schema_name):
            contracts.process(Enrollment.objects.get(id=renewal["id"]).contracts.get().id)
    link = api.post(f"{PORTAL}{renewal['id']}/contract/", HTTP_HOST=host)
    assert link.status_code == 200, link.json()


def test_curriculo_do_ano_seguinte_em_nova_matriz(api: Any, campaign: dict[str, Any], make_member: Any) -> None:
    """A série seguinte é achada pelo curso e pela ordem, mesmo que a matriz tenha mudado de versão."""
    with schema_context(campaign["tenant"].schema_name):
        program = Enrollment.objects.get().program_id
        matrix = curriculum.create_curriculum(
            program, curriculum.CurriculumInput(code="M2", valid_from_year=YEAR + 1), actor_id=ACTOR
        )
        level = curriculum.add_level(matrix.id, curriculum.LevelInput(sequence=2, name="2º ano"), actor_id=ACTOR)
        ClassGroup.objects.filter(id=campaign["next_group"]).update(level_id=level.id)
    _open(api, campaign, make_member)
    host = _session(api, campaign["tenant"], campaign["user"])
    assert _request(api, host, campaign).status_code == 201


# ------------------------------------------------------------------ plano de pagamento (RF-POR-005, ADR-0047)


def _plan_input(c: dict[str, Any], name: str, total: str, count: int, **extra: Any) -> plans.PlanInput:
    return plans.PlanInput(
        unit_id=c["unit"], academic_period_id=c["next"], name=name, total_amount=Decimal(total),
        installments_count=count, first_month=date(YEAR + 1, 1, 1), due_day=10, level_ids=[c["level"]], **extra,
    )  # fmt: skip


@pytest.fixture
def priced(campaign: dict[str, Any]) -> dict[str, Any]:
    """Série seguinte com o plano principal em 12x e a opção à vista."""
    set_tenant_module(campaign["tenant"], "finance", enabled=True, reason="teste")
    with schema_context(campaign["tenant"].schema_name):
        campaign["main"] = plans.save_plan(_plan_input(campaign, "Anual em 12x", "10000", 12))
        campaign["cash"] = plans.save_plan(
            _plan_input(campaign, "À vista", "9000", 1, is_option=True, first_on_enrollment=True)
        )
        plans.save_plan(_plan_input(campaign, "Antigo", "1", 1, is_active=False))
    return campaign


def _choose(api: Any, host: str, c: dict[str, Any], plan: dict[str, Any] | None) -> Any:
    body = {"student_id": str(c["child"]), "class_group_id": str(c["next_group"])}
    if plan:
        body |= {"payment_plan_id": plan["id"], "payment_plan_version": plan["version"]}
    return api.post(PORTAL, body, format="json", HTTP_HOST=host)


def _offered(api: Any, host: str) -> list[dict[str, Any]]:
    return list(api.get(PORTAL, HTTP_HOST=host).json()[0]["class_groups"][0]["payment_plans"])


def test_familia_escolhe_o_plano_e_ele_gera_as_parcelas(api: Any, priced: dict[str, Any], make_member: Any) -> None:
    _open(api, priced, make_member)
    host = _session(api, priced["tenant"], priced["user"])
    main, cash = _offered(api, host)
    assert (main["name"], main["total_amount"], len(main["installments"])) == ("Anual em 12x", "10000.00", 12)
    assert main["installments"][0] == {"sequence": 1, "due_date": f"{YEAR + 1}-01-10", "amount": "833.33"}
    assert main["installments"][-1]["amount"] == "833.37"
    assert (cash["name"], cash["first_on_enrollment"], len(cash["installments"])) == ("À vista", True, 1)

    missing = _choose(api, host, priced, None)
    assert (missing.status_code, list(missing.json()["errors"])) == (422, ["payment_plan_id"])
    done = _choose(api, host, priced, cash)
    assert done.status_code == 201, done.json()
    renewal = done.json()[0]["enrollment"]
    assert (renewal["payment_plan"]["name"], renewal["payment_plan"]["total_amount"]) == ("À vista", "9000.00")

    staff = _session(api, priced["tenant"], _member(priced["tenant"], make_member, "secretary"))
    assert api.get(f"{BASE}/enrollments/{renewal['id']}/", HTTP_HOST=staff).json()["payment_plan_name"] == "À vista"
    with schema_context(priced["tenant"].schema_name):
        # A família já aceitou estas condições: não mudam nem somem, e valem mesmo com o plano desativado.
        assert plans.used_plans([priced["cash"].id, priced["main"].id]) == {priced["cash"].id}
        with pytest.raises(ConflictError):
            plans.save_plan(_plan_input(priced, "À vista", "9500", 1, first_on_enrollment=True), priced["cash"])
        with pytest.raises(ConflictError):
            plans.delete_plan(priced["cash"])
        plans.save_plan(
            _plan_input(priced, "À vista", "9000", 1, is_option=True, first_on_enrollment=True, is_active=False),
            priced["cash"],
        )
        enrollment = services.confirm_enrollment(uuid.UUID(renewal["id"]), ACTOR)
        account = installments.generate(enrollment.id)
        assert account is not None
        assert (account.plan_id, account.total_amount) == (priced["cash"].id, Decimal("9000"))


def test_condicoes_que_mudaram_nao_sao_aceitas(api: Any, priced: dict[str, Any], make_member: Any) -> None:
    _open(api, priced, make_member)
    host = _session(api, priced["tenant"], priced["user"])
    main, cash = _offered(api, host)
    with schema_context(priced["tenant"].schema_name):
        plans.save_plan(_plan_input(priced, "Anual em 12x", "12000", 12), priced["main"])
    other = {"id": str(uuid.uuid4()), "version": cash["version"]}
    for choice in (main, other):
        refused = _choose(api, host, priced, choice)
        assert (refused.status_code, refused.json()["code"]) == (409, "payment_plan_changed")
    with schema_context(priced["tenant"].schema_name):
        assert not Enrollment.objects.filter(academic_period_id=priced["next"]).exists()
    assert _choose(api, host, priced, _offered(api, host)[0]).status_code == 201


def test_sem_financeiro_ou_sem_plano_o_pedido_segue_sem_escolha(
    api: Any, priced: dict[str, Any], make_member: Any
) -> None:
    _open(api, priced, make_member)
    set_tenant_module(priced["tenant"], "finance", enabled=False, reason="teste")
    host = _session(api, priced["tenant"], priced["user"])
    assert _offered(api, host) == []
    done = _choose(api, host, priced, None)
    assert (done.status_code, done.json()[0]["enrollment"]["payment_plan"]) == (201, None)


def test_sem_escolha_vale_o_plano_principal(priced: dict[str, Any]) -> None:
    """Matrícula feita na secretaria: a opção não entra sozinha, e o cancelamento libera o plano."""
    with schema_context(priced["tenant"].schema_name):
        enrollment = services.create_enrollment(
            services.EnrollmentInput(priced["child"], priced["next_group"], priced["mother"]),
            can_override_capacity=False,
        )
        services.confirm_enrollment(enrollment.id, ACTOR)
        account = installments.generate(enrollment.id) or EnrollmentAccount.objects.get()
        assert account.plan_id == priced["main"].id
        with pytest.raises(ConflictError):
            plans.save_plan(_plan_input(priced, "Outro principal", "1", 1))
        assert PaymentPlan.objects.filter(is_option=True, is_active=True).count() == 1


def test_contrato_cita_e_fixa_o_plano(priced: dict[str, Any]) -> None:
    from apps.documents.interfaces import publish_template
    from apps.enrollment import contracts

    body = "{{plano_nome}} {{plano_valor_total}} {{plano_parcelas}} {{plano_vencimentos}}"
    with tenant_context(priced["tenant"]):
        publish_template(contracts.TEMPLATE_CODE, title="Contrato", body=body, actor_id=ACTOR)
        enrollment = services.create_enrollment(
            services.EnrollmentInput(priced["child"], priced["next_group"], priced["mother"]),
            can_override_capacity=False,
        )
        contract = contracts.create_contract(enrollment.id, electronic=False)
        assert contract.status == Contract.Status.SENT
        enrollment.refresh_from_db()
        assert enrollment.payment_plan_id == priced["main"].id
        with pytest.raises(ConflictError):
            plans.save_plan(_plan_input(priced, "Anual em 12x", "12000", 12), priced["main"])
        services.cancel_enrollment(enrollment.id, "Desistiu")
        assert plans.used_plans([priced["main"].id]) == set()
        PaymentPlan.objects.all().delete()
        again = services.create_enrollment(
            services.EnrollmentInput(priced["child"], priced["next_group"], priced["mother"]),
            can_override_capacity=False,
        )
        with pytest.raises(DomainError) as error:
            contracts.create_contract(again.id, electronic=False)
        assert error.value.code == "contract_data_missing"
