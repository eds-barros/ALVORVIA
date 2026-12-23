"""Texto e PDF do contrato (ADR-0033)."""

from __future__ import annotations

import pytest

from apps.core.exceptions import DomainError
from apps.enrollment.contract_text import fill, render_pdf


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
