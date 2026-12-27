"""Aplicação Celery ciente de tenant.

``tenant-schemas-celery`` grava o schema corrente no cabeçalho ``_schema_name`` de cada
tarefa enfileirada e o restaura no worker (multi-tenancy §5). As tarefas de domínio herdam
``apps.core.tasks.TenantAtomicTask``, que executa o corpo dentro de ``transaction.atomic``
(multi-tenancy §9.1, risco R-A03).
"""

import os

from celery.signals import setup_logging, worker_process_init
from tenant_schemas_celery.app import CeleryApp

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = CeleryApp("alvorvia")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@setup_logging.connect(weak=False)
def _keep_django_logging(**_: object) -> None:
    """Ter um ouvinte aqui impede o Celery de trocar os logs JSON do Django pelo formato dele.

    Sem isso, os logs do worker saem em texto, sem a máscara de dados pessoais, e os alarmes não os leem.
    """


@worker_process_init.connect(weak=False)
def _start_telemetry(**_: object) -> None:
    from apps.core import telemetry

    telemetry.configure()
