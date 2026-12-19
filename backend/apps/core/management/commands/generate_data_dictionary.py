"""Gera ``docs/dados/dicionario/`` a partir dos models (ADR-0016).

``--check`` não escreve: falha se os arquivos estiverem desatualizados (usado no CI).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.core.data_dictionary import default_output_dir, render_all


class Command(BaseCommand):
    help = "Gera o dicionário de dados a partir dos models."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--output", type=Path, default=None, help="Diretório de saída.")
        parser.add_argument("--check", action="store_true", help="Apenas verifica se está atualizado.")

    def handle(self, *args: Any, **options: Any) -> None:
        output: Path = options["output"] or default_output_dir()
        files = render_all()
        if options["check"]:
            stale = [
                name
                for name, content in files.items()
                if not (output / name).exists() or (output / name).read_text(encoding="utf-8") != content
            ]
            if stale:
                raise CommandError(
                    "Dicionário de dados desatualizado: "
                    + ", ".join(sorted(stale))
                    + ". Rode `python manage.py generate_data_dictionary`."
                )
            self.stdout.write(self.style.SUCCESS("Dicionário de dados atualizado."))
            return
        output.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (output / name).write_text(content, encoding="utf-8", newline="\n")
        self.stdout.write(self.style.SUCCESS(f"{len(files)} arquivos gerados em {output}."))
