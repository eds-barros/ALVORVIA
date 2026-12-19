"""Catálogo inicial de módulos do produto (R1). Planos e preços não são semeados (A VALIDAR)."""

from django.db import migrations

MODULES = [
    # code, name, description, is_core
    ("core", "Núcleo", "Instituição, unidades, cadastros de pessoas, usuários, perfis e auditoria.", True),
    ("privacy", "Privacidade (LGPD)", "Consentimentos e pedidos do titular.", True),
    ("enrollment", "Matrícula", "Captação, matrícula e rematrícula.", False),
    ("academic", "Acadêmico", "Diário, avaliação, notas, frequência e documentos acadêmicos.", False),
    ("finance", "Financeiro", "Planos de pagamento, cobrança, baixas e negociação.", False),
    ("communication", "Comunicação", "Comunicados e notificações.", False),
    ("documents", "Documentos", "Arquivos, modelos e geração de PDF.", False),
    ("imports", "Importação", "Importação de dados de sistemas legados.", False),
    ("portal", "Portal", "Portal do aluno e do responsável.", False),
]


def seed(apps, schema_editor):
    Module = apps.get_model("platform", "Module")
    for code, name, description, is_core in MODULES:
        Module.objects.update_or_create(code=code, defaults={"name": name, "description": description, "is_core": is_core})


def unseed(apps, schema_editor):
    apps.get_model("platform", "Module").objects.filter(code__in=[m[0] for m in MODULES]).delete()


class Migration(migrations.Migration):
    dependencies = [("platform", "0002_tenant_modules_support_invoices")]

    operations = [migrations.RunPython(seed, unseed)]
