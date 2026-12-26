"""Dados pessoais das comunicações (ADR-0044). A chave é o usuário, não a pessoa."""

from __future__ import annotations

from apps.communication.models import (
    AnnouncementRecipient,
    Category,
    EmailDelivery,
    NotificationPreference,
    PushDelivery,
    PushSubscription,
)
from apps.core.personal_data import DataSubject, Erased, PersonalDataSource, Section, table


class CommunicationData(PersonalDataSource):
    name = "communication"
    order = 60

    def collect(self, subject: DataSubject) -> list[Section]:
        if subject.user_id is None:
            return []
        mine = {"user_id": subject.user_id}
        received = AnnouncementRecipient.objects.filter(**mine).select_related("announcement")
        return [
            table(
                "Comunicados recebidos", ["Título", "Recebido em", "Lido em", "Confirmado em"],
                [
                    (r.announcement.title, r.delivered_at, r.read_at, r.acknowledged_at)
                    for r in received.order_by("delivered_at")
                ],
            ),
            table(
                "E-mails enviados pelo sistema", ["Data", "Assunto", "Situação"],
                [
                    (m.created_at, m.subject, m.get_status_display())
                    for m in EmailDelivery.objects.filter(**mine).order_by("created_at")
                ],
            ),
            table(
                "Aparelhos com notificação", ["Ativado em", "Navegador"],
                [(x.created_at, x.user_agent) for x in PushSubscription.objects.filter(**mine).order_by("created_at")],
            ),
            table(
                "Preferências de notificação", ["Categoria", "Canal", "Ativo"],
                [
                    (x.get_category_display(), x.get_channel_display(), x.enabled)
                    for x in NotificationPreference.objects.filter(**mine).order_by("category", "channel")
                ],
            ),
        ]  # fmt: skip

    def erase(self, subject: DataSubject, reason: str) -> Erased:
        if subject.user_id is None:
            return Erased()
        mine = {"user_id": subject.user_id}
        PushSubscription.objects.filter(**mine).delete()
        NotificationPreference.objects.filter(**mine).delete()
        # As mensagens sobre o próprio pedido ficam até o acesso ser encerrado.
        for model in (EmailDelivery, PushDelivery):
            model.objects.filter(**mine).exclude(category=Category.PRIVACY).delete()
        return Erased(["Mensagens enviadas, aparelhos e preferências de notificação"])
