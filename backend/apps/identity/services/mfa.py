"""Segundo fator TOTP (RFC 6238) e códigos de recuperação (RF-IAM-002)."""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass

import pyotp
import segno
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.interfaces import AuditAction, record
from apps.core.crypto import pii_hmac
from apps.core.exceptions import ConflictError, DomainError
from apps.identity.models import RecoveryCode, TotpDevice, User

ISSUER = "ALVORVIA"
STEP_SECONDS = 30
VALID_WINDOW = 1  # aceita o passo anterior e o seguinte (tolerância de relógio)
TOTP_DIGITS = 6
RECOVERY_LENGTH = 10
_RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sem caracteres ambíguos


@dataclass(frozen=True, slots=True)
class TotpSetup:
    """Dados para cadastrar o TOTP no aplicativo autenticador."""

    secret: str
    otpauth_uri: str
    qr_svg: str


def _normalize_recovery(code: str) -> str:
    return code.replace("-", "").replace(" ", "").upper()


def _new_recovery_code() -> str:
    raw = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(RECOVERY_LENGTH))
    return f"{raw[:5]}-{raw[5:]}"


@transaction.atomic
def start_setup(user: User) -> TotpSetup:
    """Gera (ou substitui) um segredo pendente de confirmação."""
    device = TotpDevice.objects.select_for_update().filter(user=user).first()
    if device and device.confirmed_at:
        raise ConflictError("O MFA já está ativo para esta conta.", code="mfa_already_enabled")
    secret = pyotp.random_base32()
    if device is None:
        TotpDevice.objects.create(user=user, encrypted_secret=secret)
    else:
        device.encrypted_secret = secret
        device.last_used_step = None
        device.save(update_fields=["encrypted_secret", "last_used_step", "updated_at"])
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=ISSUER)
    svg = segno.make(uri, error="m").svg_inline(scale=4, dark="#111827", light="#ffffff")
    return TotpSetup(secret=secret, otpauth_uri=uri, qr_svg=svg)


def _matching_step(secret: str, code: str, last_used_step: int | None) -> int | None:
    if not (len(code) == TOTP_DIGITS and code.isdigit()):
        return None
    totp = pyotp.TOTP(secret)
    current = int(time.time()) // STEP_SECONDS
    for step in range(current - VALID_WINDOW, current + VALID_WINDOW + 1):
        if last_used_step is not None and step <= last_used_step:
            continue  # antirreplay: o mesmo código (ou anterior) não é aceito de novo
        if secrets.compare_digest(totp.at(step * STEP_SECONDS), code):
            return step
    return None


@transaction.atomic
def confirm_setup(user: User, code: str) -> list[str]:
    """Confirma o TOTP com um código válido e devolve os códigos de recuperação (exibidos uma vez)."""
    device = TotpDevice.objects.select_for_update().filter(user=user).first()
    if device is None or device.confirmed_at:
        raise DomainError("Nenhuma ativação de MFA pendente.", code="mfa_setup_not_started")
    step = _matching_step(device.encrypted_secret, code.strip(), device.last_used_step)
    if step is None:
        raise DomainError("Código inválido.", code="mfa_invalid_code")  # a view audita a falha
    device.confirmed_at = timezone.now()
    device.last_used_step = step
    device.save(update_fields=["confirmed_at", "last_used_step", "updated_at"])
    codes = _regenerate_recovery_codes(user)
    record(AuditAction.MFA, entity_type="identity.User", entity_id=user.id, reason="enabled")
    return codes


def _regenerate_recovery_codes(user: User) -> list[str]:
    RecoveryCode.objects.filter(user=user).delete()
    codes = [_new_recovery_code() for _ in range(settings.IAM_RECOVERY_CODES)]
    RecoveryCode.objects.bulk_create(
        [RecoveryCode(user=user, code_hash=pii_hmac(f"recovery:{_normalize_recovery(c)}")) for c in codes]
    )
    return codes


@transaction.atomic
def verify(user: User, code: str) -> str | None:
    """Verifica um código TOTP ou de recuperação. Retorna o método (``otp``/``rec``) ou ``None``."""
    device = TotpDevice.objects.select_for_update().filter(user=user, confirmed_at__isnull=False).first()
    if device is None:
        return None
    cleaned = code.strip()
    step = _matching_step(device.encrypted_secret, cleaned, device.last_used_step)
    if step is not None:
        device.last_used_step = step
        device.save(update_fields=["last_used_step", "updated_at"])
        return "otp"
    normalized = _normalize_recovery(cleaned)
    if len(normalized) == RECOVERY_LENGTH:
        recovery = (
            RecoveryCode.objects.select_for_update()
            .filter(user=user, used_at__isnull=True, code_hash=pii_hmac(f"recovery:{normalized}"))
            .first()
        )
        if recovery is not None:
            recovery.used_at = timezone.now()
            recovery.save(update_fields=["used_at", "updated_at"])
            record(AuditAction.MFA, entity_type="identity.User", entity_id=user.id, reason="recovery_code_used")
            return "rec"
    return None


def remaining_recovery_codes(user: User) -> int:
    """Quantidade de códigos de recuperação ainda não usados."""
    return RecoveryCode.objects.filter(user=user, used_at__isnull=True).count()
