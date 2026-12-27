"""Régua de cobrança e inadimplência: HU-FIN-005 (RF-FIN-008, RN-FIN-009), T-151."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from unittest import mock

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.communication.models import EmailDelivery, NotificationPreference
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.enrollment.tests.test_movements_api import _move, active  # noqa: F401
from apps.finance import calc, dunning, tasks
from apps.finance.models import Charge, DunningNotice, DunningStep, Installment
from apps.finance.receivables import OpenBalance, import_balance
from apps.finance.tests.test_finance_api import _call, _get, _rows, billing  # noqa: F401
from apps.finance.tests.test_payments_api import _as, _as_finance, _make_late, _pay, owing  # noqa: F401
from apps.institution import services as institution
from apps.people.models import GuardianshipLink, Person
from apps.platform.services.catalog import set_tenant_module

MONDAY = date(2027, 3, 8)
SATURDAY = date(2027, 3, 13)


@pytest.mark.parametrize(
    ("due", "offset", "weekdays_only", "expected"),
    [
        (MONDAY, 0, True, MONDAY),
        (SATURDAY, 0, True, date(2027, 3, 12)),  # adiantado para sexta
        (SATURDAY + timedelta(days=1), 0, True, date(2027, 3, 12)),
        (SATURDAY, 0, False, SATURDAY),
        (date(2027, 3, 16), -3, True, date(2027, 3, 12)),  # sábado vira sexta
        (date(2027, 3, 8), 5, True, date(2027, 3, 15)),  # sábado vira segunda
        (date(2027, 3, 9), 5, True, date(2027, 3, 15)),
    ],
)
def test_dia_do_contato(due: date, offset: int, weekdays_only: bool, expected: date) -> None:
    assert calc.contact_day(due, offset, weekdays_only=weekdays_only) == expected


def test_janela_da_etapa() -> None:
    def ready(offset: int, today: date) -> bool:
        return calc.is_contact_day(MONDAY, offset, today, weekdays_only=False)

    assert [ready(5, MONDAY + timedelta(days=d)) for d in (4, 5, 8, 9)] == [False, True, True, False]
    # O aviso de antes do vencimento nunca sai depois dele, nem com a tarefa atrasada.
    assert [ready(-1, MONDAY + timedelta(days=d)) for d in (-2, -1, 0, 1)] == [False, True, True, False]


def test_faixas_de_atraso() -> None:
    assert [calc.bucket(d) for d in (1, 30, 31, 60, 61, 90, 91)] == [0, 0, 1, 1, 2, 2, 3]


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, datetime]]:
    """Hoje, às 10 h, contando fim de semana: o teste não depende do dia em que roda."""
    state = {"now": timezone.localtime().replace(hour=10, minute=0)}
    monkeypatch.setattr(dunning.timezone, "localtime", lambda *a: state["now"])
    return state


@pytest.fixture
def ruled(api: Any, owing: dict[str, Any], make_member: Any, clock: dict[str, datetime]) -> dict[str, Any]:  # noqa: F811
    """A responsável tem acesso ao portal; régua com lembretes 3 dias antes e 5 depois; sem regra de fim de semana."""
    guardian = make_member(owing["tenant"], roles=())
    owing["guardian"] = guardian
    with schema_context(owing["tenant"].schema_name):
        Person.objects.filter(id=owing["mother"]).update(user_id=guardian.id)
        institution.set_parameter("finance.dunning_weekdays_only", False, unit_id=None, actor_id=uuid.uuid4())
    for offset, subject in ((-3, "Vence em breve"), (5, "Em aberto")):
        body = {"offset_days": offset, "subject": subject, "message": "Olá da escola.", "is_active": True}
        assert _call(api, owing, "post", "/dunning/steps/", body).status_code == 201
    owing["clock"] = clock
    return owing


def _due_in(w: dict[str, Any], index: int, days: int) -> None:
    _make_late(w, _rows(w)[index], -days)


def _send(w: dict[str, Any]) -> int:
    with schema_context(w["tenant"].schema_name):
        return dunning.send_due()


def _emails(w: dict[str, Any]) -> list[EmailDelivery]:
    with schema_context(w["tenant"].schema_name):
        return list(EmailDelivery.objects.filter(category="billing").order_by("created_at"))


def _notices(w: dict[str, Any]) -> list[tuple[int | None, str]]:
    with schema_context(w["tenant"].schema_name):
        return list(DunningNotice.objects.values_list("offset_days", "outcome"))


@pytest.mark.postgres
def test_lembrete_antes_do_vencimento_uma_vez(ruled: dict[str, Any]) -> None:
    _due_in(ruled, 0, 3)
    _due_in(ruled, 1, 40)
    assert (_send(ruled), _send(ruled)) == (1, 0)
    (email,) = _emails(ruled)
    due = _rows(ruled)[0].due_date
    assert (email.subject, email.user_id) == ("Vence em breve", ruled["guardian"].id)
    # Pontualidade de 10%: o valor é o de quem paga hoje.
    assert f"Lia Souza: parcela 1 de 4, R$ 225,00, vence em {due:%d/%m/%Y}" in email.body
    assert "parcela 2" not in email.body

    # Com o vencimento novo, a régua recomeça.
    _due_in(ruled, 0, 2)
    assert _send(ruled) == 1


@pytest.mark.postgres
def test_uma_mensagem_reune_as_parcelas_da_etapa(ruled: dict[str, Any]) -> None:
    _due_in(ruled, 0, -5)
    _due_in(ruled, 1, -6)
    assert _send(ruled) == 1
    (email,) = _emails(ruled)
    assert "parcela 1 de 4" in email.body and "parcela 2 de 4" in email.body
    assert "há 5 dias" in email.body
    assert _notices(ruled) == [(5, "sent"), (5, "sent")]


@pytest.mark.postgres
def test_quem_nao_recebe(api: Any, ruled: dict[str, Any]) -> None:
    schema = ruled["tenant"].schema_name
    _due_in(ruled, 0, -5)
    ruled["clock"]["now"] = ruled["clock"]["now"].replace(hour=20)
    assert _send(ruled) == 0  # fora do horário: fica para depois
    ruled["clock"]["now"] = ruled["clock"]["now"].replace(hour=9)
    with schema_context(schema):
        item = Installment.objects.order_by("sequence").first()
        review = Charge.objects.create(
            installment=item, provider="fake", amount=1, due_date=item.due_date, late_fee_pct=0,
            late_interest_pct=0, punctuality_pct=0, status="review",
        )  # fmt: skip
    assert _send(ruled) == 0  # pagamento em conferência
    with schema_context(schema):
        review.delete()
        NotificationPreference.objects.create(
            user_id=ruled["guardian"].id, category="billing", channel="email", enabled=False
        )
    assert _send(ruled) == 0
    assert _notices(ruled) == [(5, "muted")]

    # Responsável sem acesso ao aluno (RN-CAD-005).
    _due_in(ruled, 1, -5)
    with schema_context(schema):
        GuardianshipLink.objects.filter(guardian_id=ruled["mother"]).update(
            access_restricted=True, restriction_document_id=uuid.uuid4()
        )
    assert _send(ruled) == 0
    assert _notices(ruled) == [(5, "muted"), (5, "no_access")]

    # Parcela paga, etapa desligada ou módulo fora do plano.
    _due_in(ruled, 2, -5)
    with schema_context(schema):
        GuardianshipLink.objects.update(access_restricted=False)
        NotificationPreference.objects.all().delete()
        DunningStep.objects.update(is_active=False)
    assert _send(ruled) == 0
    with schema_context(schema):
        DunningStep.objects.update(is_active=True)
    set_tenant_module(ruled["tenant"], "finance", enabled=False, reason="teste")
    assert _send(ruled) == 0
    set_tenant_module(ruled["tenant"], "finance", enabled=True, reason="teste")
    with schema_context(schema):
        tasks.send_reminders()
    assert len(_emails(ruled)) == 1
    assert tasks.send_reminders_all_tenants() >= 1


@pytest.mark.postgres
def test_so_a_etapa_mais_recente_sai(api: Any, ruled: dict[str, Any]) -> None:
    body = {"offset_days": 7, "subject": "Sete dias", "message": "Oi.", "is_active": True}
    _call(api, ruled, "post", "/dunning/steps/", body)
    _due_in(ruled, 0, -7)  # a de 5 dias ainda está na tolerância
    assert (_send(ruled), _send(ruled)) == (1, 0)
    assert [e.subject for e in _emails(ruled)] == ["Sete dias"]


@pytest.mark.postgres
def test_fim_de_semana(ruled: dict[str, Any]) -> None:
    with schema_context(ruled["tenant"].schema_name):
        institution.set_parameter("finance.dunning_weekdays_only", True, unit_id=None, actor_id=uuid.uuid4())
        window = dunning.contact_window(None)
    saturday = datetime(2027, 3, 13, 10, tzinfo=timezone.get_current_timezone())
    assert not window.is_open(saturday)
    assert window.is_open(saturday + timedelta(days=2))


@pytest.mark.postgres
def test_lembrete_manual(api: Any, ruled: dict[str, Any]) -> None:
    path = f"/delinquency/{ruled['mother']}/reminder/"
    assert _call(api, ruled, "post", path).json()["code"] == "payer_without_overdue"
    _due_in(ruled, 0, -40)
    _due_in(ruled, 1, -2)
    ruled["clock"]["now"] = ruled["clock"]["now"].replace(hour=22)
    assert _call(api, ruled, "post", path).json()["code"] == "outside_contact_hours"
    ruled["clock"]["now"] = ruled["clock"]["now"].replace(hour=10)
    assert _call(api, ruled, "post", path).json() == {"outcome": "sent"}
    (email,) = _emails(ruled)
    assert email.subject == "Em aberto"
    assert "R$ 258,33" in email.body  # 250 + 2% + 1% ao mês por 40 dias
    again = _call(api, ruled, "post", path)
    assert (again.status_code, again.json()["code"]) == (409, "reminder_already_sent")
    row = _get(api, ruled, "/delinquency/").json()["results"][0]
    assert (row["last_notice"]["outcome"], row["can_remind"]) == ("sent", False)
    with schema_context(ruled["tenant"].schema_name):
        assert AuditEntry.objects.filter(entity_type="finance.DunningNotice").count() == 1


@pytest.mark.postgres
def test_lembrete_manual_sem_acesso_ao_portal(api: Any, owing: dict[str, Any], clock: Any) -> None:  # noqa: F811
    with schema_context(owing["tenant"].schema_name):
        institution.set_parameter("finance.dunning_weekdays_only", False, unit_id=None, actor_id=uuid.uuid4())
    _due_in(owing, 0, -40)
    path = f"/delinquency/{owing['mother']}/reminder/"
    assert _call(api, owing, "post", path).json() == {"outcome": "no_access"}
    assert _get(api, owing, "/delinquency/").json()["results"][0]["can_remind"] is True


@pytest.mark.postgres
def test_inadimplencia(api: Any, owing: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    empty = _get(api, owing, "/delinquency/").json()
    assert (empty["count"], empty["rate"], empty["amount"]) == (0, None, "0.00")
    _due_in(owing, 0, -40)
    _due_in(owing, 1, -10)
    _due_in(owing, 2, -5)
    paid = _pay(api, owing, _rows(owing)[2], "255.42")
    assert paid.status_code == 200, paid.json()
    with schema_context(owing["tenant"].schema_name):
        import_balance(
            OpenBalance(
                owing["child"], owing["mother"], owing["unit"], "Mensalidade 05/2026",
                timezone.localdate() - timedelta(days=200), Decimal("100.00"),
            )
        )  # fmt: skip
    data = _get(api, owing, "/delinquency/").json()
    assert (data["count"], data["installments"], data["amount"]) == (1, 3, "600.00")
    assert [b["amount"] for b in data["buckets"]] == ["250.00", "250.00", "0.00", "100.00"]
    assert data["rate"] == "66.7"  # duas de três vencidas; o saldo importado não conta
    (row,) = data["results"]
    assert (row["payer_name"], row["students"], row["max_delay"]) == ("Rita Souza", ["Lia Souza"], 200)
    assert Decimal(row["updated_amount"]) == Decimal("258.33") + Decimal("255.83") + 100
    assert _get(api, owing, "/delinquency/?q=ninguem").json()["count"] == 0
    assert _get(api, owing, "/delinquency/?q=rita").json()["count"] == 1
    assert _get(api, owing, f"/delinquency/?unit={owing['other']}").json()["count"] == 0

    _as(api, owing, make_member, "director")
    seen = _get(api, owing, "/delinquency/").json()
    assert (seen["count"], seen["results"][0]["can_remind"]) == (1, False)
    assert _call(api, owing, "post", f"/delinquency/{owing['mother']}/reminder/").status_code == 403
    _as(api, owing, make_member, "finance", owing["other"])
    assert _get(api, owing, "/delinquency/").json()["count"] == 0
    hidden = _call(api, owing, "post", f"/delinquency/{owing['mother']}/reminder/")
    assert hidden.json()["code"] == "payer_without_overdue"
    _as(api, owing, make_member, "secretary")
    assert _get(api, owing, "/delinquency/").status_code == 403


@pytest.mark.postgres
def test_configurar_a_regua(api: Any, owing: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    created = _call(api, owing, "post", "/dunning/suggested/")
    assert [(x["offset_days"], x["is_active"]) for x in created.json()] == [(-3, False), (0, False), (5, False)]
    assert _call(api, owing, "post", "/dunning/suggested/").json()["code"] == "dunning_not_empty"
    # Dois cliques juntos: a conferência não viu o outro pedido, e o banco recusou a etapa repetida.
    with mock.patch("apps.finance.dunning.DunningStep.objects.exists", return_value=False):
        raced = _call(api, owing, "post", "/dunning/suggested/")
    assert (raced.status_code, raced.json()["code"]) == (409, "dunning_not_empty")
    first = created.json()[0]
    body = {"offset_days": -5, "subject": "Lembrete", "message": "Oi", "is_active": True}
    changed = _call(api, owing, "put", f"/dunning/steps/{first['id']}/", body)
    assert (changed.json()["offset_days"], changed.json()["is_active"]) == (-5, True)
    for wrong, field in (
        ({"offset_days": 0}, "offset_days"), ({"offset_days": 91}, "offset_days"),
        ({"subject": " "}, "subject"), ({"message": ""}, "message"),
    ):  # fmt: skip
        assert field in _call(api, owing, "post", "/dunning/steps/", {**body, **wrong}).json()["errors"]
    for offset in range(10, 17):
        assert _call(api, owing, "post", "/dunning/steps/", {**body, "offset_days": offset}).status_code == 201
    full = _call(api, owing, "post", "/dunning/steps/", {**body, "offset_days": 50})
    assert full.json()["code"] == "dunning_too_many_steps"
    assert _call(api, owing, "delete", f"/dunning/steps/{first['id']}/").status_code == 204
    assert _call(api, owing, "delete", f"/dunning/steps/{first['id']}/").status_code == 404
    data = _get(api, owing, "/dunning/").json()
    assert (len(data["steps"]), data["start_hour"], data["end_hour"], data["sent"]) == (9, 9, 18, 0)
    _as(api, owing, make_member, "director")
    assert _get(api, owing, "/dunning/").status_code == 403


def test_previsto_e_recebido_por_mes(api: Any, owing: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    first, second, third, fourth = _rows(owing)
    today = timezone.localdate()
    with schema_context(owing["tenant"].schema_name):
        Installment.objects.filter(id__in=[first.id, second.id]).update(due_date=today)
        Installment.objects.filter(id=third.id).update(due_date=today, status="cancelled")
        Installment.objects.filter(id=fourth.id).update(due_date=today + timedelta(days=62))
    assert _pay(api, owing, first, "225.00").status_code == 200
    _as(api, owing, make_member, "director")
    rows = _get(api, owing, "/monthly/").json()
    assert len(rows) == 6
    # Duas parcelas de R$ 250; a cancelada e a de outro mês ficam fora.
    assert rows[-1] == {"month": str(today.replace(day=1)), "expected": "500.00", "received": "225.00"}
    assert {(r["expected"], r["received"]) for r in rows[:-1]} == {("0.00", "0.00")}

    _as_finance(api, owing)
    assert _call(api, owing, "post", f"/installments/{first.id}/reversal/", {"reason": "Engano"}).status_code == 200
    _as(api, owing, make_member, "finance", owing["other"])
    assert _get(api, owing, "/monthly/").json()[-1]["expected"] == "0.00"
    _as(api, owing, make_member, "director")
    assert _get(api, owing, "/monthly/").json()[-1]["received"] == "0.00"
    _as(api, owing, make_member, "secretary")
    assert _get(api, owing, "/monthly/").status_code == 403
