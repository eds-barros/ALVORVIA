"""Cadastra e provisiona um tenant pela linha de comando (RF-PLT-002)."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.core.exceptions import DomainError
from apps.platform.models import Tenant
from apps.platform.services.tenants import NewTenant, create_tenant, provision_tenant


class Command(BaseCommand):
    help = "Cadastra um tenant e provisiona o schema de forma síncrona (ou reprocessa um tenant com falha)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--slug", required=True)
        parser.add_argument("--name", help="Nome de exibição")
        parser.add_argument("--legal-name")
        parser.add_argument("--cnpj")
        parser.add_argument("--plan", help="Código do plano")
        parser.add_argument("--contact-email")
        parser.add_argument("--admin-email", required=True)
        parser.add_argument("--admin-name", required=True)
        parser.add_argument("--retry", action="store_true", help="Reprocessa um tenant em 'failed'")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            if options["retry"]:
                tenant = Tenant.objects.filter(slug=options["slug"]).first()
                if tenant is None:
                    raise CommandError("Tenant não encontrado.")
            else:
                missing = [k for k in ("name", "legal_name", "cnpj", "plan", "contact_email") if not options[k]]
                if missing:
                    raise CommandError(f"Parâmetros obrigatórios: {', '.join(missing)}")
                # Cadastro sem a tarefa assíncrona: o provisionamento roda logo abaixo, nesta execução.
                tenant = create_tenant(
                    NewTenant(
                        slug=options["slug"],
                        display_name=options["name"],
                        legal_name=options["legal_name"],
                        cnpj=options["cnpj"],
                        plan_code=options["plan"],
                        contact_email=options["contact_email"],
                        admin_email=options["admin_email"],
                        admin_name=options["admin_name"],
                    ),
                    enqueue=False,
                )
            tenant = provision_tenant(tenant.id, options["admin_email"], options["admin_name"])
        except DomainError as exc:
            raise CommandError(f"{exc.code}: {exc.detail}") from exc
        self.stdout.write(self.style.SUCCESS(f"Tenant {tenant.slug} ({tenant.schema_name}): {tenant.status}"))
