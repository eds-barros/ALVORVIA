"""Registro de parâmetros da instituição (RF-NUC-006, HU-NUC-004).

As definições (tipo, padrão, limites e escopos) ficam no código, versionadas e testadas; o banco
guarda apenas os valores sobrescritos (``ParameterValue``). Precedência: unidade → instituição →
padrão. Valores legais são sugestões marcadas **A VALIDAR** e ajustáveis pela instituição.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from apps.core.exceptions import DomainError, NotFoundError

INT = "int"
DECIMAL = "decimal"
BOOL = "bool"
STR = "str"


@dataclass(frozen=True, slots=True)
class ParameterDef:
    """Definição de um parâmetro tipado."""

    code: str
    label: str
    help_text: str
    type: str
    default: Any
    group: str
    nullable: bool = False
    min_value: Decimal | int | None = None
    max_value: Decimal | int | None = None
    unit_scope: bool = True
    pending_validation: str = ""
    pattern: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def clean(self, raw: Any) -> Any:
        """Valida e normaliza um valor; levanta ``DomainError`` (``invalid_parameter_value``)."""
        if raw is None:
            if self.nullable:
                return None
            raise _invalid(self, "Valor obrigatório.")
        value = _coerce(self, raw)
        if self.type in (INT, DECIMAL):
            number = Decimal(str(value))
            if self.min_value is not None and number < Decimal(str(self.min_value)):
                raise _invalid(self, f"Valor mínimo: {self.min_value}.")
            if self.max_value is not None and number > Decimal(str(self.max_value)):
                raise _invalid(self, f"Valor máximo: {self.max_value}.")
        if self.type == STR and self.pattern and not re.fullmatch(self.pattern, value):
            raise _invalid(self, "Formato inválido.")
        validator = self.extra.get("validator")
        if validator is not None:
            validator(self, value)
        return value

    def to_json(self, value: Any) -> Any:
        """Representação persistida em JSON (decimais como texto, sem perda de precisão)."""
        if value is None:
            return None
        return str(value) if self.type == DECIMAL else value

    def from_json(self, stored: Any) -> Any:
        if stored is None:
            return None
        return Decimal(str(stored)) if self.type == DECIMAL else stored


def _invalid(definition: ParameterDef, message: str) -> DomainError:
    return DomainError(message, code="invalid_parameter_value", errors={"value": [message], "code": definition.code})


def _coerce(definition: ParameterDef, raw: Any) -> Any:
    kind = definition.type
    if kind == BOOL:
        if isinstance(raw, bool):
            return raw
        raise _invalid(definition, "Informe verdadeiro ou falso.")
    if kind == INT:
        if isinstance(raw, bool) or not isinstance(raw, int | str):
            raise _invalid(definition, "Informe um número inteiro.")
        try:
            return int(raw)
        except ValueError:
            raise _invalid(definition, "Informe um número inteiro.") from None
    if kind == DECIMAL:
        if isinstance(raw, bool) or not isinstance(raw, int | float | str | Decimal):
            raise _invalid(definition, "Informe um número.")
        try:
            number = Decimal(str(raw))
        except InvalidOperation:
            raise _invalid(definition, "Informe um número.") from None
        if not number.is_finite():
            raise _invalid(definition, "Informe um número.")
        return number
    if not isinstance(raw, str):
        raise _invalid(definition, "Informe um texto.")
    return raw.strip()


_MASK_FIELD = re.compile(r"\{([a-z_]+)(?::[^{}]*)?\}")
_MASK_FIELDS = {"year", "unit_code", "seq"}


def _validate_mask(definition: ParameterDef, value: str) -> None:
    """A máscara de RA precisa conter ``{seq...}`` e só aceita ``year``, ``unit_code`` e ``seq``."""
    names = set(_MASK_FIELD.findall(value))
    if "seq" not in names or not names <= _MASK_FIELDS:
        raise _invalid(definition, "Use {year}, {unit_code} e obrigatoriamente {seq} (ex.: {seq:05d}).")
    try:
        value.format(year=2027, unit_code="U1", seq=1)
    except (ValueError, KeyError, IndexError):
        raise _invalid(definition, "Máscara inválida.") from None


BRAND_COLOR = "appearance.brand_color"

REGISTRY: tuple[ParameterDef, ...] = (
    ParameterDef(
        BRAND_COLOR,
        "Cor da escola",
        "Cor do cabeçalho, do menu e dos botões, no formato #rrggbb. Vazio usa a cor do ALVORVIA (HU-PLT-004).",
        STR,
        None,
        group="appearance",
        nullable=True,
        unit_scope=False,
        pattern=r"#[0-9a-fA-F]{6}",
    ),
    ParameterDef(
        "academic.min_attendance_pct",
        "Frequência mínima para aprovação (%)",
        "Percentual mínimo de presença sobre o total de horas letivas.",
        DECIMAL,
        Decimal("75"),
        group="academic",
        min_value=0,
        max_value=100,
        pending_validation="LDB, art. 24, VI (educação básica). Superior conforme regimento — A VALIDAR.",
    ),
    ParameterDef(
        "academic.attendance_first_alert_pct",
        "Primeiro alerta de faltas (% do limite)",
        "Avisa a Direção e a família quando as faltas chegam a este percentual do máximo permitido (RN-ACA-009).",
        INT,
        50,
        group="academic",
        min_value=1,
        max_value=100,
        pending_validation="Percentual sugerido — A VALIDAR com a Coordenação.",
    ),
    ParameterDef(
        "academic.attendance_second_alert_pct",
        "Segundo alerta de faltas (% do limite)",
        "Repete o aviso quando as faltas chegam a este percentual do máximo permitido (RN-ACA-009).",
        INT,
        80,
        group="academic",
        min_value=1,
        max_value=100,
        pending_validation="Percentual sugerido — A VALIDAR com a Coordenação.",
    ),
    ParameterDef(
        "academic.council_overrides_attendance",
        "Conselho pode aprovar quem reprovou por frequência",
        "Desligado, o conselho de classe só delibera sobre reprovação por nota (RN-ACA-004).",
        BOOL,
        False,
        group="academic",
        pending_validation="Depende do regimento e do sistema de ensino — A VALIDAR (AV-02).",
    ),
    ParameterDef(
        "calendar.basic_min_school_days",
        "Mínimo de dias letivos — educação básica",
        "Dias letivos anuais exigidos; abaixo disso o calendário mostra alerta (RN-NUC-003).",
        INT,
        200,
        group="calendar",
        min_value=1,
        max_value=366,
        pending_validation="AV-02 (LDB, art. 24, I).",
    ),
    ParameterDef(
        "calendar.basic_min_hours",
        "Carga horária anual mínima — educação básica (horas)",
        "Horas letivas anuais exigidas (RN-NUC-003).",
        INT,
        800,
        group="calendar",
        min_value=1,
        max_value=5000,
        pending_validation="AV-02 (LDB, art. 24, I; Ensino Médio sujeito a ampliação).",
    ),
    ParameterDef(
        "calendar.basic_daily_hours",
        "Horas letivas por dia — educação básica",
        "Usado para estimar a carga horária prevista a partir dos dias letivos (RF-NUC-005).",
        DECIMAL,
        Decimal("4"),
        group="calendar",
        min_value=Decimal("0.5"),
        max_value=24,
        pending_validation="AV-02.",
    ),
    ParameterDef(
        "calendar.higher_min_school_days",
        "Mínimo de dias letivos por período — educação superior",
        "Deixe vazio para não exibir alerta.",
        INT,
        None,
        group="calendar",
        nullable=True,
        min_value=1,
        max_value=366,
        pending_validation="AV-02.",
    ),
    ParameterDef(
        "calendar.higher_daily_hours",
        "Horas letivas por dia — educação superior",
        "Usado para estimar a carga horária prevista a partir dos dias letivos (RF-NUC-005).",
        DECIMAL,
        Decimal("4"),
        group="calendar",
        min_value=Decimal("0.5"),
        max_value=24,
        pending_validation="AV-02.",
    ),
    ParameterDef(
        "registration.number_mask",
        "Máscara do número de matrícula (RA)",
        "Campos: {year}, {unit_code} e {seq} (ex.: {year}{unit_code}{seq:05d}).",
        STR,
        "{year}{unit_code}{seq:05d}",
        group="registration",
        extra={"validator": _validate_mask},
    ),
    ParameterDef(
        "enrollment.require_documents",
        "Exigir documentos conferidos para efetivar a matrícula",
        "A matrícula só é efetivada com os documentos exigidos conferidos ou dispensados (RN-MAT-006).",
        BOOL,
        True,
        group="enrollment",
    ),
    ParameterDef(
        "enrollment.require_contract",
        "Exigir contrato assinado para efetivar a matrícula",
        "A matrícula só é efetivada com contrato assinado eletronicamente ou em papel (RN-MAT-006).",
        BOOL,
        True,
        group="enrollment",
        pending_validation="AV-05 (nível de assinatura exigido).",
    ),
    ParameterDef(
        "enrollment.contract_sign_days",
        "Prazo para assinar o contrato (dias)",
        "Depois desse prazo, o contrato enviado para assinatura eletrônica expira.",
        INT,
        15,
        group="enrollment",
        min_value=1,
        max_value=90,
        pending_validation="Prazo sugerido — A VALIDAR com a Secretaria.",
    ),
    ParameterDef(
        "enrollment.online_pre_enrollment",
        "Receber pré-matrículas pela internet",
        "Abre a página pública de pré-matrícula para as turmas abertas da unidade (RF-MAT-004).",
        BOOL,
        False,
        group="enrollment",
        pending_validation="AV-01 (texto de privacidade e base legal da coleta).",
    ),
    ParameterDef(
        "enrollment.block_re_enrollment_with_debt",
        "Bloquear a rematrícula online com débito vencido",
        "Vale para o aluno com parcela vencida em aberto. Exige o módulo Financeiro (RN-MAT-003).",
        BOOL,
        False,
        group="enrollment",
        pending_validation="AV-08 (Lei 9.870/1999, art. 5º).",
    ),
    ParameterDef(
        "finance.discount_approval_limit_pct",
        "Desconto sem aprovação da Direção (%)",
        "Quando os descontos de uma matrícula somam mais do que isto, a Direção precisa aprovar (RN-FIN-003).",
        DECIMAL,
        Decimal("20"),
        group="finance",
        min_value=0,
        max_value=100,
        pending_validation="Limite sugerido — A VALIDAR com a Direção.",
    ),
    ParameterDef(
        "finance.payable_approval_limit",
        "Conta a pagar sem aprovação da Direção (R$)",
        "Quando o total de um lançamento passa deste valor, a Direção precisa aprovar antes do pagamento. "
        "Use 0 para exigir aprovação em todos.",
        DECIMAL,
        Decimal("1000"),
        group="finance",
        min_value=0,
        max_value=9999999,
        pending_validation="Limite sugerido — A VALIDAR com a Direção.",
    ),
    ParameterDef(
        "finance.charge_lead_days",
        "Antecedência da emissão de boleto e PIX (dias)",
        "Com o gateway configurado, a cobrança é emitida sozinha estes dias antes do vencimento (RF-FIN-004).",
        INT,
        10,
        group="finance",
        min_value=0,
        max_value=60,
        pending_validation="Prazo sugerido — A VALIDAR com o Financeiro.",
    ),
    ParameterDef(
        "finance.dunning_start_hour",
        "Lembretes de pagamento a partir das (hora)",
        "A régua de cobrança e os lembretes manuais só saem a partir desta hora (RN-FIN-009).",
        INT,
        9,
        group="finance",
        min_value=0,
        max_value=22,
        pending_validation="Horário sugerido — A VALIDAR com o Jurídico (CDC, art. 42).",
    ),
    ParameterDef(
        "finance.dunning_end_hour",
        "Lembretes de pagamento até as (hora)",
        "Depois desta hora, o lembrete espera o dia seguinte (RN-FIN-009).",
        INT,
        18,
        group="finance",
        min_value=1,
        max_value=23,
        pending_validation="Horário sugerido — A VALIDAR com o Jurídico (CDC, art. 42).",
    ),
    ParameterDef(
        "finance.dunning_weekdays_only",
        "Lembretes de pagamento só de segunda a sexta",
        "O aviso que cairia no fim de semana sai antes; o de atraso, na segunda-feira (RN-FIN-009).",
        BOOL,
        True,
        group="finance",
        pending_validation="Regra sugerida — A VALIDAR com o Jurídico (CDC, art. 42).",
    ),
    ParameterDef(
        "pedagogical.acknowledgement_days",
        "Prazo para a ciência de ocorrências (dias)",
        "Passado o prazo, o Início avisa a Direção e a Orientação para procurarem a família.",
        INT,
        3,
        group="academic",
        unit_scope=False,
        min_value=1,
        max_value=60,
        pending_validation="Prazo sugerido — A VALIDAR com a Direção e o regimento.",
    ),
    ParameterDef(
        "privacy.request_days",
        "Prazo para responder pedidos de titulares (dias)",
        "Conta da abertura do pedido e aparece para o titular no portal (RN-LGPD-007).",
        INT,
        15,
        group="privacy",
        unit_scope=False,
        min_value=1,
        max_value=60,
        pending_validation="AV-01 (LGPD, art. 19: prazo por tipo de pedido, com o Encarregado).",
    ),
    ParameterDef(
        "privacy.report_days",
        "Relatório do titular disponível por (dias)",
        "Depois desse prazo, contado da resposta, os arquivos com os dados do titular são eliminados.",
        INT,
        15,
        group="privacy",
        unit_scope=False,
        min_value=1,
        max_value=90,
        pending_validation="AV-09 (prazo sugerido, com o Encarregado).",
    ),
)

_BY_CODE = {d.code: d for d in REGISTRY}
if len(_BY_CODE) != len(REGISTRY):  # pragma: no cover (proteção de manutenção)
    raise RuntimeError("Código de parâmetro duplicado no registro.")


def get_definition(code: str) -> ParameterDef:
    """Definição pelo código; ``DomainError`` (``parameter_not_found``) se não existir."""
    definition = _BY_CODE.get(code)
    if definition is None:
        raise NotFoundError("Parâmetro inexistente.", code="parameter_not_found")
    return definition
