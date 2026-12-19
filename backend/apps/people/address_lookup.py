"""Porta ``AddressLookup``: consulta de CEP (docs/arquitetura/integracoes.md).

A falha da consulta nunca bloqueia o cadastro: retorna ``None`` e a tela segue com preenchimento
manual. Só o CEP sai do sistema; nenhum dado da pessoa é enviado ao provedor. O resultado fica em
cache global (o CEP não é dado do tenant).
"""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from typing import Protocol

from django.conf import settings
from django.core.cache import caches

logger = logging.getLogger(__name__)

CEP_PATTERN = re.compile(r"^\d{8}$")
CACHE_SECONDS = 7 * 24 * 60 * 60


@dataclass(frozen=True, slots=True)
class AddressInfo:
    postal_code: str
    street: str
    district: str
    city_name: str
    city_ibge_code: str
    state: str


class AddressLookup(Protocol):
    def lookup(self, postal_code: str) -> AddressInfo | None: ...


class ViaCepLookup:
    """Adaptador do serviço público ViaCEP."""

    url = "https://viacep.com.br/ws/{cep}/json/"

    def lookup(self, postal_code: str) -> AddressInfo | None:
        request = urllib.request.Request(  # noqa: S310 (URL fixa https; CEP validado como 8 dígitos)
            self.url.format(cep=postal_code), headers={"Accept": "application/json"}
        )
        try:
            with urllib.request.urlopen(request, timeout=settings.ADDRESS_LOOKUP_TIMEOUT_SECONDS) as response:  # noqa: S310
                data = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            logger.warning("address_lookup_failed", extra={"provider": "viacep"})
            return None
        if not isinstance(data, dict) or data.get("erro"):
            return None
        return AddressInfo(
            postal_code=postal_code,
            street=str(data.get("logradouro", "")),
            district=str(data.get("bairro", "")),
            city_name=str(data.get("localidade", "")),
            city_ibge_code=str(data.get("ibge", "")),
            state=str(data.get("uf", "")),
        )


class FakeLookup:
    """Adaptador de testes e desenvolvimento sem rede: conhece um CEP fixo."""

    known = AddressInfo(
        postal_code="01310100",
        street="Avenida Paulista",
        district="Bela Vista",
        city_name="São Paulo",
        city_ibge_code="3550308",
        state="SP",
    )

    def lookup(self, postal_code: str) -> AddressInfo | None:
        return self.known if postal_code == self.known.postal_code else None


_PROVIDERS: dict[str, type[AddressLookup]] = {"viacep": ViaCepLookup, "fake": FakeLookup}


def lookup_address(postal_code: str) -> AddressInfo | None:
    """Endereço do CEP (8 dígitos) ou ``None`` se desconhecido ou se o provedor falhar."""
    if not CEP_PATTERN.match(postal_code):
        return None
    cache = caches["global"] if "global" in settings.CACHES else caches["default"]
    key = f"cep:{postal_code}"
    cached = cache.get(key)
    if cached is not None:
        return AddressInfo(**cached)
    provider = _PROVIDERS.get(settings.ADDRESS_LOOKUP_PROVIDER, ViaCepLookup)()
    info = provider.lookup(postal_code)
    if info is not None:
        cache.set(key, asdict(info), CACHE_SECONDS)
    return info
