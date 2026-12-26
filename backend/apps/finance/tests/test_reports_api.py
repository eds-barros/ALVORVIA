"""Exportação da inadimplência e das parcelas (RF-BI-002; RN-LGPD-006)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.access.models import Permission, Role, RolePermission
from apps.audit.models import AuditEntry
from apps.core import tabular
from apps.enrollment.tests.test_enrollment_api import _member, _session, world  # noqa: F401
from apps.enrollment.tests.test_movements_api import active  # noqa: F401
from apps.enrollment.tests.test_reports_api import sheet
from apps.finance.models import Installment
from apps.finance.tests.test_finance_api import _get, _rows, billing  # noqa: F401
from apps.finance.tests.test_payments_api import _as, _make_late, _pay, owing  # noqa: F401

pytestmark = pytest.mark.postgres
DEBTORS = "/reports/delinquency/"
INSTALLMENTS = "/reports/installments/"


def test_inadimplentes(api: Any, owing: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    empty = _get(api, owing, DEBTORS)
    assert (empty.status_code, empty.json()["code"]) == (409, "report_empty")
    _make_late(owing, _rows(owing)[0], 40)
    _make_late(owing, _rows(owing)[1], 10)
    screen = _get(api, owing, "/delinquency/").json()
    response = _get(api, owing, f"{DEBTORS}?q=rita&unit={owing['unit']}")
    header, rita, total = sheet(response)
    assert header[:2] == ["Responsável financeiro", "Alunos"]
    assert rita[:5] == ["Rita Souza", "Lia Souza", 2, 40, 500]
    assert f"{rita[5]:.2f}" == screen["updated_amount"]
    assert rita[6:] == [None, "Nenhum"]
    assert (total[0], total[2], total[4], total[5]) == ("Total", 2, 500, rita[5])
    assert _get(api, owing, f"{DEBTORS}?file_format=pdf").content.startswith(b"%PDF")
    with schema_context(owing["tenant"].schema_name):
        entry = AuditEntry.objects.filter(action="export").earliest("occurred_at")
        # O nome buscado não vai para a trilha, que é imutável.
        assert entry.changes == {
            "report": "Inadimplência", "format": "xlsx", "rows": 1,
            "filters": {"unit": str(owing["unit"]), "search": "sim"},
        }  # fmt: skip

    _as(api, owing, make_member, "director")
    assert _get(api, owing, DEBTORS).status_code == 200
    # A Direção não consulta as parcelas; por isso também não as exporta.
    assert _get(api, owing, INSTALLMENTS).status_code == 403
    _as(api, owing, make_member, "secretary")
    assert (_get(api, owing, DEBTORS).status_code, _get(api, owing, INSTALLMENTS).status_code) == (403, 403)
    _as(api, owing, make_member, "finance", owing["other"])
    assert _get(api, owing, DEBTORS).json()["code"] == "report_empty"
    assert [u["name"] for u in _get(api, owing, "/reports/options/").json()["units"]] == ["Norte"]


def test_parcelas_por_periodo(api: Any, owing: dict[str, Any]) -> None:  # noqa: F811
    today = timezone.localdate()
    for index, days in enumerate((30, 5, -10, -40)):
        _make_late(owing, _rows(owing)[index], days)
    with schema_context(owing["tenant"].schema_name):
        Installment.objects.filter(sequence=4).update(status="cancelled")
    quote = _get(api, owing, f"/installments/{_rows(owing)[2].id}/quote/").json()
    assert _pay(api, owing, _rows(owing)[2], quote["total"]).status_code == 200

    header, *rows, total = sheet(_get(api, owing, INSTALLMENTS))
    assert [header[i] for i in (0, 2, 5, 10, 12)] == ["Vencimento", "RA", "Parcela", "Situação", "Valor pago"]
    assert [(r[5], r[10]) for r in rows] == [
        ("Parcela 1 de 4", "Vencida"), ("Parcela 2 de 4", "Vencida"), ("Parcela 3 de 4", "Paga"),
        ("Parcela 4 de 4", "Cancelada"),
    ]  # fmt: skip
    # A cancelada aparece, mas não entra no total.
    assert (total[0], total[7], total[9], f"{total[12]:.2f}") == ("Total", 750, 750, quote["total"])

    query = f"?status=overdue&due_from={today - timedelta(days=10)}&due_to={today}"
    assert len(sheet(_get(api, owing, INSTALLMENTS + query))) == 3
    assert _get(api, owing, f"{INSTALLMENTS}{query}&file_format=pdf").content.startswith(b"%PDF")
    assert "status" in _get(api, owing, f"{INSTALLMENTS}?status=x").json()["errors"]
    with schema_context(owing["tenant"].schema_name):
        entry = AuditEntry.objects.filter(action="export").latest("occurred_at")
        assert entry.changes["filters"] == {
            "status": "overdue", "due_from": str(today - timedelta(days=10)), "due_to": str(today),
        }  # fmt: skip


def test_limite_de_linhas(api: Any, owing: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setitem(tabular.ROW_LIMITS, "pdf", 3)
    large = _get(api, owing, f"{INSTALLMENTS}?file_format=pdf")
    assert (large.status_code, large.json()["code"]) == (409, "report_too_large")
    assert _get(api, owing, INSTALLMENTS).status_code == 200


def test_exporta_so_onde_consulta(api: Any, owing: dict[str, Any], make_member: Any) -> None:  # noqa: F811
    """Consulta na Sede e exportação só na Norte: nada da Sede sai no arquivo."""
    from apps.access.services import assign_role

    tenant = owing["tenant"]
    with schema_context(tenant.schema_name):
        role = Role.objects.create(code="exportador", name="Exportador")
        for code in ("finance.report.export", "finance.installment.view"):
            RolePermission.objects.create(role=role, permission=Permission.objects.get(code=code))
    member = _member(tenant, make_member, "secretary", owing["unit"])
    with schema_context(tenant.schema_name):
        assign_role(user_id=member.id, role_code="exportador", unit_id=owing["other"], actor_id=None)
    owing["host"] = _session(api, tenant, member)
    assert _get(api, owing, "/installments/").json()["count"] == 4
    assert _get(api, owing, INSTALLMENTS).json()["code"] == "report_empty"
