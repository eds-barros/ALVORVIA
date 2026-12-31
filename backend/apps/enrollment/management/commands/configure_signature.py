"""Ativa um provedor de assinatura em um tenant (a tela de configuração ainda não existe)."""

from __future__ import annotations

import json
import os
import secrets
from argparse import ArgumentParser
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_tenants.utils import schema_context

from apps.core.models import IntegrationConfig
from apps.enrollment.adapters.registry import FAKE, is_supported
from apps.enrollment.adapters.signature import SignatureError
from apps.enrollment.adapters.zapsign import ZapSignProvider
from apps.identity.interfaces import public_url


class Command(BaseCommand):
    help = "Ativa o provedor de assinatura eletrônica no schema informado."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--schema", required=True)
        parser.add_argument("--provider", default="fake")
        # A chave nunca vai na linha de comando: ficaria no histórico do terminal.
        parser.add_argument("--token-env", default="", help="Variável de ambiente com a chave da API")
        parser.add_argument("--production", action="store_true", help="Usa o ambiente de produção do provedor")

    def handle(self, *args: Any, **options: Any) -> None:
        if not is_supported(options["provider"]):
            raise CommandError("Provedor indisponível neste ambiente.")
        if options["production"] and not settings.SIGNATURE_ALLOW_PRODUCTION:
            raise CommandError("A produção só é liberada depois da homologação (ADR-0018).")
        credentials: dict[str, Any] = {}
        if options["provider"] != FAKE:
            token = os.environ.get(options["token_env"], "").strip()
            if not token:
                raise CommandError("Informe em --token-env uma variável de ambiente com a chave da API.")
            credentials = {"api_token": token, "webhook_secret": secrets.token_urlsafe(32)}
        kind = IntegrationConfig.Kind.SIGNATURE
        webhook_token, sandbox = secrets.token_urlsafe(32), not options["production"]
        # O schema é ``t_<endereço da escola>`` (RN-PLT-005).
        slug = options["schema"].removeprefix("t_")
        url = public_url(slug, f"/api/v1/webhooks/{options['provider']}/{webhook_token}/")
        with schema_context(options["schema"]):
            with transaction.atomic():
                old = list(IntegrationConfig.objects.select_for_update().filter(kind=kind, is_active=True))
                IntegrationConfig.objects.filter(kind=kind, is_active=True).update(is_active=False)
                # O provedor não alcança um endereço local; a varredura de hora em hora cobre a falta do aviso.
                if credentials and url.startswith("https://"):
                    try:
                        credentials["webhook_id"] = _zapsign(credentials, sandbox).register_webhook(url)
                    except SignatureError as exc:
                        raise CommandError(
                            f"A ZapSign não aceitou o cadastro do aviso ({exc}). Confira a chave. Nada foi alterado."
                        ) from None
                IntegrationConfig.objects.create(
                    kind=kind, provider=options["provider"], encrypted_credentials=json.dumps(credentials),
                    webhook_token=webhook_token, is_sandbox=sandbox,
                )  # fmt: skip
            for config in old:
                self._forget(config)
        self.stdout.write(self.style.SUCCESS("Assinatura eletrônica ativada."))
        if "webhook_id" in credentials:
            self.stdout.write("Aviso cadastrado na ZapSign: as assinaturas chegam sozinhas.")
        elif credentials:
            self.stdout.write("Endereço local: sem aviso. A situação é consultada de hora em hora.")

    def _forget(self, config: IntegrationConfig) -> None:
        """Tira da ZapSign o aviso da configuração anterior, que passaria a receber 404."""
        keys = json.loads(config.encrypted_credentials)
        if "webhook_id" not in keys:
            return
        try:
            _zapsign(keys, config.is_sandbox).remove_webhook(keys["webhook_id"])
        except SignatureError as exc:
            self.stderr.write(f"O aviso anterior não foi removido da ZapSign ({exc}). Apague-o no painel deles.")


def _zapsign(keys: dict[str, Any], sandbox: bool) -> ZapSignProvider:
    return ZapSignProvider(keys["api_token"], keys["webhook_secret"], sandbox)
