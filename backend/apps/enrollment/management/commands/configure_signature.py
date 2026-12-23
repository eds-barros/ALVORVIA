"""Ativa um provedor de assinatura em um tenant (a tela entra com o primeiro adaptador real)."""

from __future__ import annotations

import secrets
from argparse import ArgumentParser
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_tenants.utils import schema_context

from apps.core.models import IntegrationConfig
from apps.enrollment.adapters.registry import is_supported


class Command(BaseCommand):
    help = "Ativa o provedor de assinatura eletrônica no schema informado."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--schema", required=True)
        parser.add_argument("--provider", default="fake")

    def handle(self, *args: Any, **options: Any) -> None:
        if not is_supported(options["provider"]):
            raise CommandError("Provedor indisponível neste ambiente.")
        kind = IntegrationConfig.Kind.SIGNATURE
        with schema_context(options["schema"]), transaction.atomic():
            IntegrationConfig.objects.filter(kind=kind, is_active=True).update(is_active=False)
            IntegrationConfig.objects.create(
                kind=kind, provider=options["provider"], encrypted_credentials="{}",
                webhook_token=secrets.token_urlsafe(32), is_sandbox=True,
            )  # fmt: skip
        self.stdout.write(self.style.SUCCESS("Assinatura eletrônica ativada."))
