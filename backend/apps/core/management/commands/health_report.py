"""Mostra agora o relatório que os alarmes leem a cada cinco minutos (docs/operacao)."""

from __future__ import annotations

import json
from typing import Any

from django.core.management.base import BaseCommand

from apps.core.health_report import collect


class Command(BaseCommand):
    help = "Conta eventos, e-mails, auditoria e tarefas parados em todas as escolas."

    def handle(self, *args: Any, **options: Any) -> None:
        self.stdout.write(json.dumps(collect(), ensure_ascii=False, indent=2))
