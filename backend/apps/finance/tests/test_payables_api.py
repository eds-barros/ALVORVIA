"""Contas a pagar, alçada, pagamento, estorno e fluxo de caixa (RF-FIN-010, ADR-0052)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.core.exceptions import DomainError
from apps.enrollment.tests.test_enrollment_api import world  # noqa: F401
from apps.enrollment.tests.test_movements_api import active  # noqa: F401
from apps.enrollment.tests.test_reports_api import sheet
from apps.finance import calc, payables
from apps.finance.models import Payable, PayablePayment, Supplier
from apps.finance.tests.test_finance_api import _call, _get, _rows, billing  # noqa: F401
from apps.finance.tests.test_payments_api import _as, _as_finance, _pay, owing  # noqa: F401
from apps.institution import services as institution
from apps.platform.services.catalog import set_tenant_module

pytestmark = pytest.mark.postgres
CNPJ = "11.222.333/0001-81"


@pytest.fixture
def office(api: Any, billing: dict[str, Any]) -> dict[str, Any]:  # noqa: F811
    """Sessão do Financeiro da escola, com um fornecedor e uma categoria. Limite sem aprovação: R$ 1.000."""
    _setup(api, billing)
    billing["finance_auth"] = dict(api._credentials)
    return billing


def _setup(api: Any, w: dict[str, Any]) -> None:
    supplier = _call(api, w, "post", "/suppliers/", {"name": "Papelaria Central", "document": CNPJ})
    category = _call(api, w, "post", "/expense-categories/", {"name": "Material"})
    assert (supplier.status_code, category.status_code) == (201, 201), (supplier.json(), category.json())
    w["supplier"], w["category"] = supplier.json()["id"], category.json()["id"]


def _body(w: dict[str, Any], amount: str = "300.00", **extra: Any) -> dict[str, Any]:
    return {
        "unit_id": str(w["unit"]), "supplier_id": w["supplier"], "category_id": w["category"],
        "description": "Papel sulfite", "due_date": str(timezone.localdate()), "amount": amount, **extra,
    }  # fmt: skip


def _create(api: Any, w: dict[str, Any], amount: str = "300.00", **extra: Any) -> list[dict[str, Any]]:
    response = _call(api, w, "post", "/payables/", _body(w, amount, **extra))
    assert response.status_code == 201, response.json()
    return list(response.json())


def _settle(api: Any, w: dict[str, Any], item: dict[str, Any], **extra: Any) -> Any:
    body = {"paid_on": str(timezone.localdate()), "method": "pix", "expected_amount": item["amount"], **extra}
    return _call(api, w, "post", f"/payables/{item['id']}/payment/", body)


def _decide(api: Any, w: dict[str, Any], item: dict[str, Any], total: str, **extra: Any) -> Any:
    body = {"approve": True, "expected_total": total, **extra}
    return _call(api, w, "post", f"/payables/{item['id']}/decision/", body)


def _code(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["code"]


def test_fornecedor_e_categoria(api: Any, office: dict[str, Any]) -> None:
    found = _get(api, office, "/suppliers/").json()
    assert [(x["name"], x["document"]) for x in found] == [("Papelaria Central", "11222333000181")]
    repeated = _call(api, office, "post", "/suppliers/", {"name": "Outra", "document": "11222333000181"})
    assert repeated.status_code == 422 and "document" in repeated.json()["errors"]
    invalid = _call(api, office, "post", "/suppliers/", {"name": "Outra", "document": "111.111.111-11"})
    assert invalid.status_code == 422 and "document" in invalid.json()["errors"]
    assert _call(api, office, "post", "/suppliers/", {"name": "Energia"}).status_code == 201
    assert "name" in _call(api, office, "post", "/suppliers/", {"name": " energia "}).json()["errors"]
    path = f"/suppliers/{office['supplier']}/"
    body = {"name": "Papelaria Central", "document": CNPJ, "email": "contato@papelaria.test", "is_active": False}
    assert _call(api, office, "put", path, body).json()["is_active"] is False
    assert "supplier_id" in _call(api, office, "post", "/payables/", _body(office)).json()["errors"]
    assert "name" in _call(api, office, "post", "/expense-categories/", {"name": "MATERIAL"}).json()["errors"]
    path = f"/expense-categories/{office['category']}/"
    assert _call(api, office, "put", path, {"name": "Materiais", "is_active": True}).json()["name"] == "Materiais"
    assert _call(api, office, "put", f"/suppliers/{uuid.uuid4()}/", body).status_code == 404
    with schema_context(office["tenant"].schema_name):
        entry = AuditEntry.objects.filter(entity_type="finance.Supplier", action="update").get()
        # Contato e documento não vão para a trilha, que é imutável.
        assert entry.changes == {"email": ["***", "***"], "is_active": ["True", "False"]}


def test_cadastro_simultaneo_vira_erro_de_validacao(office: dict[str, Any], monkeypatch: Any) -> None:
    def collide(*_: Any, **__: Any) -> None:
        raise IntegrityError

    monkeypatch.setattr(payables, "_save", collide)
    with schema_context(office["tenant"].schema_name):
        with pytest.raises(DomainError) as supplier:
            payables.save_supplier(name="B", document="", email="", phone="", note="", is_active=True)
        with pytest.raises(DomainError) as category:
            payables.save_category(name="B", is_active=True)
    assert (supplier.value.code, category.value.code) == ("validation_error", "validation_error")


def test_conta_dentro_do_limite_paga_e_estorna(api: Any, office: dict[str, Any]) -> None:
    [item] = _create(api, office, "1000.00", document_number="NF 10")
    assert (item["status"], item["can_pay"], item["can_decide"], item["competence"][-2:]) == ("open", True, False, "01")
    assert _code(_settle(api, office, item, expected_amount="999.00")) == (409, "amount_changed")
    tomorrow = str(timezone.localdate() + timedelta(days=1))
    assert "paid_on" in _settle(api, office, item, paid_on=tomorrow).json()["errors"]
    assert "discount_amount" in _settle(api, office, item, discount_amount="1000.00").json()["errors"]
    paid = _settle(api, office, item, discount_amount="50.00", charges_amount="10.50").json()
    assert (paid["status"], paid["paid_amount"], paid["can_edit"], paid["can_reverse"]) == (
        "paid",
        "960.50",
        False,
        True,
    )
    assert _code(_settle(api, office, item)) == (409, "payable_status_conflict")
    path = f"/payables/{item['id']}"
    assert _code(_call(api, office, "put", f"{path}/", _body(office))) == (409, "payable_status_conflict")
    assert _code(_call(api, office, "post", f"{path}/cancel/", {"reason": "x"})) == (409, "payable_status_conflict")
    back = _call(api, office, "post", f"{path}/reversal/", {"reason": "Conta errada"}).json()
    assert (back["status"], back["paid_on"], back["can_pay"]) == ("open", None, True)
    assert _code(_call(api, office, "post", f"{path}/reversal/", {"reason": "x"})) == (409, "payable_not_paid")
    assert _settle(api, office, item).json()["paid_amount"] == "1000.00"
    with schema_context(office["tenant"].schema_name):
        rows = PayablePayment.objects.values_list("amount", flat=True)
        assert list(rows) == [Decimal("960.50"), Decimal("-960.50"), Decimal("1000.00")]


def test_alcada_soma_o_lancamento_inteiro(api: Any, office: dict[str, Any], make_member: Any) -> None:
    # 3 x R$ 400: cada parcela cabe no limite, o total não.
    items = _create(api, office, "1200.00", count=3, mode="split", due_date="2031-01-31", document_number="NF 7")
    assert [x["due_date"] for x in items] == ["2031-01-31", "2031-02-28", "2031-03-31"]
    assert {(x["status"], x["amount"], x["series_total"], x["competence"]) for x in items} == {
        ("pending", "400.00", "1200.00", "2031-01-01")
    }
    assert _code(_settle(api, office, items[0])) == (409, "payable_not_approved")
    assert _decide(api, office, items[0], "1200.00").status_code == 403  # o Financeiro não aprova

    _as(api, office, make_member, "director")
    assert _get(api, office, "/payables/?status=pending").json()["results"][0]["can_decide"] is True
    assert _code(_decide(api, office, items[1], "400.00")) == (409, "amount_changed")
    assert "reason" in _decide(api, office, items[1], "1200.00", approve=False).json()["errors"]
    assert _decide(api, office, items[1], "1200.00").json()["status"] == "open"
    assert _get(api, office, "/payables/?status=pending").json()["count"] == 0
    assert _code(_decide(api, office, items[0], "1200.00")) == (409, "payable_status_conflict")
    # A Direção aprova, mas não lança nem paga.
    assert (
        _settle(api, office, items[0]).status_code,
        _call(api, office, "post", "/payables/", _body(office)).status_code,
    ) == (403, 403)


def test_mudar_o_valor_refaz_a_aprovacao(api: Any, office: dict[str, Any], make_member: Any) -> None:
    [item] = _create(api, office, "900.00")
    path = f"/payables/{item['id']}/"
    same = _call(api, office, "put", path, _body(office, "900.00", description="Papel A4")).json()
    assert (same["status"], same["description"]) == ("open", "Papel A4")
    changed = _call(api, office, "put", path, _body(office, "1500.00")).json()
    assert (changed["status"], changed["series_total"]) == ("pending", "1500.00")
    _as(api, office, make_member, "director")
    refused = _decide(api, office, item, "1500.00", approve=False, reason="Sem orçamento").json()
    assert (refused["status"], refused["status_reason"]) == ("rejected", "Sem orçamento")
    _as_finance(api, office)
    again = _call(api, office, "put", path, _body(office, "800.00")).json()
    assert (again["status"], again["status_reason"], again["decided_by_name"]) == ("open", "", "")


def test_quem_pede_nao_decide(office: dict[str, Any]) -> None:
    actor = uuid.uuid4()
    data = payables.PayableInput(
        unit_id=office["unit"], supplier_id=uuid.UUID(office["supplier"]), category_id=uuid.UUID(office["category"]),
        description="Reforma", due_date=timezone.localdate(), amount=Decimal("5000"),
    )  # fmt: skip
    with schema_context(office["tenant"].schema_name):
        [item] = payables.create(data, actor_id=actor)
        with pytest.raises(DomainError) as error:
            payables.decide(item.id, approve=True, expected_total=Decimal("5000"), actor_id=actor)
        assert error.value.code == "own_request"
        institution.set_parameter(payables.LIMIT_PARAMETER, Decimal("0"), unit_id=None, actor_id=actor)
        [small] = payables.create(data.__class__(**{**data.__dict__, "amount": Decimal("1")}), actor_id=actor)
        assert small.status == Payable.Status.PENDING


def test_repetir_e_cancelar_as_seguintes(api: Any, office: dict[str, Any]) -> None:
    items = _create(api, office, "250.00", count=4, due_date="2031-11-10")
    assert [(x["competence"], x["amount"]) for x in items] == [
        ("2031-11-01", "250.00"), ("2031-12-01", "250.00"), ("2032-01-01", "250.00"), ("2032-02-01", "250.00"),
    ]  # fmt: skip
    assert _settle(api, office, items[3]).status_code == 200
    path = f"/payables/{items[1]['id']}/cancel/"
    assert "reason" in _call(api, office, "post", path, {"reason": " "}).json()["errors"]
    assert _call(api, office, "post", path, {"reason": "Contrato encerrado", "include_next": True}).status_code == 200
    with schema_context(office["tenant"].schema_name):
        found = Payable.objects.order_by("sequence").values_list("status", flat=True)
        # A última já estava paga e fica como está.
        assert list(found) == ["open", "cancelled", "cancelled", "paid"]


def test_documento_repetido_pede_confirmacao(api: Any, office: dict[str, Any]) -> None:
    [item] = _create(api, office, document_number="NF 55")
    body = _body(office, document_number="nf 55")
    assert _code(_call(api, office, "post", "/payables/", body)) == (409, "duplicate_document")
    # Alterar a própria conta não acusa ela mesma.
    assert _call(api, office, "put", f"/payables/{item['id']}/", body).status_code == 200
    [other] = _create(api, office, document_number="NF 55", confirm_duplicate=True)
    _call(api, office, "post", f"/payables/{other['id']}/cancel/", {"reason": "Lançada em dobro"})
    _call(api, office, "post", f"/payables/{item['id']}/cancel/", {"reason": "Lançada em dobro"})
    _create(api, office, document_number="NF 55")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("amount", "0"), ("amount", "-1"), ("description", " "), ("unit_id", str(uuid.uuid4())), ("count", 25),
        ("supplier_id", str(uuid.uuid4())), ("category_id", str(uuid.uuid4())), ("due_date", "amanhã"),
    ],
)  # fmt: skip
def test_lancamento_invalido(api: Any, office: dict[str, Any], field: str, value: Any) -> None:
    response = _call(api, office, "post", "/payables/", _body(office, **{field: value}))
    # Formato inválido volta como 400; regra de negócio, como 422.
    assert response.status_code in (400, 422), response.json()
    assert field in response.json()["errors"]


def test_lista_filtros_e_totais(api: Any, office: dict[str, Any]) -> None:
    today = timezone.localdate()
    _create(api, office, "100.00", due_date=str(today - timedelta(days=3)), description="Atrasada")
    _create(api, office, "200.00", document_number="NF 200")
    _create(api, office, "5000.00", due_date=str(today - timedelta(days=1)), description="Obra")
    data = _get(api, office, "/payables/").json()
    assert data["totals"] == {
        "unpaid_count": 3, "unpaid_amount": "5300.00", "overdue_count": 2, "overdue_amount": "5100.00",
        "pending_count": 1, "pending_amount": "5000.00",
    }  # fmt: skip

    def count(query: str) -> int:
        return int(_get(api, office, f"/payables/?{query}").json()["count"])

    assert [count(f"status={x}") for x in ("pending", "due", "overdue", "paid")] == [1, 1, 2, 0]
    assert [count(q) for q in ("q=papelaria", "q=obra", "q=nf 200", "q=nada")] == [3, 1, 1, 0]
    assert [count(q) for q in (f"due_from={today}", f"category={office['category']}", f"unit={office['other']}")] == [
        1,
        3,
        0,
    ]
    assert _get(api, office, "/payables/?status=x").status_code == 422


def test_permissoes_e_escopo(api: Any, office: dict[str, Any], make_member: Any) -> None:
    [item] = _create(api, office)
    path = f"/payables/{item['id']}"
    for role in ("secretary", "teacher"):
        _as(api, office, make_member, role)
        for route in ("/payables/", "/payables/options/", "/suppliers/", "/expense-categories/", "/cash-flow/"):
            assert _get(api, office, route).status_code == 403, (role, route)
        assert _get(api, office, "/reports/payables/").status_code == 403
    _as(api, office, make_member, "finance", office["other"])
    assert _get(api, office, "/payables/").json()["count"] == 0
    assert [u["name"] for u in _get(api, office, "/payables/options/").json()["units"]] == ["Norte"]
    assert _code(_call(api, office, "post", "/payables/", _body(office))) == (403, "unit_out_of_scope")
    body = _body(office, unit_id=str(office["other"]))
    assert _call(api, office, "put", f"{path}/", body).status_code == 404
    assert _call(api, office, "post", f"{path}/cancel/", {"reason": "x"}).status_code == 404
    assert _settle(api, office, item).status_code == 404
    assert _call(api, office, "post", f"{path}/reversal/", {"reason": "x"}).status_code == 404
    assert _get(api, office, f"/cash-flow/?unit={office['unit']}").status_code == 403
    _as(api, office, make_member, "director", office["other"])
    assert _decide(api, office, item, "300.00").status_code == 404
    _as_finance(api, office)
    set_tenant_module(office["tenant"], "finance", enabled=False, reason="teste")
    assert _get(api, office, "/payables/").status_code == 403


def test_decisao_nao_alcanca_outra_unidade(api: Any, office: dict[str, Any], make_member: Any) -> None:
    items = _create(api, office, "600.00", count=2)
    moved = _body(office, "600.00", unit_id=str(office["other"]))
    assert _call(api, office, "put", f"/payables/{items[1]['id']}/", moved).json()["status"] == "pending"
    _as(api, office, make_member, "director", office["unit"])
    assert _decide(api, office, items[0], "1200.00").json()["status"] == "open"
    with schema_context(office["tenant"].schema_name):
        assert Payable.objects.get(id=items[1]["id"]).status == "pending"


def test_fluxo_de_caixa(api: Any, owing: dict[str, Any]) -> None:  # noqa: F811
    _setup(api, owing)
    today = timezone.localdate()
    installment = _rows(owing)[0]
    total = str(_get(api, owing, f"/installments/{installment.id}/quote/?on={today}").json()["total"])
    assert _pay(api, owing, installment, total).status_code == 200
    [first] = _create(api, owing, "300.00")
    _create(api, owing, "100.00")
    [gone] = _create(api, owing, "70.00")
    _settle(api, owing, first, charges_amount="5.00")
    _call(api, owing, "post", f"/payables/{gone['id']}/cancel/", {"reason": "Desistência"})
    data = _get(api, owing, "/cash-flow/").json()
    assert len(data["months"]) == 6
    month = data["months"][2]
    assert (month["month"], month["received"], month["paid"], month["to_pay"]) == (
        str(calc.month_of(today)), total, "305.00", "100.00",
    )  # fmt: skip
    assert Decimal(month["realized"]) == Decimal(total) - 305
    assert Decimal(month["projected"]) == Decimal(month["realized"]) + Decimal(month["to_receive"]) - 100
    # Por categoria vale o valor da conta, sem a multa.
    assert data["categories"] == [{"name": "Material", "amount": "400.00"}]
    # Estornar devolve a conta ao previsto e zera o pago.
    _call(api, owing, "post", f"/payables/{first['id']}/reversal/", {"reason": "Errado"})
    month = _get(api, owing, "/cash-flow/").json()["months"][2]
    assert (month["paid"], month["to_pay"]) == ("0.00", "400.00")
    other = _get(api, owing, f"/cash-flow/?unit={owing['other']}").json()
    assert {x["received"] for x in other["months"]} == {"0.00"} and other["categories"] == []


def test_exportacao(api: Any, office: dict[str, Any], make_member: Any) -> None:
    [first] = _create(api, office, "300.00", document_number="NF 1", due_date=str(date(2031, 1, 5)))
    _create(api, office, "100.00", count=2, due_date=str(date(2031, 2, 5)))
    [gone] = _create(api, office, "70.00", due_date=str(date(2031, 3, 5)))
    _settle(api, office, first)
    _call(api, office, "post", f"/payables/{gone['id']}/cancel/", {"reason": "Desistência"})
    rows = sheet(_get(api, office, "/reports/payables/?due_from=2031-01-01"))
    assert [(r[1], r[2], r[3], r[7], r[8], r[10]) for r in rows[1:]] == [
        ("Papelaria Central", "Papel sulfite", "NF 1", 300, "Paga", 300),
        ("Papelaria Central", "Papel sulfite (1/2)", None, 100, "A vencer", None),
        ("Papelaria Central", "Papel sulfite (2/2)", None, 100, "A vencer", None),
        ("Papelaria Central", "Papel sulfite", None, 70, "Cancelada", None),
        (None, None, None, 500, None, 300),
    ]
    assert _get(api, office, "/reports/payables/?file_format=pdf").content.startswith(b"%PDF")
    _as(api, office, make_member, "finance", office["other"])
    assert _get(api, office, "/reports/payables/").json()["code"] == "report_empty"


def test_banco_recusa_valor_e_sinal_invalidos(api: Any, office: dict[str, Any]) -> None:
    [item] = _create(api, office)
    with schema_context(office["tenant"].schema_name), pytest.raises(IntegrityError):
        Payable.objects.filter(id=item["id"]).update(amount=0)
    with schema_context(office["tenant"].schema_name):
        assert Supplier.objects.count() == 1
