"""Escolha do gateway e credenciais do tenant (ADR-0009, RN-FIN-010)."""

from __future__ import annotations

import json
import secrets
import uuid
from dataclasses import dataclass

from django.conf import settings
from django.db import transaction

from apps.audit.interfaces import AuditAction, record
from apps.core.exceptions import DomainError
from apps.core.models import IntegrationConfig
from apps.finance.adapters.asaas import AsaasGateway
from apps.finance.adapters.gateway import FakeGateway, GatewayError, PaymentGateway

FAKE = "fake"
ASAAS = "asaas"
KIND = IntegrationConfig.Kind.PAYMENT_GATEWAY
_fake = FakeGateway()


def fake_gateway() -> FakeGateway:
    """Instância única do adaptador falso (as cobranças vivem na memória do processo)."""
    return _fake


def providers() -> list[str]:
    return [ASAAS, FAKE] if settings.PAYMENT_ALLOW_FAKE else [ASAAS]


def _usable(config: IntegrationConfig) -> bool:
    return config.provider in providers() and (config.is_sandbox or settings.PAYMENT_ALLOW_PRODUCTION)


def active_config() -> IntegrationConfig | None:
    config: IntegrationConfig | None = IntegrationConfig.objects.filter(kind=KIND, is_active=True).first()
    return config if config is not None and _usable(config) else None


def gateway_for(provider: str) -> PaymentGateway:
    """Adaptador com a credencial mais recente do provedor, mesmo que a escola já use outro."""
    config = (
        IntegrationConfig.objects.filter(kind=KIND, provider=provider).order_by("-is_active", "-created_at").first()
    )
    if config is None or not _usable(config):
        raise GatewayError("provider_unavailable")
    if provider == FAKE:
        return _fake
    keys = json.loads(config.encrypted_credentials)
    return AsaasGateway(keys["api_key"], keys["webhook_secret"], config.is_sandbox)


@dataclass(frozen=True, slots=True)
class SavedGateway:
    config: IntegrationConfig
    # Só quando foi criado agora: a escola copia para o painel do provedor, e depois não dá para ver.
    webhook_secret: str


@transaction.atomic
def save_gateway(*, provider: str, api_key: str, is_sandbox: bool, actor_id: uuid.UUID) -> SavedGateway:
    """Ativa o gateway da escola. Trocar só a chave, no mesmo ambiente, mantém o endereço do webhook."""
    if provider not in providers():
        raise DomainError(
            "Provedor indisponível.", code="validation_error", errors={"provider": ["Provedor indisponível."]}
        )
    if not is_sandbox and not settings.PAYMENT_ALLOW_PRODUCTION:
        message = "O ambiente de produção só é liberado depois da homologação do gateway."
        raise DomainError(message, code="gateway_production_disabled", errors={"is_sandbox": [message]})
    api_key = api_key.strip()
    if provider != FAKE and not api_key:
        raise DomainError(
            "Informe a chave de API.", code="validation_error", errors={"api_key": ["Informe a chave de API."]}
        )
    current: IntegrationConfig | None = (
        IntegrationConfig.objects.select_for_update().filter(kind=KIND, is_active=True).first()
    )
    secret = ""
    if current is not None and (current.provider, current.is_sandbox) == (provider, is_sandbox):
        config = current
        keys = json.loads(config.encrypted_credentials)
        config.encrypted_credentials = json.dumps({**keys, "api_key": api_key})
        config.save()
    else:
        IntegrationConfig.objects.filter(kind=KIND, is_active=True).update(is_active=False)
        secret = secrets.token_urlsafe(32)
        config = IntegrationConfig.objects.create(
            kind=KIND, provider=provider, is_sandbox=is_sandbox, webhook_token=secrets.token_urlsafe(32),
            encrypted_credentials=json.dumps({"api_key": api_key, "webhook_secret": secret}),
        )  # fmt: skip
    record(
        AuditAction.UPDATE, entity_type=IntegrationConfig._meta.label, entity_id=config.id,
        changes={"provider": [current.provider if current else None, provider],
                 "is_sandbox": [current.is_sandbox if current else None, is_sandbox], "api_key": ["***", "***"]},
    )  # fmt: skip
    return SavedGateway(config, secret)
