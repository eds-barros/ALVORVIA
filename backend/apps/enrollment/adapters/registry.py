"""Escolha do adaptador de assinatura pela integração ativa do tenant (ADR-0009, ADR-0018)."""

from __future__ import annotations

import json

from django.conf import settings

from apps.core.models import IntegrationConfig
from apps.enrollment.adapters.signature import FakeSignatureProvider, SignatureError, SignatureProvider
from apps.enrollment.adapters.zapsign import ZapSignProvider

FAKE = "fake"
ZAPSIGN = "zapsign"
KIND = IntegrationConfig.Kind.SIGNATURE
_fake = FakeSignatureProvider()


def fake_provider() -> FakeSignatureProvider:
    """Instância única do adaptador falso (os envelopes vivem na memória do processo)."""
    return _fake


def _usable(config: IntegrationConfig) -> bool:
    return is_supported(config.provider) and (config.is_sandbox or settings.SIGNATURE_ALLOW_PRODUCTION)


def active_config() -> IntegrationConfig | None:
    config: IntegrationConfig | None = IntegrationConfig.objects.filter(kind=KIND, is_active=True).first()
    return config if config is not None and _usable(config) else None


def is_supported(provider: str) -> bool:
    return provider == ZAPSIGN or (provider == FAKE and settings.SIGNATURE_ALLOW_FAKE)


def provider_for(provider: str) -> SignatureProvider:
    """Adaptador com a credencial mais recente do provedor, mesmo que a escola já use outro."""
    if provider == FAKE and settings.SIGNATURE_ALLOW_FAKE:
        return _fake
    config = (
        IntegrationConfig.objects.filter(kind=KIND, provider=provider).order_by("-is_active", "-created_at").first()
    )
    if config is None or not _usable(config):
        raise SignatureError("Provedor de assinatura indisponível neste ambiente.")
    keys = json.loads(config.encrypted_credentials)
    return ZapSignProvider(keys["api_token"], keys["webhook_secret"], config.is_sandbox)
