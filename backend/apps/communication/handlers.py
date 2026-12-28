"""Notificações geradas por eventos de outros módulos."""

from __future__ import annotations

import uuid
from datetime import date

from django.utils import timezone

from apps.access.interfaces import users_with_roles
from apps.communication.models import Category
from apps.communication.services import Notice, notify
from apps.core.events import on_event
from apps.core.models import OutboxEvent
from apps.people.interfaces import legal_portal_user_ids, person_user_id, portal_user_ids, student_info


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


def _academic_notice(event: OutboxEvent, title: str, body: str, push: str) -> None:
    notify(
        portal_user_ids(uuid.UUID(event.payload["student_id"]), timezone.localdate()),
        Notice(
            category=Category.GRADES,
            source_type=event.event_type,
            source_id=event.id,
            title=title,
            body=body,
            push_body=push,
            url="/portal/academico",
        ),
    )


@on_event("ReportCardAvailable")
def report_card_available(event: OutboxEvent) -> None:
    """Todas as disciplinas fecharam a etapa (HU-ACA-005)."""
    student = student_info(uuid.UUID(event.payload["student_id"]))
    if student is None:
        return
    stage = event.payload["stage_name"]
    _academic_notice(
        event,
        "Boletim disponível",
        f"O boletim de {student.name} ({stage}) está disponível.\n\nVeja e baixe o PDF no portal, em Acadêmico.",
        "Um boletim novo está disponível. Abra o ALVORVIA para ver.",
    )


@on_event("FinalResultPublished")
def final_result_published(event: OutboxEvent) -> None:
    """A mensagem não traz a situação do aluno: ela só aparece no portal."""
    student = student_info(uuid.UUID(event.payload["student_id"]))
    if student is None:
        return
    verb = "foi corrigido" if event.payload["is_correction"] else "foi publicado"
    _academic_notice(
        event,
        "Resultado final",
        f"O resultado final de {student.name} {verb}.\n\nVeja no portal, em Acadêmico.",
        f"Um resultado final {verb}. Abra o ALVORVIA para ver.",
    )


@on_event("PaymentReceived")
def payment_received(event: OutboxEvent) -> None:
    """Confirma o pagamento só a quem paga, e só se ele acompanha o aluno no portal (HU-FIN-003)."""
    student_id = uuid.UUID(event.payload["student_id"])
    payer = person_user_id(uuid.UUID(event.payload["payer_person_id"]))
    student = student_info(student_id)
    if student is None or payer is None or payer not in portal_user_ids(student_id, timezone.localdate()):
        return
    sequence = event.payload["sequence"]
    what = f"da parcela {sequence}" if sequence else "de um saldo anterior"
    notify(
        {payer},
        Notice(
            category=Category.PAYMENTS,
            source_type=event.event_type,
            source_id=event.id,
            title="Pagamento confirmado",
            body=(f"Recebemos o pagamento {what} de {student.name}.\n\nVeja os detalhes no portal, em Financeiro."),
            push_body="Um pagamento foi confirmado. Abra o ALVORVIA para ver.",
            url="/portal/financeiro",
        ),
    )


_EXAM_TEXTS = {
    "published": ("Provas marcadas", "A escola marcou provas para", "Há provas novas no calendário."),
    "changed": ("Prova alterada", "A escola alterou a prova de", "Uma prova do calendário mudou."),
    "removed": (
        "Prova retirada do calendário",
        "A escola retirou do calendário a prova de",
        "Uma prova saiu do calendário.",
    ),
}


@on_event("ExamCalendarChanged")
def exam_calendar_changed(event: OutboxEvent) -> None:
    """Avisa o aluno e os responsáveis: uma mensagem por aluno, com todas as provas da operação (HU-ACA-007)."""
    student = student_info(uuid.UUID(event.payload["student_id"]))
    if student is None:
        return
    title, intro, push = _EXAM_TEXTS[event.payload["kind"]]
    lines = []
    for exam in event.payload["exams"]:
        hour = f", às {exam['start_time']}" if exam["start_time"] else ""
        lines.append(f"- {exam['subject_name']}: {exam['name']}, {date.fromisoformat(exam['date']):%d/%m/%Y}{hour}")
    notify(
        portal_user_ids(student.id, timezone.localdate()),
        Notice(
            category=Category.EXAMS,
            source_type=event.event_type,
            source_id=event.id,
            title=title,
            body=f"{intro} {student.name}:\n\n" + "\n".join(lines) + "\n\nVeja o calendário no portal, em Acadêmico.",
            push_body=f"{push} Abra o ALVORVIA para ver.",
            url="/portal/academico",
        ),
    )


@on_event("DataSubjectRequestOpened")
def data_subject_request_opened(event: OutboxEvent) -> None:
    """Avisa o Encarregado; sem ninguém nesse perfil, o Administrador (HU-POR-004)."""
    today = timezone.localdate()
    staff = users_with_roles(["dpo"], [], today) or users_with_roles(["admin"], [], today)
    protocol, due = event.payload["protocol"], date.fromisoformat(event.payload["due_date"])
    notify(
        staff,
        Notice(
            category=Category.PRIVACY,
            source_type=event.event_type,
            source_id=event.id,
            title=f"Novo pedido de titular: {protocol}",
            body=(
                f"Um titular fez um pedido sobre os próprios dados. Protocolo {protocol}, responder até "
                f"{due:%d/%m/%Y}.\n\nVeja em Acesso e segurança > Privacidade."
            ),
            push_body="Um titular fez um pedido sobre os dados dele. Abra o ALVORVIA para ver.",
            url="/app/privacidade",
        ),
    )


@on_event("PersonChangeReviewed")
def person_change_reviewed(event: OutboxEvent) -> None:
    """Avisa quem pediu a alteração cadastral, sem dizer de quem nem quais dados (HU-POR-003)."""
    approved = event.payload["approved"]
    body = (
        "A escola aprovou a alteração cadastral que você pediu. Os dados já estão atualizados."
        if approved
        else "A escola não aprovou a alteração cadastral que você pediu. O motivo está no portal."
    )
    notify(
        {uuid.UUID(event.payload["requester_user_id"])},
        Notice(
            category=Category.PRIVACY,
            source_type=event.event_type,
            source_id=event.id,
            title="Alteração cadastral aprovada" if approved else "Alteração cadastral não aprovada",
            body=f"{body}\n\nVeja no portal, em Mais > Meus dados.",
            push_body="A escola respondeu ao seu pedido de alteração. Abra o ALVORVIA para ver.",
            url="/portal/dados",
        ),
    )


@on_event("DataSubjectRequestClosed")
def data_subject_request_closed(event: OutboxEvent) -> None:
    """A mensagem não traz o conteúdo da resposta: ele só aparece no portal."""
    protocol = event.payload["protocol"]
    notify(
        {uuid.UUID(event.payload["requester_user_id"])},
        Notice(
            category=Category.PRIVACY,
            source_type=event.event_type,
            source_id=event.id,
            title="Seu pedido foi respondido",
            body=f"A escola respondeu ao pedido {protocol}.\n\nVeja a resposta no portal, em Mais > Privacidade.",
            push_body="A escola respondeu ao seu pedido. Abra o ALVORVIA para ver.",
            url="/portal/privacidade",
        ),
    )


def _occurrence_notice(event: OutboxEvent, title: str, text: str) -> None:
    """Só para quem responde pelo aluno. O teor fica no portal, nunca na mensagem (ADR-0054)."""
    student = student_info(uuid.UUID(event.payload["student_id"]))
    if student is None:
        return
    notify(
        legal_portal_user_ids(student.id, timezone.localdate()),
        Notice(
            category=Category.OCCURRENCES,
            source_type=event.event_type,
            source_id=event.id,
            title=title,
            body=text.format(name=student.name),
            push_body="A escola tem um recado sobre a vida escolar. Abra o ALVORVIA para ver.",
            url="/portal/ocorrencias",
        ),
    )


@on_event("OccurrencePublished")
def occurrence_published(event: OutboxEvent) -> None:
    """Ocorrência comunicada à família (RF-EAD-002)."""
    hint = " e confirme que está ciente" if event.payload["requires_acknowledgement"] else ""
    _occurrence_notice(
        event,
        "Registro da escola",
        f"A escola fez um registro sobre a vida escolar de {{name}}.\n\nLeia no portal, em Ocorrências{hint}.",
    )


@on_event("OccurrenceCancelled")
def occurrence_cancelled(event: OutboxEvent) -> None:
    _occurrence_notice(
        event,
        "Registro da escola cancelado",
        "A escola cancelou um registro sobre a vida escolar de {name}.\n\nVeja no portal, em Ocorrências.",
    )
