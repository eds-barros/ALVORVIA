"""Preenche com dados fictícios uma escola vazia de homologação (ADR-0058)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.core.validators import validate_email
from django_tenants.utils import tenant_context

from apps.identity.interfaces import list_members
from apps.platform.models import Tenant


class Command(BaseCommand):
    help = "Preenche uma escola vazia com dados fictícios. Só funciona em homologação ou no computador local."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("slug", help="Endereço da escola. Ex.: demo")
        parser.add_argument("signer_email", help="E-mail seu, que receberá o contrato de teste da ZapSign")

    def handle(self, *args: Any, **options: Any) -> None:
        from demo.school import fill

        if settings.ENVIRONMENT not in {"homologation", "local"}:
            raise CommandError("Dados fictícios só entram em homologação ou no computador local.")
        try:
            validate_email(options["signer_email"])
        except ValidationError:
            raise CommandError("E-mail inválido.") from None
        tenant = Tenant.objects.filter(slug=options["slug"]).first()
        if tenant is None:
            raise CommandError("Escola não encontrada. Crie-a antes com create_demo_tenant.")
        # O primeiro vínculo é o do administrador criado com a escola.
        admin = min(list_members(tenant.id)[:50], key=lambda m: str(m.invited_at)).user_id
        with tenant_context(tenant):
            from django.apps import apps

            # Nunca mistura com o que alguém já cadastrou.
            if apps.get_model("institution", "Unit").objects.exists():
                raise CommandError("A escola já tem unidades cadastradas. Nada foi alterado.")
            invited = fill(tenant.id, tenant.slug, admin, options["signer_email"])
        self.stdout.write(self.style.SUCCESS("Escola preenchida."))
        self.stdout.write("Matrícula pronta para assinar: Aurora Exemplo da Assinatura.")
        self.stdout.write(f"Convites na caixa de e-mails: {', '.join(invited)}")
