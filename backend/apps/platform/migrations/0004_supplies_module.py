"""Módulo Almoxarifado no catálogo (C10.5). Nenhuma escola o recebe sem contratar."""

from django.db import migrations

MODULES = [("supplies", "Almoxarifado", "Itens, estoque por local, movimentos e requisições de material.", False)]


def seed(apps, schema_editor):
    Module = apps.get_model("platform", "Module")
    for code, name, description, is_core in MODULES:
        Module.objects.update_or_create(
            code=code, defaults={"name": name, "description": description, "is_core": is_core}
        )


def unseed(apps, schema_editor):
    apps.get_model("platform", "Module").objects.filter(code__in=[m[0] for m in MODULES]).delete()


class Migration(migrations.Migration):
    dependencies = [("platform", "0003_seed_module_catalog")]

    operations = [migrations.RunPython(seed, unseed)]
