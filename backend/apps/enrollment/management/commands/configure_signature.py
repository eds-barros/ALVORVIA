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
        credentials = {}
        if options["provider"] != FAKE:
            token = os.environ.get(options["token_env"], "").strip()
            if not token:
                raise CommandError("Informe em --token-env uma variável de ambiente com a chave da API.")
            credentials = {"api_token": token, "webhook_secret": secrets.token_urlsafe(32)}
        kind = IntegrationConfig.Kind.SIGNATURE
        with schema_context(options["schema"]), transaction.atomic():
            IntegrationConfig.objects.filter(kind=kind, is_active=True).update(is_active=False)
            IntegrationConfig.objects.create(
                kind=kind, provider=options["provider"], encrypted_credentials=json.dumps(credentials),
                webhook_token=secrets.token_urlsafe(32), is_sandbox=not options["production"],
            )  # fmt: skip
        self.stdout.write(self.style.SUCCESS("Assinatura eletrônica ativada."))
