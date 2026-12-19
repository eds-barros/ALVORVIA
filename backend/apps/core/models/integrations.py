"""Configuração de integrações externas por tenant (ADR-0009)."""

from __future__ import annotations

from django.db import models

from apps.core.fields import EncryptedTextField
from apps.core.models.base import BaseModel


class IntegrationConfig(BaseModel):
    """Provedor e credenciais de uma integração externa do tenant."""

    class Kind(models.TextChoices):
        PAYMENT_GATEWAY = "payment_gateway", "Gateway de pagamento"
        SIGNATURE = "signature", "Assinatura eletrônica"
        EMAIL = "email", "E-mail"
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        INVOICE = "invoice", "NFS-e"

    kind = models.CharField(max_length=30, choices=Kind.choices)
    provider = models.CharField(max_length=60, db_comment="Identificador do adaptador, ex.: fake, gateway_x")
    encrypted_credentials = EncryptedTextField(db_comment="Credenciais em JSON, criptografadas (ADR-0013)")
    settings = models.JSONField(default=dict, blank=True, db_comment="Configurações não secretas")
    webhook_token = models.CharField(max_length=64, unique=True, db_comment="Token opaco usado na URL de webhook")
    is_active = models.BooleanField(default=True)
    is_sandbox = models.BooleanField(default=False)

    class Meta:
        db_table = "core_integration_config"
        db_table_comment = "Integrações externas configuradas pelo tenant"
        constraints = [
            models.UniqueConstraint(
                fields=["kind"], condition=models.Q(is_active=True), name="integration_one_active_per_kind"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kind}:{self.provider}"
