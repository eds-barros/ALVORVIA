"""Homologação e demonstração em um único servidor, fora da AWS (ADR-0058). Somente dados fictícios.

Igual à produção, menos no que exige a AWS ou um provedor real: os arquivos ficam no disco do servidor, sem antivírus,
e os adaptadores falsos de assinatura e pagamento podem ser usados.
"""

import os

# ``production.py`` exige um bucket; aqui ele nunca é usado.
os.environ.setdefault("DOCUMENTS_BUCKET", "nao-usado")

from django.core.exceptions import ImproperlyConfigured

from .production import *

if ENVIRONMENT != "homologation":
    raise ImproperlyConfigured("Esta configuração só vale com ALVORVIA_ENVIRONMENT=homologation.")

DOCUMENTS_STORAGE = "local"
DOCUMENTS_SCAN_INLINE = True

SIGNATURE_ALLOW_FAKE = True
PAYMENT_ALLOW_FAKE = True
# Nenhuma variável de ambiente liga assinatura ou cobrança de verdade aqui.
SIGNATURE_ALLOW_PRODUCTION = False
PAYMENT_ALLOW_PRODUCTION = False
