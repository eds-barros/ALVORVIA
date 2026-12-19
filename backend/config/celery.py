"""Aplicação Celery ciente de tenant.

``tenant-schemas-celery`` grava o schema corrente no cabeçalho ``_schema_name`` de cada
tarefa enfileirada e o restaura no worker (multi-tenancy §5). As tarefas de domínio herdam
``apps.core.tasks.TenantAtomicTask``, que executa o corpo dentro de ``transaction.atomic``
(multi-tenancy §9.1, risco R-A03).
"""

import os

from tenant_schemas_celery.app import CeleryApp

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = CeleryApp("alvorvia")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
