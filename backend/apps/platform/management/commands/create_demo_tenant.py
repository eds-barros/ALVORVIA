"""Cria uma escola fictícia, com todos os módulos, no ambiente de homologação (ADR-0058)."""

from __future__ import annotations

import secrets
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.core.validators import is_valid_cnpj
from apps.platform.models import Module, Plan


def example_cnpj() -> str:
    """CNPJ válido só na conta dos dígitos. Muda a cada escola, porque não pode repetir."""
    body = f"{secrets.randbelow(10**8):08d}0001"
    return next(cnpj for digits in range(100) if is_valid_cnpj(cnpj := f"{body}{digits:02d}"))


class Command(BaseCommand):
    help = "Cria uma escola fictícia com todos os módulos. Só funciona em homologação ou no computador local."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("slug", help="Endereço da escola. Ex.: demo")
        parser.add_argument("name", help="Nome da escola")
        parser.add_argument("admin_email")
        parser.add_argument("admin_name")

    def handle(self, *args: Any, **options: Any) -> None:
        if settings.ENVIRONMENT not in {"homologation", "local"}:
            raise CommandError("Escola fictícia só pode ser criada em homologação ou no computador local.")
        plan, created = Plan.objects.get_or_create(
            code="demonstracao", defaults={"name": "Demonstração", "max_active_students": 1000, "monthly_price": 0}
        )
        if created:
            plan.modules.set(Module.objects.all())
        call_command(
            "provision_tenant", slug=options["slug"], name=options["name"], legal_name=options["name"],
            cnpj=example_cnpj(), plan=plan.code, contact_email=options["admin_email"],
            admin_email=options["admin_email"], admin_name=options["admin_name"], stdout=self.stdout,
        )  # fmt: skip
        self.stdout.write(f"Endereço: https://{options['slug']}.{settings.ALVORVIA_BASE_DOMAIN}")
