"""Ambiente local de desenvolvimento (Docker Compose)."""

from .base import *

DEBUG = True
# "api" é o host interno usado pelo BFF (serviço do Compose).
ALLOWED_HOSTS = [".localhost", "localhost", "127.0.0.1", ".alvorvia.local", "api"]

REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [
    "rest_framework.renderers.JSONRenderer",
    "rest_framework.renderers.BrowsableAPIRenderer",
]

SPECTACULAR_SETTINGS["SERVE_PERMISSIONS"] = ["rest_framework.permissions.AllowAny"]

# Execução sem Docker e sem Redis (ALVORVIA_LOCAL_INMEMORY=true): cache em memória do processo,
# tarefas Celery executadas na hora e e-mails impressos no console do runserver.
# Serve só para testar à mão com um único processo; não reproduz concorrência nem filas.
if env.bool("ALVORVIA_LOCAL_INMEMORY", default=False):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "KEY_FUNCTION": "django_tenants.cache.make_key",
            "REVERSE_KEY_FUNCTION": "django_tenants.cache.reverse_key",
        },
        "global": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "global"},
    }
    CELERY_TASK_ALWAYS_EAGER = True
    CELERY_TASK_EAGER_PROPAGATES = True
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Documentos no disco local, liberados na hora (sem antimalware nem Celery no ambiente local).
DOCUMENTS_STORAGE = "local"
DOCUMENTS_SCAN_INLINE = True
SIGNATURE_ALLOW_FAKE = True
PAYMENT_ALLOW_FAKE = True
