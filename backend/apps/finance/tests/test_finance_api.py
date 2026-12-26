"""Planos, parcelas e movimentações: HU-FIN-001 (RF-FIN-001, RF-FIN-002, RF-FIN-014; RN-FIN-001/002)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.core.models import OutboxEvent
from apps.curriculum.models import ClassGroup
from apps.enrollment.models import EnrollmentMovement
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.enrollment.tests.test_movements_api import _move, active  # noqa: F401
from apps.finance import calc, handlers, installments
from apps.finance.models import EnrollmentAccount, Installment, PaymentPlan
from apps.platform.services.catalog import set_tenant_module

pytestmark = pytest.mark.postgres

BASE = "/api/v1/finance"
HANDLERS = {
    "EnrollmentConfirmed": handlers.generate_installments,
    "EnrollmentCancelled": handlers.enrollment_cancelled,
    "EnrollmentLocked": handlers.enrollment_locked,
    "EnrollmentResumed": handlers.enrollment_resumed,
    "EnrollmentTransferred": handlers.enrollment_transferred,
}


@pytest.fixture
def billing(api: Any, active: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    """Lia com matrícula ativa, módulo habilitado e sessão do Financeiro; ainda sem plano."""
    tenant = active["tenant"]
    set_tenant_module(tenant, "finance", enabled=True, reason="teste")
    with schema_context(tenant.schema_name):
        active["level"] = ClassGroup.objects.get(id=active["group"]).level_id
    active["secretary"] = active["host"]
    active["host"] = _session(api, tenant, _member(tenant, make_member, "finance"))
    return active


def _call(api: Any, w: dict[str, Any], method: str, path: str, body: Any = None) -> Any:
    return getattr(api, method)(f"{BASE}{path}", body, format="json", HTTP_HOST=w["host"])


def _get(api: Any, w: dict[str, Any], path: str) -> Any:
    return api.get(f"{BASE}{path}", HTTP_HOST=w["host"])


def _plan_body(w: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "unit_id": str(w["unit"]), "academic_period_id": str(w["period"]), "name": "Anual em 4x",
        "total_amount": "1000.00", "installments_count": 4, "first_month": str(timezone.localdate().replace(day=1)),
        "due_day": 31, "level_ids": [str(w["level"])], **extra,
    }  # fmt: skip


def _plan(api: Any, w: dict[str, Any], **extra: Any) -> dict[str, Any]:
    response = _call(api, w, "post", "/plans/", _plan_body(w, **extra))
    assert response.status_code == 201, response.json()
    return dict(response.json())


def _deliver(w: dict[str, Any]) -> None:
    """Reentrega ao Financeiro todos os eventos de matrícula, sem o inbox: o efeito não pode se repetir."""
    with schema_context(w["tenant"].schema_name):
        for event in OutboxEvent.objects.filter(event_type__in=HANDLERS).order_by("occurred_at"):
            HANDLERS[event.event_type](event)


def _generate(api: Any, w: dict[str, Any], **extra: Any) -> dict[str, Any]:
    response = _call(api, w, "post", "/generate/", {"enrollment_ids": [w["enrollment"]], **extra})
    assert response.status_code == 200, response.json()
    return dict(response.json())


def _rows(w: dict[str, Any]) -> list[Installment]:
    with schema_context(w["tenant"].schema_name):
        return list(Installment.objects.order_by("sequence"))


def test_plano_criar_simular_editar_e_excluir(api: Any, billing: dict[str, Any]) -> None:
    options = _get(api, billing, "/options/").json()
    assert {u["name"] for u in options["units"]} == {"Sede", "Norte"}
    assert options["curricula"][0]["levels"][0]["name"] == "1º ano"

    terms = {"total_amount": "10000.00", "installments_count": 12, "first_month": "2027-01-15", "due_day": 10}
    preview = _call(api, billing, "post", "/plans/preview/", terms).json()
    assert [preview[0]["amount"], preview[11]["amount"], preview[11]["due_date"]] == ["833.33", "833.37", "2027-12-10"]

    plan = _plan(api, billing)
    assert (plan["installment_amount"], plan["is_in_use"], plan["levels"][0]["name"]) == ("250.00", False, "1º ano")
    assert (plan["exit_policy"], plan["late_entry"]) == ("cancel_future", "remaining")

    repeated = _call(api, billing, "post", "/plans/", _plan_body(billing, name="anual EM 4x"))
    assert "name" in repeated.json()["errors"]
    conflict = _call(api, billing, "post", "/plans/", _plan_body(billing, name="Outro"))
    assert (conflict.status_code, conflict.json()["code"]) == (409, "plan_level_conflict")
    spare = _plan(api, billing, name="Outro", is_active=False)
    option = _plan(api, billing, name="À vista", is_option=True)
    assert (option["is_option"], option["is_active"]) == (True, True)
    promoted = _call(api, billing, "put", f"/plans/{option['id']}/", _plan_body(billing, name="À vista"))
    assert (promoted.status_code, promoted.json()["code"]) == (409, "plan_level_conflict")
    assert _call(api, billing, "delete", f"/plans/{option['id']}/").status_code == 204

    changed = _call(api, billing, "put", f"/plans/{plan['id']}/", _plan_body(billing, total_amount="1200"))
    assert changed.json()["installment_amount"] == "300.00"
    assert _call(api, billing, "delete", f"/plans/{spare['id']}/").status_code == 204
    assert [p["name"] for p in _get(api, billing, "/plans/").json()] == ["Anual em 4x"]
    assert _get(api, billing, f"/plans/{spare['id']}/").status_code == 404
    with schema_context(billing["tenant"].schema_name):
        assert AuditEntry.objects.filter(entity_type="finance.PaymentPlan").count() == 6


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", " "),
        ("level_ids", []),
        ("level_ids", [str(uuid.uuid4())]),
        ("installments_count", 25),
        ("due_day", 32),
        ("total_amount", "0.01"),
        ("total_amount", "-1"),
        ("academic_period_id", str(uuid.uuid4())),
    ],
)
def test_plano_invalido(api: Any, billing: dict[str, Any], field: str, value: Any) -> None:
    response = _call(api, billing, "post", "/plans/", _plan_body(billing, **{field: value}))
    assert response.status_code in (400, 422)
    assert field in response.json()["errors"]


def test_matricula_efetivada_gera_as_parcelas_uma_vez(api: Any, billing: dict[str, Any]) -> None:
    plan = _plan(api, billing)
    _deliver(billing)
    _deliver(billing)
    rows = _rows(billing)
    today = timezone.localdate()
    assert [(x.sequence, x.amount) for x in rows] == [(i, Decimal("250.00")) for i in range(1, 5)]
    assert rows[0].due_date == calc.due_in(today.replace(day=1), 31)
    assert _generate(api, billing) == {"generated": 1, "skipped": 0}
    assert len(_rows(billing)) == 4

    detail = _get(api, billing, f"/enrollments/{billing['enrollment']}/").json()
    assert (detail["payer_name"], detail["plan_name"], detail["can_manage"]) == ("Rita Souza", "Anual em 4x", True)
    assert detail["installments"][0]["student_name"] == "Lia Souza"

    # Com parcelas, as condições travam; nome e situação ainda mudam (RN-FIN-001).
    locked = _call(api, billing, "put", f"/plans/{plan['id']}/", _plan_body(billing, due_day=5))
    assert (locked.status_code, locked.json()["code"]) == (409, "plan_in_use")
    renamed = _call(api, billing, "put", f"/plans/{plan['id']}/", _plan_body(billing, name="Novo", is_active=False))
    assert (renamed.status_code, renamed.json()["is_in_use"]) == (200, True)
    assert _call(api, billing, "delete", f"/plans/{plan['id']}/").json()["code"] == "plan_in_use"


def test_sem_plano_fica_pendente_e_gera_depois(api: Any, billing: dict[str, Any]) -> None:
    _deliver(billing)
    assert _rows(billing) == []
    pending = _get(api, billing, "/pending/").json()
    assert (pending["total"], pending["ready_total"], pending["items"][0]["student_name"]) == (1, 0, "Lia Souza")
    assert _generate(api, billing) == {"generated": 0, "skipped": 1}

    _plan(api, billing)
    assert _get(api, billing, "/pending/").json()["ready_total"] == 1
    next_month = calc.add_months(timezone.localdate(), 1)
    far = calc.add_months(next_month, 12)
    assert _generate(api, billing, start_month=str(far)) == {"generated": 0, "skipped": 1}
    assert _generate(api, billing, start_month=str(next_month)) == {"generated": 1, "skipped": 0}
    assert [x.sequence for x in _rows(billing)] == [2, 3, 4]
    assert _get(api, billing, "/pending/").json()["total"] == 0

    unknown = _call(api, billing, "post", "/generate/", {"enrollment_ids": [str(uuid.uuid4())]})
    assert unknown.status_code == 404


def test_modulo_desligado_nao_gera(api: Any, billing: dict[str, Any]) -> None:
    _plan(api, billing)
    set_tenant_module(billing["tenant"], "finance", enabled=False, reason="teste")
    _deliver(billing)
    assert _rows(billing) == []
    assert _get(api, billing, "/installments/").json()["code"] == "module_not_enabled"


def _as_secretary(api: Any, w: dict[str, Any], make_member: Any) -> None:
    w["host"] = _session(api, w["tenant"], _member(w["tenant"], make_member, "secretary"))


def test_cancelamento_da_matricula_cancela_as_seguintes(api: Any, billing: dict[str, Any], make_member: Any) -> None:
    _plan(api, billing)
    _deliver(billing)
    last = _rows(billing)[3]
    waived = _call(api, billing, "post", f"/installments/{last.id}/cancel/", {"reason": "Acordo"})
    assert (waived.json()["status"], waived.json()["cancel_label"]) == ("cancelled", "Financeiro")

    _as_secretary(api, billing, make_member)
    assert _move(api, billing, "cancel").status_code == 201
    _deliver(billing)
    rows = _rows(billing)
    assert [x.status for x in rows] == ["open"] + ["cancelled"] * 3
    assert [x.cancel_source for x in rows] == ["", "movement", "movement", "manual"]
    with schema_context(billing["tenant"].schema_name):
        assert installments.sync(uuid.UUID(billing["enrollment"])) == 0
        # Reingresso do cancelamento devolve só o que a movimentação cancelou.
        EnrollmentMovement.objects.create(
            enrollment_id=billing["enrollment"], kind="return", status="applied", reason="Voltou",
            effective_date=timezone.localdate(), unit_id=billing["unit"], applied_at=timezone.now(),
        )  # fmt: skip
        assert installments.sync(uuid.UUID(billing["enrollment"])) == 2
    assert [x.status for x in _rows(billing)] == ["open"] * 3 + ["cancelled"]


def test_trancamento_proporcional(api: Any, billing: dict[str, Any], make_member: Any) -> None:
    _plan(api, billing, lock_policy="prorate")
    _deliver(billing)
    _as_secretary(api, billing, make_member)
    assert _move(api, billing, "lock").status_code == 201
    _deliver(billing)
    today = timezone.localdate()
    expected = calc.after_moves(
        Decimal("250"), today.replace(day=1), [calc.Move(calc.LOCK, today)], exit_policy="keep", lock_policy="prorate"
    ).amount
    first, *others = _rows(billing)
    assert first.status == ("open" if expected else "cancelled")
    if expected:
        assert (first.amount, first.original_amount) == (expected, Decimal("250.00"))
    assert {x.status for x in others} == {"cancelled"}


def test_transferencia_interna_leva_a_conta(api: Any, billing: dict[str, Any], make_member: Any) -> None:
    _plan(api, billing)
    _deliver(billing)
    _as_secretary(api, billing, make_member)
    moved = _move(api, billing, "internal_transfer", class_group_id=str(billing["north"]))
    assert moved.status_code == 201, moved.json()
    _deliver(billing)
    with schema_context(billing["tenant"].schema_name):
        assert EnrollmentAccount.objects.get().unit_id == billing["other"]
    assert {x.status for x in _rows(billing)} == {"open"}


def test_lista_filtros_totais_e_vencimento(api: Any, billing: dict[str, Any]) -> None:
    _plan(api, billing)
    _deliver(billing)
    first, second, *_ = _rows(billing)
    today = timezone.localdate()
    with schema_context(billing["tenant"].schema_name):
        Installment.objects.filter(id=first.id).update(due_date=today - timedelta(days=1))

    everything = _get(api, billing, "/installments/").json()
    assert (everything["count"], everything["results"][0]["is_overdue"]) == (4, True)
    assert everything["totals"] == {
        "open_count": 4, "open_amount": "1000.00", "overdue_count": 1, "overdue_amount": "250.00",
        "paid_count": 0, "paid_amount": "0.00", "review_count": 0
    }  # fmt: skip
    assert _get(api, billing, "/installments/?status=overdue&q=rita").json()["count"] == 1
    assert _get(api, billing, "/installments/?status=due&q=lia").json()["count"] == 3
    nobody = _get(api, billing, "/installments/?q=ninguem").json()
    assert (nobody["count"], nobody["totals"]["open_amount"]) == (0, "0.00")
    window = f"due_from={today - timedelta(days=2)}&due_to={today - timedelta(days=1)}&unit={billing['unit']}"
    assert _get(api, billing, f"/installments/?{window}").json()["count"] == 1
    assert len(_get(api, billing, "/installments/?page=2&page_size=3").json()["results"]) == 1
    for bad in ("status=x", "unit=x", "due_from=x"):
        assert _get(api, billing, f"/installments/?{bad}").status_code == 422

    path = f"/installments/{second.id}/due-date/"
    moved = _call(api, billing, "post", path, {"due_date": str(today + timedelta(days=9)), "reason": "Pedido"})
    assert moved.json()["due_date"] == str(today + timedelta(days=9))
    past = _call(api, billing, "post", path, {"due_date": str(today - timedelta(days=1)), "reason": "Pedido"})
    assert "due_date" in past.json()["errors"]
    assert _call(api, billing, "post", path, {"due_date": str(today), "reason": " "}).status_code == 400
    assert _call(api, billing, "post", f"/installments/{second.id}/cancel/", {"reason": "Erro"}).status_code == 200
    closed = _call(api, billing, "post", path, {"due_date": str(today), "reason": "Pedido"})
    assert (closed.status_code, closed.json()["code"]) == (409, "installment_not_open")
    with schema_context(billing["tenant"].schema_name):
        reasons = AuditEntry.objects.filter(entity_type="finance.Installment").values_list("reason", flat=True)
        assert set(reasons) == {"Pedido", "Erro"}


def test_permissoes_e_escopo(api: Any, billing: dict[str, Any], make_member: Any) -> None:
    plan = _plan(api, billing)
    _deliver(billing)
    item = _rows(billing)[0]
    cancel = f"/installments/{item.id}/cancel/"

    _as_secretary(api, billing, make_member)
    listed = _get(api, billing, "/installments/").json()
    assert (listed["count"], listed["results"][0]["can_manage"]) == (4, False)
    assert _call(api, billing, "post", cancel, {"reason": "x"}).status_code == 403
    assert _get(api, billing, "/plans/").status_code == 403

    tenant = billing["tenant"]
    billing["host"] = _session(api, tenant, _member(tenant, make_member, "finance", billing["other"]))
    assert _get(api, billing, "/installments/").json()["count"] == 0
    assert _get(api, billing, "/plans/").json() == []
    assert _get(api, billing, f"/plans/{plan['id']}/").status_code == 403
    assert _call(api, billing, "post", "/plans/", _plan_body(billing)).status_code == 403
    assert _call(api, billing, "post", cancel, {"reason": "x"}).status_code == 404
    assert _get(api, billing, f"/enrollments/{billing['enrollment']}/").status_code == 404
    body = {"enrollment_ids": [billing["enrollment"]]}
    assert _call(api, billing, "post", "/generate/", body).status_code == 404

    billing["host"] = _session(api, tenant, _member(tenant, make_member, "teacher"))
    assert _get(api, billing, "/installments/").status_code == 403


def test_banco_garante_um_plano_ativo_por_serie(api: Any, billing: dict[str, Any]) -> None:
    _plan(api, billing)
    spare = _plan(api, billing, name="Reserva", is_active=False)
    enable = _call(api, billing, "put", f"/plans/{spare['id']}/", _plan_body(billing, name="Reserva"))
    assert (enable.status_code, enable.json()["code"]) == (409, "plan_level_conflict")
    with schema_context(billing["tenant"].schema_name):
        kept = PaymentPlan.objects.get(id=spare["id"])
        assert (kept.is_active, kept.levels.count(), kept.first_month.day) == (
            False,
            1,
            1,
        )
