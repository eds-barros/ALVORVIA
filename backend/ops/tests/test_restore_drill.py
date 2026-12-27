"""Teste de restauração do backup (RNF-DIS-03)."""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import replace
from typing import Any

import psycopg
import pytest
from django.db import connection

from apps.core import crypto
from ops import restore_drill
from ops.restore_drill import Fingerprint, Report, check_content, compare, harmless, normalize

BASE = Fingerprint({"t.aluno": (2, "10")}, {"índices": {"i1"}}, {"t.seq": 5})


def test_comparacao_aponta_cada_tipo_de_diferenca() -> None:
    assert compare(BASE, BASE) == []
    assert compare(BASE, replace(BASE, sequences={"t.seq": 9})) == []  # banco em uso durante a cópia
    assert "1 no restaurado" in compare(BASE, replace(BASE, tables={"t.aluno": (1, "10")}))[0]
    assert "conteúdo diferente" in compare(BASE, replace(BASE, tables={"t.aluno": (2, "11")}))[0]
    assert "falta" in compare(BASE, replace(BASE, tables={}))[0]
    assert "índices: falta i1" in compare(BASE, replace(BASE, structure={"índices": set()}))[0]
    assert "sequência" in compare(BASE, replace(BASE, sequences={"t.seq": 1}))[0]


def test_grafias_da_mesma_regra_sao_iguais_e_regras_diferentes_nao() -> None:
    before = "CHECK (((status)::text = ANY ((ARRAY['a'::character varying, 'b'::character varying])::text[])))"
    after = "CHECK (((status)::text = ANY (ARRAY[('a'::character varying)::text, ('b'::character varying)::text])))"
    assert normalize(before) == normalize(after)
    assert normalize(before) != normalize(after.replace("'b'", "'c'"))


def test_so_o_tempo_limite_do_cliente_mais_novo_e_tolerado() -> None:
    newer = (
        'pg_restore: error: could not execute query: ERROR:  unrecognized configuration parameter "transaction_timeout"'
        "\nCommand was: SET transaction_timeout = 0;\npg_restore: warning: errors ignored on restore: 1"
    )
    assert harmless(newer)
    assert not harmless(newer + '\npg_restore: error: could not execute query: ERROR:  relation "x" does not exist')
    assert not harmless("")


@pytest.mark.postgres
def test_conferencia_acusa_chave_errada_e_escola_sem_schema(tenants: list[Any], settings: Any) -> None:
    from cryptography.fernet import Fernet

    from apps.identity.models import TotpDevice, User

    user = User.objects.create_user("restauracao@example.com")
    TotpDevice.objects.create(user=user, encrypted_secret="SEGREDO")
    with restore_drill.connect(connection.settings_dict["NAME"]) as conn:
        good = Report()
        check_content(conn, good)
        assert good.problems == []
        assert good.values["escolas"] == 2
        assert good.values["migracoes_a_aplicar"] == 0
        assert good.values["campos_cifrados_lidos"] >= 1

        type(tenants[1]).objects.filter(pk=tenants[1].pk).update(schema_name="t_sumiu")
        keys = settings.FIELD_ENCRYPTION_KEYS
        settings.FIELD_ENCRYPTION_KEYS = [Fernet.generate_key().decode()]
        crypto.reset_key_cache()
        try:
            bad = Report()
            check_content(conn, bad)
        finally:
            settings.FIELD_ENCRYPTION_KEYS = keys
            crypto.reset_key_cache()
    assert any("t_sumiu" in p for p in bad.problems)
    assert any("não abrem" in p for p in bad.problems)


@pytest.mark.postgres
@pytest.mark.skipif(
    not shutil.which("pg_dump", path=os.environ.get("PG_BIN") or None), reason="pg_dump ausente (PG_BIN)"
)
@pytest.mark.skipif(os.environ.get("DATABASE_POOL_MODE") == "transaction", reason="pg_dump não passa pelo PgBouncer")
def test_ciclo_completo_restaura_igual_e_apaga_o_que_criou(
    tenants: list[Any], settings: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    name = connection.settings_dict["NAME"]
    settings.DATABASES["default"]["NAME"] = name
    assert restore_drill.drill(os.environ.get("PG_BIN", ""), 4, keep=False) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["resultado"] == "OK"
    assert result["tabelas"] > 100
    with pytest.raises(psycopg.OperationalError):
        restore_drill.connect(f"{name}_restore")
