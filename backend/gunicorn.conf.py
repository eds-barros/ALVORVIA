"""Servidor da API em produção (ADR-0008). O gunicorn lê este arquivo sozinho, por estar na pasta de trabalho."""

from __future__ import annotations

import gc
import os
from importlib import import_module
from typing import Any

bind = "0.0.0.0:8000"
workers = int(os.environ.get("WEB_CONCURRENCY", "3"))
# Sem o log de acesso próprio: ele grava a URL com a busca digitada e o IP. A linha ``http_request`` o substitui.
accesslog = None


def freeze_startup_objects() -> None:
    """Tira da coleta de lixo o que a aplicação carregou na partida (rotas, models, serializers).

    Sem isso, a coleta completa percorre centenas de milhares de objetos que nunca serão liberados. Na medição da
    C9.2, isso somava cerca de 150 ms a uma em cada quatro requisições do resumo acadêmico.
    """
    from django.conf import settings

    # As rotas só seriam importadas na primeira requisição, depois do congelamento.
    for urlconf in {settings.ROOT_URLCONF, settings.PUBLIC_SCHEMA_URLCONF}:
        import_module(urlconf)
    gc.collect()
    gc.freeze()


def post_worker_init(worker: Any) -> None:
    from apps.core import telemetry

    telemetry.configure()
    freeze_startup_objects()
