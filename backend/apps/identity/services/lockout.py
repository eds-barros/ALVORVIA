"""Bloqueio temporário após falhas de autenticação (RN-IAM-002, RF-IAM-008).

Contadores no cache global (Redis), nunca no banco. A chave é o usuário quando ele existe e o
HMAC do identificador informado quando não existe, com o mesmo comportamento observável nos dois
casos (não revela se a conta existe).
"""

from __future__ import annotations

from django.conf import settings
from django.core.cache import caches

from apps.core.crypto import pii_hmac


def subject_key(user_id: object | None, login: str) -> str:
    """Identificador do contador: usuário existente ou HMAC do login informado."""
    return f"user:{user_id}" if user_id is not None else f"login:{pii_hmac(login)}"


def _counter(subject: str) -> str:
    return f"iam:lockout:count:{subject}"


def _lock(subject: str) -> str:
    return f"iam:lockout:lock:{subject}"


def is_locked(subject: str) -> bool:
    """Indica se o sujeito está bloqueado."""
    return caches["global"].get(_lock(subject)) is not None


def register_failure(subject: str) -> bool:
    """Conta uma falha na janela; retorna ``True`` quando a falha provoca o bloqueio."""
    cache = caches["global"]
    key = _counter(subject)
    cache.add(key, 0, settings.IAM_LOCKOUT_WINDOW_SECONDS)
    try:
        failures = cache.incr(key)
    except ValueError:  # expirou entre add e incr
        cache.set(key, 1, settings.IAM_LOCKOUT_WINDOW_SECONDS)
        failures = 1
    if failures >= settings.IAM_LOCKOUT_THRESHOLD:
        cache.set(_lock(subject), 1, settings.IAM_LOCKOUT_DURATION_SECONDS)
        cache.delete(key)
        return True
    return False


def clear(subject: str) -> None:
    """Zera contador e bloqueio (login bem-sucedido ou redefinição de senha)."""
    caches["global"].delete_many([_counter(subject), _lock(subject)])
