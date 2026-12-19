"""Testes unitários da auditoria (sem banco)."""

from __future__ import annotations

from datetime import date
from typing import ClassVar

from django.db import models
from django.test.utils import isolate_apps

from apps.audit.partitions import _add_months, partition_name
from apps.audit.services import MASK, compute_changes
from apps.core.data_classification import DataClass
from apps.core.models import BaseModel


@isolate_apps("apps.audit")
def test_compute_changes_masks_restricted_and_sensitive_fields() -> None:
    class Patient(BaseModel):
        display_name = models.CharField(max_length=50)
        cpf_hmac = models.CharField(max_length=64, null=True)
        diagnosis = models.TextField()
        locale = models.CharField(max_length=10)

        PERSONAL_DATA: ClassVar[dict[str, DataClass]] = {
            "display_name": DataClass.PERSONAL,
            "cpf_hmac": DataClass.RESTRICTED,
            "diagnosis": DataClass.SENSITIVE,
            "locale": DataClass.NON_PERSONAL,
        }

        class Meta:
            app_label = "audit"

    changes = compute_changes(
        Patient,
        {"display_name": "Maria", "cpf_hmac": None, "diagnosis": "A", "locale": "pt-BR"},
        {"display_name": "Maria S.", "cpf_hmac": "abc", "diagnosis": "B", "locale": "pt-BR"},
    )
    assert changes["display_name"] == {"from": "Maria", "to": "Maria S."}
    assert changes["cpf_hmac"] == {"from": None, "to": MASK}
    assert changes["diagnosis"] == {"from": MASK, "to": MASK}
    assert "locale" not in changes


def test_partition_naming_and_month_arithmetic() -> None:
    assert partition_name(date(2027, 3, 1)) == "audit_entry_y2027m03"
    assert _add_months(date(2027, 11, 1), 3) == date(2028, 2, 1)
    assert _add_months(date(2027, 12, 1), 1) == date(2028, 1, 1)
