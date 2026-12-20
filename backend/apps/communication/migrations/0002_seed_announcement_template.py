"""Modelo de e-mail padrão do comunicado publicado (editável pela instituição)."""

from django.db import migrations

CODE = "announcement.published"


def seed(apps, schema_editor):  # type: ignore[no-untyped-def]
    apps.get_model("communication", "MessageTemplate").objects.get_or_create(
        code=CODE,
        defaults={
            "name": "Comunicado publicado (e-mail)",
            "channel": "email",
            "subject": "Novo comunicado: ${title}",
            "body": "Olá, ${name}.\n\n${title}\n\n${body}\n\nAcesse o ALVORVIA para ler o comunicado completo.",
        },
    )


def unseed(apps, schema_editor):  # type: ignore[no-untyped-def]
    apps.get_model("communication", "MessageTemplate").objects.filter(code=CODE).delete()


class Migration(migrations.Migration):
    dependencies = [("communication", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
