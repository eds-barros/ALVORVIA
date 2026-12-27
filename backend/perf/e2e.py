"""API dos testes de ponta a ponta: recria a escola fictícia e atende na porta informada (C9.3).

    DJANGO_SETTINGS_MODULE=config.settings.e2e python -m perf.e2e [--port 8020]

Só o Playwright chama este módulo (``frontend/playwright.config.ts``). Além da escola de ``perf.seed``, prepara o que
os roteiros precisam em qualquer dia do ano: todos os dias letivos, contrato publicado,
assinatura e gateway falsos e um aluno ainda sem matrícula.
"""

from __future__ import annotations

import argparse
import uuid
from datetime import date
from typing import Any

import django

from perf.seed import cpf, seed_all

STUDENTS = 81
OTHER = "outra"
CANDIDATE, GUARDIAN = "Aurora Teste da Matrícula", "Marta Teste da Matrícula"
CONTRACT = "# Partes\n{{instituicao_razao_social}} e {{responsavel_nome}}, CPF {{responsavel_cpf}}. Turma {{turma}}."


def prepare(tenant: Any) -> None:
    from django.core.management import call_command
    from django.utils import timezone
    from django_tenants.utils import tenant_context

    from apps.documents.interfaces import publish_template
    from apps.enrollment.contracts import TEMPLATE_CODE
    from apps.finance.adapters.registry import FAKE, save_gateway
    from apps.institution.models import AcademicPeriod, Unit
    from apps.people import services as people

    call_command("configure_signature", schema=tenant.schema_name)
    with tenant_context(tenant):
        publish_template(TEMPLATE_CODE, title="Contrato", body=CONTRACT, actor_id=uuid.uuid4())
        AcademicPeriod.objects.update(school_weekdays=[1, 2, 3, 4, 5, 6, 7])
        save_gateway(provider=FAKE, api_key="", is_sandbox=True, actor_id=uuid.uuid4())
        child = people.create_person(
            people.PersonInput(full_name=CANDIDATE, birth_date=date(timezone.localdate().year - 7, 1, 1))
        )
        guardian = people.create_person(
            people.PersonInput(
                full_name=GUARDIAN, birth_date=date(1988, 5, 5), cpf=cpf(400_000_001), email="marta@perf.example.com"
            )
        )
        student = people.create_student(child.id, people.StudentInput(unit_id=Unit.objects.earliest("code").id))
        people.link_guardian(
            student.id, guardian.id,
            people.LinkInput(relationship="mother", is_legal_guardian=True, is_financial=True, is_pedagogical=True),
        )  # fmt: skip


def second_school() -> None:
    """Outra escola, para provar que a sessão de uma não abre a outra."""
    from apps.platform.services.tenants import NewTenant, create_tenant, provision_tenant

    email = "admin@outra.example.com"
    tenant = create_tenant(
        NewTenant(OTHER, "Outra Escola", "Outra Escola", "11444777000161", "perf", "outra@example.com", email, "Admin"),
        enqueue=False,
    )
    provision_tenant(tenant.id, email, "Admin")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8020)
    parser.add_argument("--only-prepare", action="store_true", help="recria a escola e termina")
    options = parser.parse_args()
    django.setup()
    from django.core.management import call_command

    prepare(seed_all(STUDENTS, audit_total=500))
    second_school()
    if options.only_prepare:
        return
    call_command("runserver", f"127.0.0.1:{options.port}", use_reloader=False)


if __name__ == "__main__":
    main()
