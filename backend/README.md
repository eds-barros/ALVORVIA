# ALVORVIA — backend

API Django 5.2 (monólito modular multi-tenant). Documentação: [docs/modulos/fundacao.md](../docs/modulos/fundacao.md).

```bash
uv sync --extra dev
export DJANGO_SETTINGS_MODULE=config.settings.test
pytest -m "not postgres"      # sem banco
```
