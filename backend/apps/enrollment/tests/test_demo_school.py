"""Escola de demonstração preenchida pelo comando ``fill_demo_tenant`` (ADR-0058)."""

from __future__ import annotations

from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from django_tenants.utils import tenant_context

from apps.academic.models import Attendance, StageResult
from apps.academic.overview import charts, overview
from apps.enrollment import contracts
from apps.enrollment.models import Enrollment
from apps.finance.models import Installment
from apps.identity.models import User
from apps.institution.interfaces import period_school_dates
from apps.institution.models import AcademicPeriod, Unit
from apps.platform.models import Tenant
from apps.platform.tests.test_provisioning import _drop

pytestmark = pytest.mark.postgres


def test_fill_demo_tenant(tenants: list[Any], settings: Any) -> None:
    """A escola preenchida é aceita pelas próprias regras do sistema e só pode ser preenchida uma vez."""
    settings.ENVIRONMENT = "homologation"
    args = ("fill_demo_tenant", "vitrine", "assina@example.com")
    with pytest.raises(CommandError, match="não encontrada"):
        call_command(*args)
    try:
        call_command("create_demo_tenant", "vitrine", "Escola Vitrine", "direcao@vitrine.test", "Direção Exemplo")
        settings.ENVIRONMENT = "prod"
        with pytest.raises(CommandError, match="homologação"):
            call_command(*args)
        settings.ENVIRONMENT = "homologation"
        with pytest.raises(CommandError, match="inválido"):
            call_command("fill_demo_tenant", "vitrine", "sem-arroba")
        call_command(*args)
        with pytest.raises(CommandError, match="Nada foi alterado"):
            call_command(*args)
        with tenant_context(Tenant.objects.get(slug="vitrine")):
            units = set(Unit.objects.values_list("id", flat=True))
            found = charts(units)
            assert found.performance.students == 60
            assert len(period_school_dates(AcademicPeriod.objects.get().id)) > 150
            assert found.attendance.attendance_pct is not None and 85 < found.attendance.attendance_pct < 99
            assert overview(units)["closings_overdue"] == 0
            assert StageResult.objects.filter(final_average__lt=6).exists()
            assert Attendance.objects.filter(status="absent").exists()
            assert Installment.objects.filter(status="open", due_date__lt=timezone.localdate()).exists()
            # A matrícula pendente gera o contrato, com o plano, sem nenhum cadastro a mais.
            waiting = Enrollment.objects.get(status="pending")
            contract = contracts.create_contract(waiting.id, electronic=False)
            assert contract.status == "sent"
        # Ninguém nasce com senha: só o convite dá acesso.
        assert not any(u.has_usable_password() for u in User.objects.filter(email__endswith=".vitrine@example.com"))
    finally:
        _drop("t_vitrine")
