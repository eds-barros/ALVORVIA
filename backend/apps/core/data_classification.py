"""Classificação de dados pessoais (docs/dados/classificacao-dados-pessoais.md)."""

from django.db import models


class DataClass(models.TextChoices):
    """Classe de um campo quanto à LGPD; orienta mascaramento, auditoria, logs e exportação."""

    NON_PERSONAL = "non_personal", "Não pessoal"
    PERSONAL = "personal", "Pessoal"
    RESTRICTED = "restricted", "Pessoal restrito"
    SENSITIVE = "sensitive", "Pessoal sensível"


#: Campos técnicos herdados de ``BaseModel``/``SoftDeleteModel``: sempre ``NON_PERSONAL`` e
#: dispensados de declaração explícita em ``PERSONAL_DATA``.
TECHNICAL_FIELDS: frozenset[str] = frozenset(
    {"id", "pk", "created_at", "updated_at", "created_by", "updated_by", "deleted_at", "deleted_by"}
)

#: Classes cujo valor nunca aparece em claro em trilhas de auditoria, logs ou eventos.
MASKED_CLASSES: frozenset[DataClass] = frozenset({DataClass.RESTRICTED, DataClass.SENSITIVE})
