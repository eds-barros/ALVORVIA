"""O que o próprio módulo guarda sobre o titular (ADR-0044)."""

from __future__ import annotations

from django.utils import timezone

from apps.core.personal_data import DataSubject, Erased, PersonalDataSource, Section, table
from apps.privacy.models import Consent, DataSubjectRequest
from apps.privacy.services import RUNNING, purge_files


class PrivacyData(PersonalDataSource):
    name = "privacy"
    order = 80

    def collect(self, subject: DataSubject) -> list[Section]:
        consents = Consent.objects.filter(subject_person_id=subject.person_id).select_related("term")
        requests = DataSubjectRequest.objects.filter(subject_person_id=subject.person_id)
        return [
            table(
                "Consentimentos", ["Finalidade", "Versão", "Aceito em", "Revogado em"],
                [(c.term.purpose, c.term.version, c.granted_at, c.revoked_at) for c in consents.order_by("granted_at")],
            ),
            table(
                "Pedidos sobre os seus dados", ["Protocolo", "Tipo", "Aberto em", "Situação"],
                [
                    (r.protocol, r.get_kind_display(), r.created_at, r.get_status_display())
                    for r in requests.order_by("created_at")
                ],
            ),
        ]  # fmt: skip

    def blockers(self, subject: DataSubject) -> list[str]:
        """Um relatório ainda não entregue ficaria sem os dados."""
        others = DataSubjectRequest.objects.filter(subject_person_id=subject.person_id, status__in=RUNNING)
        return ["open_privacy_request"] if others.exclude(kind=DataSubjectRequest.Kind.ERASURE).exists() else []

    def erase(self, subject: DataSubject, reason: str) -> Erased:
        now = timezone.now()
        Consent.objects.filter(subject_person_id=subject.person_id, revoked_at__isnull=True).update(
            revoked_at=now, revoke_reason="Eliminação dos dados", updated_at=now
        )
        for item in DataSubjectRequest.objects.filter(subject_person_id=subject.person_id):
            purge_files(item)
        DataSubjectRequest.objects.filter(subject_person_id=subject.person_id).update(details="", updated_at=now)
        return Erased(
            ["Relatórios gerados e textos dos pedidos anteriores"],
            ["Protocolos dos pedidos e registro dos consentimentos (prova do atendimento)", "Trilha de auditoria"],
        )
