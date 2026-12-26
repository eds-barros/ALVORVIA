"""Conteúdo das planilhas importadas que se refere ao titular (ADR-0044)."""

from __future__ import annotations

from django.db.models import Q

from apps.core.personal_data import DataSubject, Erased, PersonalDataSource
from apps.imports.models import ImportRow


class ImportsData(PersonalDataSource):
    name = "imports"
    order = 70

    def erase(self, subject: DataSubject, reason: str) -> Erased:
        person = str(subject.person_id)
        rows = ImportRow.objects.filter(
            Q(result__person_id=person) | Q(result__guardians__contains=[{"person_id": person}])
        )
        updated = rows.exclude(raw={}, normalized={}).update(raw={}, normalized={})
        return Erased(["Linhas das planilhas de importação"] if updated else [])
