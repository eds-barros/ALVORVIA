"""Escolha do adaptador de assinatura pela integração ativa do tenant (ADR-0009, ADR-0018)."""

from __future__ import annotations

from django.conf import settings

from apps.core.models import IntegrationConfig
from apps.enrollment.adapters.signature import FakeSignatureProvider, SignatureError, SignatureProvider

FAKE = "fake"
_fake = FakeSignatureProvider()


def fake_provider() -> FakeSignatureProvider:
    """Instância única do adaptador falso (os envelopes vivem na memória do processo)."""
    return _fake


def active_config() -> IntegrationConfig | None:
    config: IntegrationConfig | None = IntegrationConfig.objects.filter(
        kind=IntegrationConfig.Kind.SIGNATURE, is_active=True
    ).first()
    if config is None or not is_supported(config.provider):
        return None
    return config


def is_supported(provider: str) -> bool:
    return provider == FAKE and settings.SIGNATURE_ALLOW_FAKE


def provider_for(provider: str) -> SignatureProvider:
    """Adaptador pelo identificador. Os reais entram depois da validação em sandbox (ADR-0018)."""
    if not is_supported(provider):
        raise SignatureError("Provedor de assinatura indisponível neste ambiente.")
    return _fake
