"""Texto e PDF do contrato (ADR-0033)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest

from apps.core.exceptions import DomainError
from apps.core.ports import PlanLine, PlanOffer
from apps.enrollment.contract_text import PLAN_FIELDS, fill, plan_values, render_pdf


def test_preenche_e_escapa_marcacao() -> None:
    text = fill("# Cláusula 1\n{{aluno_nome}} & R$ 5 <b>\n\nFim", {"aluno_nome": "Zoë <i>D'Ávila</i>"})
    assert "Zoë <i>D'Ávila</i> & R$ 5 <b>" in text
    pdf = render_pdf("Contrato", text, signer_name="Rita", footer="v1")
    assert pdf.startswith(b"%PDF-")


def test_caractere_sem_fonte_e_recusado() -> None:
    with pytest.raises(DomainError) as error:
        render_pdf("Contrato", "Łukasz")
    assert error.value.code == "contract_character_unsupported"


def test_contrato_longo_pagina() -> None:
    assert render_pdf("Contrato", "\n\n".join(["Parágrafo longo. " * 40] * 40)).count(b"/Type /Page\n") > 1


@pytest.mark.parametrize(
    ("amounts", "on_enrollment", "text", "dates"),
    [
        (["1500"], True, "1 parcela de R$ 1.500,00", "na efetivação da matrícula"),
        (["500", "500"], False, "2 parcelas de R$ 500,00", "10/01/2027, 10/02/2027"),
        (["33.33", "33.33", "33.34"], True, "3 parcelas: 2 de R$ 33,33 e a última de R$ 33,34",
         "na efetivação da matrícula, 10/02/2027, 10/03/2027"),
    ],
)  # fmt: skip
def test_campos_do_plano(amounts: list[str], on_enrollment: bool, text: str, dates: str) -> None:
    lines = tuple(PlanLine(i + 1, date(2027, i + 1, 10), Decimal(a)) for i, a in enumerate(amounts))
    offer = PlanOffer(uuid.uuid4(), "Anual", "v", True, on_enrollment, Decimal(0), lines)
    values = plan_values(offer)
    assert (values["plano_nome"], values["plano_parcelas"], values["plano_vencimentos"]) == ("Anual", text, dates)
    assert values.keys() == PLAN_FIELDS


def test_sem_plano_os_campos_ficam_vazios_e_o_contrato_e_recusado() -> None:
    assert set(plan_values(None).values()) == {""}
    with pytest.raises(DomainError) as error:
        fill("{{plano_parcelas}}", plan_values(None))
    assert "Parcelas do plano de pagamento" in str(error.value)
