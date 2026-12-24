"""Descontos com alçada, encargos, baixa e estorno: HU-FIN-004, HU-MAT-006 (RN-FIN-003 a 005, 007; RN-MAT-003)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.core.ports import financial_standing
from apps.enrollment.models import Enrollment
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.enrollment.tests.test_movements_api import _move, active  # noqa: F401
from apps.finance import calc
from apps.finance.models import DiscountGrant, Installment, Payment
from apps.finance.tests.test_finance_api import (  # noqa: F401
    _as_secretary,
    _call,
    _deliver,
    _get,
    _plan,
    _plan_body,
    _rows,
    billing,
)
from apps.platform.services.catalog import set_tenant_module

pytestmark = pytest.mark.postgres


@pytest.fixture
def owing(api: Any, billing: dict[str, Any]) -> dict[str, Any]:  # noqa: F811
    """Lia com 4 parcelas de R$ 250; multa 2%, juros 1% ao mês, pontualidade 10%; tipo "Bolsa" criado."""
    _plan(api, billing, late_fee_pct="2", late_interest_pct="1", punctuality_pct="10", stacking="sum")
    _deliver(billing)
    kind = _call(
        api, billing, "post", "/discount-types/", {"name": "Bolsa", "kind": "scholarship", "default_percent": "10"}
    )
    assert kind.status_code == 201, kind.json()
    billing["type"] = kind.json()["id"]
    billing["finance"] = billing["host"]
    billing["finance_auth"] = dict(api._credentials)
    return billing


def _as(api: Any, w: dict[str, Any], make_member: Any, role: str, unit: Any = None) -> None:
    w["host"] = _session(api, w["tenant"], _member(w["tenant"], make_member, role, unit))


def _as_finance(api: Any, w: dict[str, Any]) -> None:
    api.credentials(**w["finance_auth"])


def _discount(api: Any, w: dict[str, Any], percent: str, **extra: Any) -> Any:
    body = {"discount_type_id": w["type"], "percent": percent, "reason": "Avaliação social", **extra}
    return _call(api, w, "post", f"/enrollments/{w['enrollment']}/discounts/", body)


def _pay(api: Any, w: dict[str, Any], item: Installment, total: str, **extra: Any) -> Any:
    body = {"paid_on": str(timezone.localdate()), "method": "pix", "expected_total": total, **extra}
    return _call(api, w, "post", f"/installments/{item.id}/payment/", body)


def _make_late(w: dict[str, Any], item: Installment, days: int) -> None:
    with schema_context(w["tenant"].schema_name):
        Installment.objects.filter(id=item.id).update(due_date=timezone.localdate() - timedelta(days=days))


def test_desconto_dentro_da_alcada_vale_na_hora(api: Any, owing: dict[str, Any]) -> None:
    months = [x.competence for x in _rows(owing)]
    granted = _discount(api, owing, "10", start_month=str(months[1]), end_month=str(months[2]))
    assert (granted.status_code, granted.json()["status"]) == (201, "approved"), granted.json()
    assert [x.discount_amount for x in _rows(owing)] == [0, Decimal("25.00"), Decimal("25.00"), 0]
    detail = _get(api, owing, f"/enrollments/{owing['enrollment']}/").json()
    assert (detail["can_grant"], detail["approval_limit"]) == (True, "20.00")
    assert detail["installments"][1]["net_amount"] == "225.00"
    assert _get(api, owing, "/installments/").json()["totals"]["open_amount"] == "950.00"

    gid = granted.json()["id"]
    body = {"from_month": str(months[2]), "reason": "Fim do convênio"}
    ended = _call(api, owing, "post", f"/discounts/{gid}/revoke/", body)
    assert (ended.json()["status"], ended.json()["end_month"]) == ("revoked", str(months[1]))
    assert [x.discount_amount for x in _rows(owing)] == [0, Decimal("25.00"), 0, 0]
    assert _call(api, owing, "post", f"/discounts/{gid}/revoke/", body).status_code == 409


def test_desconto_acima_da_alcada_espera_a_direcao(api: Any, owing: dict[str, Any], make_member: Any) -> None:
    big = _discount(api, owing, "30").json()
    assert (big["status"], big["total_percent"], big["can_decide"]) == ("pending", "30.00", False)
    assert {x.discount_amount for x in _rows(owing)} == {Decimal(0)}
    assert _call(api, owing, "post", f"/discounts/{big['id']}/decision/", {"approve": True}).status_code == 403

    # Dividir a bolsa em duas não escapa da alçada: 15% + 10% passa de 20%.
    assert _discount(api, owing, "15").json()["status"] == "approved"
    split = _discount(api, owing, "10").json()
    assert (split["status"], split["total_percent"]) == ("pending", "25.00")

    _as(api, owing, make_member, "director")
    assert _get(api, owing, "/installments/").status_code == 403
    pending = _get(api, owing, "/discounts/?status=pending").json()
    assert {(g["percent"], g["can_decide"]) for g in pending} == {("30.00", True), ("10.00", True)}
    approved = _call(api, owing, "post", f"/discounts/{big['id']}/decision/", {"approve": True})
    assert approved.json()["status"] == "approved"
    path = f"/discounts/{split['id']}/decision/"
    assert _call(api, owing, "post", path, {"approve": False}).status_code in (400, 422)
    refused = _call(api, owing, "post", path, {"approve": False, "reason": "Sem verba"})
    assert (refused.json()["status"], refused.json()["decision_reason"]) == ("rejected", "Sem verba")
    assert _call(api, owing, "post", path, {"approve": True}).status_code == 409
    # 30% + 15%, somados conforme o plano.
    assert {x.discount_amount for x in _rows(owing)} == {Decimal("112.50")}


def test_quem_pede_nao_aprova(api: Any, owing: dict[str, Any], make_member: Any) -> None:
    _as(api, owing, make_member, "admin")
    own = _discount(api, owing, "50").json()
    assert own["can_decide"] is False
    denied = _call(api, owing, "post", f"/discounts/{own['id']}/decision/", {"approve": True})
    assert (denied.status_code, denied.json()["code"]) == (403, "own_request")


def test_regra_do_maior_nao_esconde_desconto_acima_do_limite(
    api: Any,
    billing: dict[str, Any],  # noqa: F811
    make_member: Any,
) -> None:
    _plan(api, billing, stacking="highest")
    kind = {"name": "Bolsa", "kind": "scholarship", "default_percent": "10"}
    billing["type"] = _call(api, billing, "post", "/discount-types/", kind).json()["id"]
    assert _discount(api, billing, "15").json()["status"] == "approved"
    assert _discount(api, billing, "18").json()["status"] == "approved"
    assert _discount(api, billing, "21").json()["status"] == "pending"


def test_bolsa_integral_isenta(api: Any, owing: dict[str, Any], make_member: Any) -> None:
    full = _discount(api, owing, "100").json()
    _as(api, owing, make_member, "director")
    assert _call(api, owing, "post", f"/discounts/{full['id']}/decision/", {"approve": True}).status_code == 200
    assert {x.status for x in _rows(owing)} == {"waived"}
    _as_finance(api, owing)
    assert _pay(api, owing, _rows(owing)[0], "0.00").status_code == 409


def test_desconto_antes_da_efetivacao_e_validacoes(api: Any, owing: dict[str, Any]) -> None:
    with schema_context(owing["tenant"].schema_name):
        Enrollment.objects.filter(id=owing["enrollment"]).update(status="pending", confirmed_at=None)
    assert _discount(api, owing, "5").status_code == 201
    detail = _get(api, owing, f"/enrollments/{owing['enrollment']}/").json()
    assert [d["percent"] for d in detail["discounts"]] == ["5.00"]
    for bad in ({"percent": "0"}, {"reason": " "}, {"discount_type_id": str(uuid.uuid4())},
                {"start_month": "2027-05-01", "end_month": "2027-04-01"}):  # fmt: skip
        assert _discount(api, owing, bad.pop("percent", "5"), **bad).status_code in (400, 422)
    with schema_context(owing["tenant"].schema_name):
        Enrollment.objects.filter(id=owing["enrollment"]).update(status="cancelled")
    assert _discount(api, owing, "5").json()["code"] == "enrollment_closed"

    path = f"/discount-types/{owing['type']}/"
    changed = {"name": "Bolsa social", "kind": "scholarship", "default_percent": "15", "is_active": False}
    assert _call(api, owing, "put", path, changed).json()["name"] == "Bolsa social"
    repeated = _call(api, owing, "post", "/discount-types/", {**changed, "name": "BOLSA social"})
    assert "name" in repeated.json()["errors"]
    assert len(_get(api, owing, "/discount-types/").json()) == 1


def test_baixa_em_dia_em_atraso_e_estorno(api: Any, owing: dict[str, Any]) -> None:
    first, second, *_ = _rows(owing)
    # Em dia: pontualidade de 10%.
    paid = _pay(api, owing, first, "225.00")
    assert (paid.status_code, paid.json()["status"], paid.json()["paid_amount"]) == (200, "paid", "225.00")
    assert _pay(api, owing, first, "225.00").status_code == 409

    # Dez dias de atraso: 2% de multa e 1% ao mês por dia corrido.
    _make_late(owing, second, 10)
    quote = _get(api, owing, f"/installments/{second.id}/quote/").json()
    assert quote == {"net": "250.00", "punctuality": "0.00", "fee": "5.00", "interest": "0.83", "total": "255.83"}
    stale = _pay(api, owing, second, "250.00")
    assert (stale.status_code, stale.json()["code"]) == (409, "amount_changed")
    no_reason = _pay(api, owing, second, "250.00", waive_charges=True)
    assert no_reason.json()["code"] == "reason_required"
    waived = _pay(api, owing, second, "250.00", waive_charges=True, note="Erro no boleto")
    assert waived.status_code == 200
    tomorrow = str(timezone.localdate() + timedelta(days=1))
    assert _pay(api, owing, _rows(owing)[2], "225.00", paid_on=tomorrow).status_code == 422
    totals = _get(api, owing, "/installments/").json()["totals"]
    assert (totals["paid_count"], totals["paid_amount"], totals["open_count"]) == (2, "475.00", 2)
    assert _get(api, owing, "/installments/?status=paid").json()["count"] == 2

    path = f"/installments/{second.id}/reversal/"
    assert _call(api, owing, "post", path, {"reason": " "}).status_code == 400
    undone = _call(api, owing, "post", path, {"reason": "Cheque devolvido"})
    assert (undone.json()["status"], undone.json()["due_today"]) == ("open", "255.83")
    assert _call(api, owing, "post", path, {"reason": "De novo"}).json()["code"] == "installment_not_paid"
    assert _pay(api, owing, second, "255.83").status_code == 200
    with schema_context(owing["tenant"].schema_name):
        amounts = list(Payment.objects.filter(installment=second.id).values_list("amount", flat=True))
        assert amounts == [Decimal("250.00"), Decimal("-250.00"), Decimal("255.83")]
        assert Payment.objects.filter(waived_charges=Decimal("5.83")).count() == 1
        assert AuditEntry.objects.filter(entity_type="finance.Payment").count() == 4


def test_parcela_paga_vai_para_revisao_se_o_aluno_sai(api: Any, owing: dict[str, Any], make_member: Any) -> None:
    last = _rows(owing)[3]
    assert _pay(api, owing, last, "225.00").status_code == 200
    _as_secretary(api, owing, make_member)
    assert _move(api, owing, "cancel").status_code == 201
    _deliver(owing)
    assert [(x.status, x.needs_review) for x in _rows(owing)][2:] == [("cancelled", False), ("paid", True)]
    _as_finance(api, owing)
    listed = _get(api, owing, "/installments/?status=review").json()
    assert (listed["count"], listed["totals"]["review_count"]) == (1, 1)
    # O estorno devolve o valor, e a parcela passa a cancelada.
    done = _call(api, owing, "post", f"/installments/{last.id}/reversal/", {"reason": "Devolução à família"})
    assert (done.json()["status"], done.json()["needs_review"]) == ("cancelled", False)


def test_situacao_financeira_do_aluno(api: Any, owing: dict[str, Any]) -> None:
    port, student = financial_standing(), owing["child"]
    assert port is not None
    first = _rows(owing)[0]
    with schema_context(owing["tenant"].schema_name):
        assert port.overdue_students({student}) == set()
    _make_late(owing, first, 1)
    with schema_context(owing["tenant"].schema_name):
        assert port.overdue_students({student, uuid.uuid4()}) == {student}
    set_tenant_module(owing["tenant"], "finance", enabled=False, reason="teste")
    with schema_context(owing["tenant"].schema_name):
        assert port.overdue_students({student}) == set()


def test_permissoes_de_pagamento_e_desconto(api: Any, owing: dict[str, Any], make_member: Any) -> None:
    item = _rows(owing)[0]
    grant = _discount(api, owing, "10").json()
    _as(api, owing, make_member, "secretary")
    assert _pay(api, owing, item, "225.00").status_code == 403
    assert _discount(api, owing, "5").status_code == 403
    seen = _get(api, owing, "/discounts/").json()
    assert [(g["can_decide"], g["can_revoke"]) for g in seen] == [(False, False)]
    _as(api, owing, make_member, "finance", owing["other"])
    assert _pay(api, owing, item, "225.00").status_code == 404
    assert _get(api, owing, f"/installments/{item.id}/quote/").status_code == 404
    assert _get(api, owing, "/discounts/").json() == []
    assert _discount(api, owing, "5").status_code == 404
    body = {"from_month": str(calc.month_of(timezone.localdate())), "reason": "x"}
    assert _call(api, owing, "post", f"/discounts/{grant['id']}/revoke/", body).status_code == 404
    assert _get(api, owing, "/discounts/?status=x").status_code == 422
    _as(api, owing, make_member, "teacher")
    assert _get(api, owing, "/discounts/").status_code == 403
    with schema_context(owing["tenant"].schema_name):
        assert DiscountGrant.objects.count() == 1
