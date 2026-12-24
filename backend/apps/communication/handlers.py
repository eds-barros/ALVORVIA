"""Notificações geradas por eventos de outros módulos."""

from __future__ import annotations

import uuid

from django.utils import timezone

from apps.access.interfaces import users_with_roles
from apps.communication.models import Category
from apps.communication.services import Notice, notify
from apps.core.events import on_event
from apps.core.models import OutboxEvent
from apps.people.interfaces import portal_user_ids, student_info


@on_event("AttendanceThresholdReached")
def attendance_threshold_reached(event: OutboxEvent) -> None:
    """Alerta de faltas à Direção da unidade e a quem acompanha o aluno no portal (HU-ACA-006).

    O push não traz o nome do aluno, porque aparece com a tela bloqueada.
    """
    student = student_info(uuid.UUID(event.payload["student_id"]))
    if student is None:
        return
    today = timezone.localdate()
    pct = event.payload["threshold_pct"]
    family = portal_user_ids(student.id, today)
    staff = users_with_roles(["director"], [uuid.UUID(event.payload["unit_id"])], today) - family
    push = "Um aluno se aproxima do limite de faltas. Abra o ALVORVIA para ver."
    text = f"As faltas de {student.name} chegaram a {pct}% do máximo permitido no período letivo."
    for users, url, hint in (
        (family, "/portal/academico", "Veja os detalhes no portal e procure a escola se tiver dúvidas."),
        (staff, "/app/academico/alertas", "Veja a lista completa em Acadêmico > Alertas de faltas."),
    ):
        notify(
            users,
            Notice(
                category=Category.ATTENDANCE,
                source_type=event.event_type,
                source_id=event.id,
                title="Alerta de frequência",
                body=f"{text}\n\n{hint}",
                push_body=push,
                url=url,
            ),
        )


@on_event("StageGradesChanged")
def stage_grades_changed(event: OutboxEvent) -> None:
    """Resultado de etapa fechada foi corrigido: avisa o aluno e os responsáveis (RN-ACA-007)."""
    student = student_info(uuid.UUID(event.payload["student_id"]))
    if student is None:
        return
    subject, stage = event.payload["subject_name"], event.payload["stage_name"]
    notify(
        portal_user_ids(student.id, timezone.localdate()),
        Notice(
            category=Category.GRADES,
            source_type=event.event_type,
            source_id=event.id,
            title="Resultado corrigido",
            body=(
                f"O resultado de {student.name} em {subject} ({stage}) foi corrigido pela escola.\n\n"
                "Se tiver dúvidas, procure a Coordenação."
            ),
            push_body="A escola corrigiu um resultado já fechado. Abra o ALVORVIA para ver.",
            url="/portal/academico",
        ),
    )
