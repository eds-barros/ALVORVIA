"""Configuração do servidor de produção."""

import gc
import runpy
from pathlib import Path

from django.conf import settings


def test_servidor_congela_o_que_carregou_na_partida():
    conf = runpy.run_path(str(Path(settings.BASE_DIR) / "gunicorn.conf.py"))
    assert conf["bind"] == "0.0.0.0:8000"
    assert conf["accesslog"] is None  # traria a URL com a busca digitada
    try:
        conf["post_worker_init"](None)
        assert gc.get_freeze_count() > 10_000
    finally:
        gc.unfreeze()
