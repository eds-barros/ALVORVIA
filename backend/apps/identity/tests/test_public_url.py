"""Links públicos dos e-mails (convite, redefinição de senha)."""

from __future__ import annotations

import pytest
from django.test import override_settings

from apps.identity.services.accounts import public_url

BASE = {"ALVORVIA_BASE_DOMAIN": "alvorvia.localhost", "ALVORVIA_CONSOLE_HOST": "console.alvorvia.localhost"}


@pytest.mark.parametrize(
    ("scheme", "port", "slug", "expected"),
    [
        ("https", "", "alfa123", "https://alfa123.alvorvia.localhost/convite"),
        ("http", "3000", "alfa123", "http://alfa123.alvorvia.localhost:3000/convite"),
        ("http", "3000", None, "http://console.alvorvia.localhost:3000/convite"),
    ],
)
def test_public_url_includes_port_only_when_configured(scheme: str, port: str, slug: str | None, expected: str) -> None:
    with override_settings(**BASE, ALVORVIA_PUBLIC_SCHEME=scheme, ALVORVIA_PUBLIC_PORT=port):
        assert public_url(slug, "/convite") == expected
