"""Almoxarifado: cadastros, movimentos, requisições e alcance por unidade (RF-SUP-001, ADR-0057)."""

from __future__ import annotations

import threading
import uuid
from decimal import Decimal
from typing import Any

import pytest
from django.db import connection
from django_tenants.utils import schema_context

from apps.audit.models import AuditEntry
from apps.core.exceptions import ConflictError
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.platform.services.catalog import set_tenant_module
from apps.supplies import services
from apps.supplies.models import StockLevel, StockMovement

pytestmark = pytest.mark.postgres
BASE = "/api/v1/supplies"


@pytest.fixture
def w(api: Any, world: dict[str, Any], make_member: Any) -> dict[str, Any]:  # noqa: F811
    """Um item (papel), dois locais na unidade e um em outra unidade."""
    tenant = world["tenant"]
    set_tenant_module(tenant, "supplies", enabled=True, reason="teste")
    data = {
        **world, "api": api, "tokens": {},
        "users": {
            "secretary": _member(tenant, make_member, "secretary"),
            "north": _member(tenant, make_member, "secretary", world["other"]),
            "director": _member(tenant, make_member, "director"),
            "teacher": _member(tenant, make_member, "teacher"),
            "staff": _member(tenant, make_member, "staff", world["other"]),
            "guardian": _member(tenant, make_member, "guardian"),
        },
    }  # fmt: skip
    _as(data, "secretary")
    data["paper"] = _ok(_call(data, "post", "/items/", _item("Papel sulfite", "ream", category="Papelaria")), 201)["id"]
    data["bleach"] = _ok(_call(data, "post", "/items/", _item("Água sanitária", "l", category="Limpeza")), 201)["id"]
    for key, unit, name in (("main", "unit", "Almoxarifado"), ("annex", "unit", "Depósito"), ("far", "other", "Sala")):
        body = {"unit_id": str(world[unit]), "name": name}
        data[key] = _ok(_call(data, "post", "/locations/", body), 201)["id"]
    return data


def _item(name: str, measure: str, **extra: Any) -> dict[str, Any]:
    return {"name": name, "measure": measure, **extra}


def _as(w: dict[str, Any], who: str) -> dict[str, Any]:
    if who not in w["tokens"]:
        w["host"] = _session(w["api"], w["tenant"], w["users"][who])
        w["tokens"][who] = w["api"]._credentials["HTTP_AUTHORIZATION"]
    w["api"].credentials(HTTP_AUTHORIZATION=w["tokens"][who])
    return w


def _call(w: dict[str, Any], method: str, path: str, body: Any = None) -> Any:
    return getattr(w["api"], method)(f"{BASE}{path}", body, format="json", HTTP_HOST=w["host"])


def _ok(response: Any, code: int = 200) -> Any:
    assert response.status_code == code, response.json()
    return response.json()


def _errors(response: Any) -> set[str]:
    assert response.status_code in (400, 422), response.json()
    return set(response.json()["errors"])


def _code(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["code"]


def _move(w: dict[str, Any], kind: str, quantity: str, **extra: Any) -> Any:
    body = {"kind": kind, "item_id": w["paper"], "location_id": w["main"], "quantity": quantity, **extra}
    return _call(w, "post", "/movements/", body)


def _balance(w: dict[str, Any], location: str = "main") -> Decimal:
    with schema_context(w["tenant"].schema_name):
        return StockLevel.objects.get(item_id=w["paper"], location_id=w[location]).quantity


def _order(w: dict[str, Any], quantity: str = "3", **extra: Any) -> Any:
    body = {"unit_id": str(w["unit"]), "purpose": "Provas do 1º ano",
            "items": [{"item_id": w["paper"], "quantity": quantity}], **extra}  # fmt: skip
    return _call(w, "post", "/my-requests/", body)


def test_cadastro_de_itens_e_locais(w: dict[str, Any]) -> None:
    assert _errors(_call(w, "post", "/items/", _item("PAPEL SULFITE", "box"))) == {"name"}
    assert _errors(_call(w, "post", "/locations/", {"unit_id": str(w["unit"]), "name": "almoxarifado"})) == {"name"}
    assert _errors(_call(w, "post", "/locations/", {"unit_id": str(uuid.uuid4()), "name": "X"})) == {"unit_id"}
    path = f"/items/{w['paper']}/"
    assert _ok(_call(w, "put", path, _item("Papel A4", "box")))["measure"] == "box"
    _ok(_move(w, "entry", "2"), 201)
    assert _errors(_call(w, "put", path, _item("Papel A4", "ream"))) == {"measure"}
    assert _errors(_call(w, "put", path, _item("Papel A4", "box", is_active=False))) == {"is_active"}
    place = {"unit_id": str(w["unit"]), "name": "Almoxarifado", "is_active": False}
    assert _errors(_call(w, "put", f"/locations/{w['main']}/", place)) == {"is_active"}
    assert _errors(_call(w, "put", f"/locations/{w['main']}/", place | {"unit_id": str(w["other"])})) == {"unit_id"}
    annex = place | {"name": "Depósito"}
    assert _ok(_call(w, "put", f"/locations/{w['annex']}/", annex))["is_active"] is False
    assert _errors(_move(w, "entry", "1", location_id=w["annex"])) == {"location_id"}
    _ok(_move(w, "exit", "2", note="Uso"), 201)
    _ok(_call(w, "put", path, _item("Papel A4", "box", is_active=False)))
    assert _errors(_move(w, "entry", "1")) == {"item_id"}
    assert _code(_call(w, "put", f"/items/{uuid.uuid4()}/", _item("X", "box"))) == (404, "item_not_found")


def test_entrada_saida_transferencia_e_contagem(w: dict[str, Any]) -> None:
    entry = _ok(_move(w, "entry", "10", unit_cost="25.90", document_number="NF 7"), 201)
    assert (entry["quantity"], entry["balance"], entry["unit_cost"]) == ("10.000", "10.000", "25.90")
    assert _errors(_move(w, "exit", "2")) == {"note"}
    assert _errors(_move(w, "exit", "0", note="x")) == {"quantity"}
    assert _errors(_move(w, "entry", "1.5")) == {"quantity"}  # resma não se divide
    assert _ok(_move(w, "exit", "2", note="Secretaria"), 201)["quantity"] == "-2.000"
    assert _code(_move(w, "exit", "9", note="x")) == (409, "insufficient_stock")
    assert _errors(_move(w, "transfer", "1", target_location_id=w["main"])) == {"target_location_id"}
    assert _errors(_move(w, "transfer", "1")) == {"target_location_id"}
    moved = _ok(_move(w, "transfer", "3", target_location_id=w["annex"]), 201)
    assert (moved["quantity"], moved["other_location_name"]) == ("-3.000", "Depósito")
    assert (_balance(w), _balance(w, "annex")) == (5, 3)
    count = {"note": "Inventário", "expected_quantity": "8"}
    assert _code(_move(w, "count", "4", **count)) == (409, "stock_changed")
    assert _errors(_move(w, "count", "5", note="Inventário")) == {"quantity"}
    counted = _ok(_move(w, "count", "4", **count | {"expected_quantity": "5"}), 201)
    assert (counted["quantity"], counted["balance"]) == ("-1.000", "4.000")
    assert _ok(_move(w, "count", "0", note="Perda"), 201)["balance"] == "0.000"
    liters = {"item_id": w["bleach"], "location_id": w["annex"]}
    assert _ok(_move(w, "entry", "1.5", **liters), 201)["balance"] == "1.500"
    assert _errors(_move(w, "request", "1")) == {"kind"}  # só a entrega de uma requisição gera
    page = _ok(_call(w, "get", "/movements/?kind=transfer"))
    assert sorted(x["quantity"] for x in page["results"]) == ["-3.000", "3.000"]
    assert _ok(_call(w, "get", "/movements/?q=nf 7"))["count"] == 1
    assert _ok(_call(w, "get", f"/movements/?location={w['annex']}&date_from=2020-01-01"))["count"] == 2
    assert _ok(_call(w, "get", "/movements/?date_to=2020-01-01"))["count"] == 0
    assert _errors(_call(w, "get", "/movements/?kind=outro")) == {"kind"}
    assert _errors(_call(w, "get", "/movements/?date_to=ontem")) == {"date_to"}
    with schema_context(w["tenant"].schema_name):
        assert AuditEntry.objects.filter(entity_type="supplies.StockMovement").count() == StockMovement.objects.count()


def test_minimo_filtros_e_totais(w: dict[str, Any]) -> None:
    _ok(_move(w, "entry", "10"), 201)
    minimum = {"item_id": w["paper"], "location_id": w["main"], "minimum": "4"}
    assert _call(w, "put", "/stock/minimum/", minimum).status_code == 204
    assert _errors(_call(w, "put", "/stock/minimum/", minimum | {"minimum": "0.5"})) == {"minimum"}
    assert _ok(_call(w, "get", "/stock/"))["totals"] == {"low": 0, "empty": 0, "pending_requests": 0}
    _ok(_move(w, "exit", "6", note="Uso"), 201)  # chegou ao mínimo
    other = {"item_id": w["bleach"], "location_id": w["annex"], "minimum": "0"}
    assert _call(w, "put", "/stock/minimum/", other).status_code == 204
    page = _ok(_call(w, "get", "/stock/?situation=low"))
    assert [(x["item"]["name"], x["quantity"], x["is_low"]) for x in page["results"]] == [
        ("Papel sulfite", "4.000", True)
    ]
    assert page["totals"] == {"low": 1, "empty": 1, "pending_requests": 0}
    assert page["categories"] == ["Limpeza", "Papelaria"]
    assert _ok(_call(w, "get", "/stock/?situation=empty"))["results"][0]["item"]["name"] == "Água sanitária"
    assert _ok(_call(w, "get", f"/stock/?q=papel&location={w['main']}&category=Papelaria"))["count"] == 1
    assert _ok(_call(w, "get", f"/stock/?location={w['far']}"))["count"] == 0


def test_requisicao_entrega_parcial(w: dict[str, Any]) -> None:
    _ok(_move(w, "entry", "10"), 201)
    _as(w, "teacher")
    options = _ok(_call(w, "get", "/my-requests/options/"))
    assert {x["name"] for x in options["items"]} == {"Papel sulfite", "Água sanitária"} and len(options["units"]) == 2
    twice = [{"item_id": w["paper"], "quantity": "1"}] * 2
    for items in ([], twice, [{"item_id": str(uuid.uuid4()), "quantity": "1"}]):
        assert _errors(_order(w, items=items)) == {"items"}
    assert _errors(_order(w, "0")) == _errors(_order(w, "1.5")) == {"items"}
    order = _ok(_order(w), 201)
    assert (order["status"], order["can_cancel"], order["can_decide"]) == ("pending", True, False)
    path, line = f"/requests/{order['id']}", order["items"][0]["id"]
    body = {"location_id": w["main"], "items": [{"id": line, "quantity": "2"}]}
    assert _call(w, "post", f"{path}/deliver/", body).status_code == 403
    _as(w, "secretary")
    assert _ok(_call(w, "get", "/requests/?status=pending"))["results"][0]["can_decide"] is True
    assert _ok(_call(w, "get", "/stock/"))["totals"]["pending_requests"] == 1
    for bad in ([], [{"id": line, "quantity": "4"}], [{"id": line, "quantity": "0"}]):
        assert _errors(_call(w, "post", f"{path}/deliver/", body | {"items": bad})) == {"items"}
    assert _errors(_call(w, "post", f"{path}/deliver/", body | {"location_id": w["far"]})) == {"location_id"}
    empty = _call(w, "post", f"{path}/deliver/", body | {"location_id": w["annex"]})
    assert _code(empty) == (409, "insufficient_stock")
    done = _ok(_call(w, "post", f"{path}/deliver/", body))
    assert (done["status"], done["items"][0]["delivered"], done["can_decide"]) == ("delivered", "2.000", False)
    assert _balance(w) == 8
    assert _code(_call(w, "post", f"{path}/deliver/", body)) == (409, "request_closed")
    moved = _ok(_call(w, "get", "/movements/?kind=request"))["results"][0]
    assert (moved["quantity"], moved["note"]) == ("-2.000", "Provas do 1º ano")
    _as(w, "teacher")
    assert _code(_call(w, "post", f"/my-requests/{order['id']}/cancel/")) == (409, "request_closed")


def test_requisicao_recusada_cancelada_e_alheia(w: dict[str, Any]) -> None:
    _as(w, "teacher")
    first, second = _ok(_order(w), 201)["id"], _ok(_order(w), 201)["id"]
    assert _ok(_call(w, "post", f"/my-requests/{first}/cancel/"))["status"] == "cancelled"
    _as(w, "director")
    assert _code(_call(w, "post", f"/my-requests/{second}/cancel/")) == (404, "request_not_found")
    assert _ok(_call(w, "get", "/my-requests/"))["count"] == 0
    assert _ok(_call(w, "get", "/requests/"))["results"][0]["can_decide"] is False  # a Direção só consulta
    assert _call(w, "post", f"/requests/{second}/reject/", {"reason": "x"}).status_code == 403
    _as(w, "secretary")
    assert _errors(_call(w, "post", f"/requests/{second}/reject/", {"reason": " "})) == {"reason"}
    assert _ok(_call(w, "post", f"/requests/{second}/reject/", {"reason": "Em falta"}))["status"] == "rejected"
    _as(w, "teacher")
    mine = _ok(_call(w, "get", "/my-requests/?status=rejected"))["results"]
    assert [x["reason"] for x in mine] == ["Em falta"]


def test_alcance_da_unidade_do_perfil_e_do_modulo(w: dict[str, Any]) -> None:
    _ok(_move(w, "entry", "10"), 201)
    _as(w, "teacher")
    order = _ok(_order(w), 201)["id"]
    assert _call(w, "get", "/stock/").status_code == _call(w, "get", "/requests/").status_code == 403
    _as(w, "north")
    assert [x["name"] for x in _ok(_call(w, "get", "/locations/"))] == ["Sala"]
    for path in ("/stock/", "/movements/", "/requests/"):
        assert _ok(_call(w, "get", path))["count"] == 0
    assert _code(_move(w, "entry", "1")) == (404, "location_not_found")
    away = {"location_id": w["far"], "target_location_id": w["main"]}
    assert _code(_move(w, "transfer", "1", **away)) == (404, "location_not_found")
    assert _code(_call(w, "post", f"/requests/{order}/reject/", {"reason": "x"})) == (404, "request_not_found")
    body = {"unit_id": str(w["unit"]), "name": "Outro"}
    assert _code(_call(w, "post", "/locations/", body)) == (403, "unit_out_of_scope")
    _as(w, "staff")
    assert [x["id"] for x in _ok(_call(w, "get", "/my-requests/options/"))["units"]] == [str(w["other"])]
    assert _code(_order(w)) == (403, "unit_out_of_scope")
    _as(w, "guardian")
    assert _call(w, "get", "/my-requests/").status_code == 403
    set_tenant_module(w["tenant"], "supplies", enabled=False, reason="teste")
    _as(w, "secretary")
    assert _call(w, "get", "/stock/").status_code == 403


def test_saidas_simultaneas_nao_deixam_saldo_negativo(w: dict[str, Any]) -> None:
    _ok(_move(w, "entry", "5"), 201)
    results: list[str] = []
    barrier = threading.Barrier(2)

    def leave() -> None:
        try:
            with schema_context(w["tenant"].schema_name):
                barrier.wait(10)
                services.move(
                    kind="exit", item_id=uuid.UUID(w["paper"]), location_id=uuid.UUID(w["main"]), quantity=Decimal(4),
                    note="Uso", actor_id=uuid.uuid4(),
                )  # fmt: skip
            results.append("ok")
        except ConflictError as error:
            results.append(error.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=leave) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert sorted(results) == ["insufficient_stock", "ok"]
    assert _balance(w) == 1


def test_consultas_nao_crescem_com_a_lista(w: dict[str, Any], django_assert_max_num_queries: Any) -> None:
    for name in "ABCDEFGH":
        item = _ok(_call(w, "post", "/items/", _item(name, "unit")), 201)["id"]
        _ok(_move(w, "entry", "5", item_id=item), 201)
        _ok(_order(w, items=[{"item_id": item, "quantity": "1"}]), 201)
    for path in ("/stock/", "/movements/", "/requests/"):
        with django_assert_max_num_queries(20):
            assert _ok(_call(w, "get", path))["count"] == 8
