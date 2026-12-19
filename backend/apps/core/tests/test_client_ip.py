"""IP do cliente atrás de proxies confiáveis (auditoria e rate limiting)."""

from __future__ import annotations

import pytest
from django.test import RequestFactory, override_settings

from apps.core.middleware import client_ip


@pytest.mark.parametrize(
    ("trusted", "xff", "expected"),
    [
        (0, "6.6.6.6, 1.2.3.4", "10.0.0.9"),  # sem proxy confiável: REMOTE_ADDR
        (1, "6.6.6.6, 1.2.3.4", "1.2.3.4"),  # o primeiro item foi forjado pelo cliente
        (1, "1.2.3.4", "1.2.3.4"),
        (2, "6.6.6.6, 1.2.3.4, 10.0.1.5", "1.2.3.4"),
        (3, "1.2.3.4", "1.2.3.4"),  # menos endereços que proxies: o mais antigo
        (1, "", "10.0.0.9"),
    ],
)
def test_client_ip_uses_only_trusted_hops(trusted: int, xff: str, expected: str) -> None:
    meta = {"REMOTE_ADDR": "10.0.0.9"}
    if xff:
        meta["HTTP_X_FORWARDED_FOR"] = xff
    request = RequestFactory().get("/", **meta)
    with override_settings(TRUSTED_PROXY_COUNT=trusted):
        assert client_ip(request) == expected
