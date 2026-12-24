"""Modelo de contrato: campos ``{{campo}}``, preenchimento e PDF (RF-MAT-006, ADR-0033).

O texto é da instituição; o sistema não traz cláusulas prontas. Linhas iniciadas por ``# `` viram
título de cláusula e linhas em branco separam parágrafos.
"""

from __future__ import annotations

import re
from html import escape
from io import BytesIO

from apps.core.exceptions import DomainError

FIELDS: dict[str, str] = {
    "instituicao_razao_social": "Razão social da instituição",
    "instituicao_cnpj": "CNPJ da unidade ou da instituição",
    "unidade_nome": "Nome da unidade",
    "aluno_nome": "Nome civil do aluno",
    "aluno_ra": "RA do aluno",
    "aluno_nascimento": "Data de nascimento do aluno",
    "responsavel_nome": "Nome civil do responsável financeiro",
    "responsavel_cpf": "CPF do responsável financeiro",
    "responsavel_email": "E-mail do responsável financeiro",
    "responsavel_telefone": "Telefone do responsável financeiro",
    "responsavel_endereco": "Endereço do responsável financeiro",
    "curso": "Curso",
    "serie": "Série ou ano",
    "turma": "Turma",
    "periodo": "Período letivo",
    "data": "Data de geração do contrato",
}
_FIELD = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
PDF_ENCODING = "cp1252"  # fontes padrão do PDF


def template_fields(body: str) -> set[str]:
    return set(_FIELD.findall(body))


def validate_template(body: str) -> None:
    unknown = sorted(template_fields(body) - FIELDS.keys())
    leftovers = _FIELD.sub("", body)
    message = ""
    if unknown:
        message = "Campos desconhecidos: " + ", ".join(unknown) + "."
    elif "{{" in leftovers or "}}" in leftovers:
        message = "Há um campo com chaves incompletas."
    if message:
        raise DomainError(message, code="contract_template_invalid", errors={"body": [message]})


def fill(body: str, values: dict[str, str]) -> str:
    """Preenche o modelo; dado ausente no cadastro impede o contrato em vez de sair em branco."""
    missing = sorted(FIELDS[name] for name in template_fields(body) if not values.get(name, "").strip())
    if missing:
        raise DomainError(
            "Complete o cadastro antes de gerar o contrato. Falta: " + ", ".join(missing) + ".",
            code="contract_data_missing",
        )
    return _FIELD.sub(lambda m: values[m.group(1)], body)


def render_pdf(title: str, text: str, *, signer_name: str = "", footer: str = "") -> bytes:
    """PDF A4 do contrato. Com ``signer_name``, inclui a linha de assinatura em papel."""
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer

    try:
        f"{title}{text}{signer_name}".encode(PDF_ENCODING)
    except UnicodeEncodeError as exc:
        char = exc.object[exc.start]
        raise DomainError(
            f"O caractere “{char}” não pode ser impresso no documento.", code="contract_character_unsupported"
        ) from exc

    body = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=15, alignment=TA_JUSTIFY, spaceAfter=8)
    clause = ParagraphStyle("clause", parent=body, fontName="Helvetica-Bold", spaceBefore=8, spaceAfter=4)
    heading = ParagraphStyle("title", parent=clause, fontSize=14, leading=18, alignment=TA_CENTER, spaceAfter=16)
    centered = ParagraphStyle("centered", parent=body, alignment=TA_CENTER)

    story = [Paragraph(escape(title), heading)]
    for block in re.split(r"\n\s*\n|\n(?=# )|(?<=\n)(?=# )", text.replace("\r\n", "\n").strip()):
        lines = block.strip().split("\n")
        if lines and lines[0].startswith("# "):
            story.append(Paragraph(escape(lines.pop(0)[2:]), clause))
        if lines:
            story.append(Paragraph("<br/>".join(escape(line) for line in lines), body))
    if signer_name:
        story.append(KeepTogether([Spacer(1, 2 * cm), Paragraph("_" * 50 + "<br/>" + escape(signer_name), centered)]))

    def page(canvas: object, doc: object) -> None:
        canvas.setFont("Helvetica", 8)  # type: ignore[attr-defined]
        canvas.drawString(2.5 * cm, 1.3 * cm, footer)  # type: ignore[attr-defined]
        canvas.drawRightString(A4[0] - 2.5 * cm, 1.3 * cm, f"Página {doc.page}")  # type: ignore[attr-defined]

    buffer = BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=A4, title=title, author="ALVORVIA",
        leftMargin=2.5 * cm, rightMargin=2.5 * cm, topMargin=2.2 * cm, bottomMargin=2.2 * cm,
    ).build(story, onFirstPage=page, onLaterPages=page)  # fmt: skip
    return buffer.getvalue()
