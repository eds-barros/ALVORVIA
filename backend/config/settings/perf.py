"""Medição de desempenho com volume (C9.1). Só aceita um banco próprio, com nome terminado em ``_perf``."""

from django.core.exceptions import ImproperlyConfigured

from .local import *

DATABASES["default"]["NAME"] = env("PERF_DATABASE_NAME", default="alvorvia_perf")
if not DATABASES["default"]["NAME"].endswith("_perf"):
    raise ImproperlyConfigured("PERF_DATABASE_NAME precisa terminar em _perf.")

# Como em produção: sem o registro de consultas do modo DEBUG.
DEBUG = False
CONN_MAX_AGE = 60
DATABASES["default"]["CONN_MAX_AGE"] = CONN_MAX_AGE
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    scope: "100000/min" for scope in ("auth", "auth_sensitive", "public_form", "address_lookup")
}
