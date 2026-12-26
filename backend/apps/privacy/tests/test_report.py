"""Leiaute do relatório do titular (sem banco)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal

from apps.core import personal_data as pd
from apps.privacy import report


def test_textos_em_portugues() -> None:
    assert pd.text(date(2026, 3, 1)) == "01/03/2026"
    assert [pd.text(v) for v in (None, True, False, Decimal("7.50"), Decimal("10"))] == ["", "Sim", "Não", "7,5", "10"]
    assert pd.money(Decimal("1234.5")) == "R$ 1.234,50" and pd.money(None) == ""


def test_pdf_aceita_texto_longo_e_caractere_fora_da_fonte() -> None:
    sections = [
        pd.pairs("Identificação", [("Nome", "Zoë 山田"), ("Vazio", None)]),
        pd.table("Notas", ["Disciplina", "Nota"], [("Matemática", Decimal("9.5"))]),
        pd.table("Pareceres", ["Etapa", "Texto"], [("1º bimestre", "palavra " * 3000)]),
    ]
    assert report.as_pdf([("Titular", "Zoë")], sections, "Protocolo X").startswith(b"%PDF")
    body = json.loads(report.as_json([("Titular", "Zoë")], sections, datetime(2026, 1, 1, tzinfo=UTC)))
    assert body["secoes"][0]["fields"]["Nome"] == "Zoë 山田"
    assert body["secoes"][1]["items"] == [{"Disciplina": "Matemática", "Nota": "9,5"}]


def test_secao_vazia() -> None:
    assert pd.table("X", ["A"], []).is_empty and pd.pairs("X", [("A", None)]).is_empty
